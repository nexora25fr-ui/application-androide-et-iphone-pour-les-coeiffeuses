"""Boutiques des vendeurs de mèches et de produits, et leur catalogue.

Inscription gratuite : une boutique apparaît dans l'annuaire dès que l'administration l'a validée
(statut « active », contre les fausses boutiques). Le réseau gagne une commission sur chaque vente
payée dans l'application (`app.commandes`) et sur l'option payante « à la une » (`app.commerce`).
Quand le paiement en ligne est ouvert, le WhatsApp du vendeur n'est montré qu'après un achat payé.
"""
import base64
import re
from datetime import date, datetime, timezone
from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import Boolean, Date, DateTime, ForeignKey, Integer, Numeric, String, Text, case, false, func, or_, select
from sqlalchemy.orm import Mapped, Session, mapped_column

from app.comptes import Compte, exiger
from app.db import Base, session
from app import paiements, stats
from app.pays import CODES, PAYS, devise

router = APIRouter(prefix="/api", tags=["boutiques"])
_maintenant = lambda: datetime.now(timezone.utc)  # noqa: E731
TYPES = ("meches", "produits")
CATEGORIES = ("meches", "perruques", "soins", "coloration", "maquillage", "accessoires", "autres")
MAX_ARTICLES = 300
MAX_PHOTO = 400_000  # caractères de l'image encodée (environ 300 Ko)


class Boutique(Base):
    __tablename__ = "carnet_boutiques"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    compte_id: Mapped[int] = mapped_column(ForeignKey("carnet_comptes.id"), unique=True, index=True)
    nom: Mapped[str] = mapped_column(String(100))
    types: Mapped[str] = mapped_column(String(30), default="meches")
    description: Mapped[str] = mapped_column(Text, default="")
    whatsapp: Mapped[str] = mapped_column(String(20), default="")
    adresse: Mapped[str] = mapped_column(String(200), default="")
    livraison: Mapped[bool] = mapped_column(Boolean, default=False)
    pays: Mapped[str] = mapped_column(String(2))
    ville: Mapped[str] = mapped_column(String(80))
    quartier: Mapped[str] = mapped_column(String(80), default="")
    statut: Mapped[str] = mapped_column(String(12), default="en_attente")
    abonnement_fin: Mapped[date | None] = mapped_column(Date, nullable=True)
    une_fin: Mapped[date | None] = mapped_column(Date, nullable=True)  # « à la une » (payant) jusqu'à cette date
    international: Mapped[bool] = mapped_column(Boolean, default=False, server_default=false())  # envoi dans d'autres pays
    paiement_numero: Mapped[str | None] = mapped_column(String(25), nullable=True)  # où verser l'argent des ventes
    paiement_moyen: Mapped[str | None] = mapped_column(String(20), nullable=True)
    cree_le: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_maintenant)


class Article(Base):
    __tablename__ = "carnet_articles"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    boutique_id: Mapped[int] = mapped_column(ForeignKey("carnet_boutiques.id"), index=True)
    nom: Mapped[str] = mapped_column(String(120))
    categorie: Mapped[str] = mapped_column(String(15), default="meches")
    marque: Mapped[str] = mapped_column(String(60), default="")
    couleur: Mapped[str] = mapped_column(String(40), default="")
    longueur: Mapped[str] = mapped_column(String(40), default="")
    prix: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    devise: Mapped[str] = mapped_column(String(3))
    disponible: Mapped[bool] = mapped_column(Boolean, default=True)
    photo: Mapped[str | None] = mapped_column(Text, nullable=True)
    maj_le: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_maintenant, onupdate=_maintenant)


class BoutiqueIn(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    nom: str = Field(min_length=2, max_length=100)
    types: list[str] = Field(min_length=1, max_length=2)
    description: str = Field(default="", max_length=1000)
    whatsapp: str = Field(default="", max_length=25)
    adresse: str = Field(default="", max_length=200)
    livraison: bool = False
    international: bool = False
    paiement_numero: str = Field(default="", max_length=25)
    paiement_moyen: str = Field(default="", max_length=20)
    pays: str = Field(min_length=2, max_length=2)
    ville: str = Field(min_length=2, max_length=80)
    quartier: str = Field(default="", max_length=80)


class ArticleIn(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    nom: str = Field(min_length=2, max_length=120)
    categorie: str = Field(pattern="^(" + "|".join(CATEGORIES) + ")$")
    marque: str = Field(default="", max_length=60)
    couleur: str = Field(default="", max_length=40)
    longueur: str = Field(default="", max_length=40)
    prix: Decimal = Field(ge=0, le=Decimal("999999999"))
    disponible: bool = True
    photo: str | None = Field(default=None, max_length=MAX_PHOTO)


def visible(b: Boutique, aujourd_hui: date | None = None) -> bool:
    return b.statut == "active"


def _filtre_visible(q):
    return q.where(Boutique.statut == "active")


def a_la_une(b: Boutique) -> bool:
    return b.une_fin is not None and b.une_fin >= date.today()


def _une_d_abord():
    """Tri : les boutiques « à la une » (option payante) passent devant."""
    return case((Boutique.une_fin >= date.today(), 0), else_=1)


def boutique_json(b: Boutique, nb_articles: int | None = None, prive: bool = False) -> dict:
    d = {"id": b.id, "nom": b.nom, "types": [t for t in b.types.split(",") if t], "description": b.description,
         "whatsapp": b.whatsapp if prive or not paiements.payable(devise(b.pays)) else "", "adresse": b.adresse,
         "livraison": b.livraison, "pays": b.pays, "paiement_en_ligne": paiements.payable(devise(b.pays)),
         "ville": b.ville, "quartier": b.quartier, "devise": devise(b.pays), "une": a_la_une(b),
         "international": bool(b.international)}
    if nb_articles is not None:
        d["nb_articles"] = nb_articles
    if prive:
        d.update(statut=b.statut, une_fin=b.une_fin.isoformat() if b.une_fin else None, visible=visible(b),
                 paiement_numero=b.paiement_numero or "", paiement_moyen=b.paiement_moyen or "")
    return d


def article_json(a: Article, b: Boutique | None = None) -> dict:
    d = {"id": a.id, "boutique_id": a.boutique_id, "nom": a.nom, "categorie": a.categorie, "marque": a.marque,
         "couleur": a.couleur, "longueur": a.longueur, "prix": float(a.prix), "devise": a.devise,
         "disponible": a.disponible, "photo": bool(a.photo), "maj_le": a.maj_le.isoformat() if a.maj_le else None}
    if b is not None:
        d["boutique"] = {"id": b.id, "nom": b.nom, "ville": b.ville, "quartier": b.quartier,
                         "whatsapp": "" if paiements.payable(devise(b.pays)) else b.whatsapp,
                         "paiement_en_ligne": paiements.payable(devise(b.pays)),
                         "pays": b.pays, "une": a_la_une(b), "international": bool(b.international), "livraison": b.livraison}
    return d


def _verifier_types(types: list[str]) -> str:
    if any(t not in TYPES for t in types):
        raise HTTPException(422, "Types possibles : mèches, produits.")
    return ",".join(t for t in TYPES if t in types)


def verifier_photo(photo: str | None) -> str | None:
    if not photo:
        return None
    if not re.fullmatch(r"data:image/(jpeg|png|webp);base64,[A-Za-z0-9+/=]+", photo):
        raise HTTPException(422, "Photo invalide : image JPEG, PNG ou WebP attendue.")
    return photo


def _contient(colonne, texte: str):
    return func.lower(colonne).contains(texte.lower())


# ------------------------------------------------------------- annuaire public
@router.get("/boutiques")
def lister_boutiques(pays: str = "", ville: str = "", type: str = "", q: str = "", db: Session = Depends(session)):
    req = _filtre_visible(select(Boutique))
    if pays:
        req = req.where(Boutique.pays == pays)
    if ville:
        req = req.where(_contient(Boutique.ville, ville))
    if type in TYPES:
        req = req.where(_contient(Boutique.types, type))
    if q:
        req = req.where(or_(_contient(Boutique.nom, q), _contient(Boutique.description, q), _contient(Boutique.quartier, q)))
    boutiques = db.scalars(req.order_by(_une_d_abord(), Boutique.nom).limit(200)).all()
    comptes = dict(db.execute(select(Article.boutique_id, func.count()).where(
        Article.boutique_id.in_([b.id for b in boutiques] or [0]), Article.disponible.is_(True)).group_by(Article.boutique_id)).all())
    r = [boutique_json(b, comptes.get(b.id, 0)) for b in boutiques]
    stats.compter(db, "boutique", [x["id"] for x in r], "apparitions")
    return r


@router.get("/boutiques/{boutique_id}")
def voir_boutique(boutique_id: int, db: Session = Depends(session)):
    b = db.get(Boutique, boutique_id)
    if not b or not visible(b):
        raise HTTPException(404, "Boutique introuvable.")
    articles = db.scalars(select(Article).where(Article.boutique_id == b.id)
                          .order_by(Article.disponible.desc(), Article.categorie, Article.nom)).all()
    r = {**boutique_json(b, len(articles)), "articles": [article_json(a) for a in articles]}
    stats.compter(db, "boutique", [b.id])
    return r


@router.get("/articles")
def chercher_articles(pays: str = "", ville: str = "", categorie: str = "", q: str = "", db: Session = Depends(session)):
    req = _filtre_visible(select(Article, Boutique).join(Boutique, Article.boutique_id == Boutique.id)).where(Article.disponible.is_(True))
    if pays:
        req = req.where(Boutique.pays == pays)
    if ville:
        req = req.where(_contient(Boutique.ville, ville))
    if categorie in CATEGORIES:
        req = req.where(Article.categorie == categorie)
    if q:
        req = req.where(or_(_contient(Article.nom, q), _contient(Article.marque, q), _contient(Article.couleur, q)))
    r = [article_json(a, b) for a, b in db.execute(req.order_by(_une_d_abord(), Article.prix).limit(200)).all()]
    stats.compter(db, "boutique", [x["boutique"]["id"] for x in r if x.get("boutique")], "apparitions")
    return r


@router.get("/articles/{article_id}/photo")
def photo_article(article_id: int, db: Session = Depends(session)):
    a = db.get(Article, article_id)
    if not a or not a.photo:
        raise HTTPException(404, "Pas de photo.")
    entete, donnees = a.photo.split(",", 1)
    return Response(base64.b64decode(donnees), media_type=entete[5:].split(";")[0],
                    headers={"Cache-Control": "public, max-age=3600"})


# ------------------------------------------------------------- espace vendeur
def _ma_boutique(compte: Compte, db: Session) -> Boutique:
    b = db.scalar(select(Boutique).where(Boutique.compte_id == compte.id))
    if not b:
        raise HTTPException(404, "Créez d'abord la fiche de votre boutique.")
    return b


@router.get("/ma-boutique")
def ma_boutique(compte: Compte = Depends(exiger("vendeur")), db: Session = Depends(session)):
    b = db.scalar(select(Boutique).where(Boutique.compte_id == compte.id))
    if not b:
        return None
    articles = db.scalars(select(Article).where(Article.boutique_id == b.id).order_by(Article.categorie, Article.nom)).all()
    return {**boutique_json(b, len(articles), prive=True), "articles": [article_json(a) for a in articles]}


@router.put("/ma-boutique")
def enregistrer_boutique(data: BoutiqueIn, compte: Compte = Depends(exiger("vendeur")), db: Session = Depends(session)):
    if data.pays not in CODES:
        raise HTTPException(422, "Pays inconnu.")
    champs = data.model_dump()
    champs["types"] = _verifier_types(data.types)
    b = db.scalar(select(Boutique).where(Boutique.compte_id == compte.id))
    if b is None:
        b = Boutique(compte_id=compte.id, **champs)
        db.add(b)
    else:
        for k, v in champs.items():
            setattr(b, k, v)
        for a in db.scalars(select(Article).where(Article.boutique_id == b.id)):
            a.devise = devise(b.pays)
    db.commit()
    return boutique_json(b, prive=True)


@router.post("/ma-boutique/articles", status_code=201)
def ajouter_article(data: ArticleIn, compte: Compte = Depends(exiger("vendeur")), db: Session = Depends(session)):
    b = _ma_boutique(compte, db)
    if db.scalar(select(func.count()).select_from(Article).where(Article.boutique_id == b.id)) >= MAX_ARTICLES:
        raise HTTPException(409, f"Limite de {MAX_ARTICLES} articles atteinte.")
    a = Article(boutique_id=b.id, devise=devise(b.pays), **{**data.model_dump(), "photo": verifier_photo(data.photo)})
    db.add(a)
    db.commit()
    return article_json(a)


def _mon_article(article_id: int, compte: Compte, db: Session) -> Article:
    b = _ma_boutique(compte, db)
    a = db.get(Article, article_id)
    if not a or a.boutique_id != b.id:
        raise HTTPException(404, "Article introuvable.")
    return a


@router.put("/ma-boutique/articles/{article_id}")
def modifier_article(article_id: int, data: ArticleIn, garder_photo: bool = False,
                     compte: Compte = Depends(exiger("vendeur")), db: Session = Depends(session)):
    a = _mon_article(article_id, compte, db)
    champs = data.model_dump()
    if garder_photo and not data.photo:
        champs.pop("photo")
    else:
        champs["photo"] = verifier_photo(data.photo)
    for k, v in champs.items():
        setattr(a, k, v)
    db.commit()
    return article_json(a)


@router.delete("/ma-boutique/articles/{article_id}", status_code=204)
def supprimer_article(article_id: int, compte: Compte = Depends(exiger("vendeur")), db: Session = Depends(session)):
    db.delete(_mon_article(article_id, compte, db))
    db.commit()


__all__ = ["router", "Boutique", "Article", "visible", "boutique_json", "PAYS"]
