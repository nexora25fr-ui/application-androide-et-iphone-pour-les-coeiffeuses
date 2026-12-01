"""Administration du réseau : validation des boutiques, abonnements, modération, chiffres.

Protégée par le jeton `NEXORA_ADMIN_TOKEN` (variable d'environnement Render, jamais dans
GitHub), envoyé dans l'en-tête `Authorization: Bearer <jeton>`, comme pour nexora-store.
"""
import hmac
import os
from datetime import date, datetime, timedelta, timezone

from fastapi import APIRouter, Depends, Header, HTTPException
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import Integer, String, Text, func, select
from sqlalchemy.orm import Mapped, Session, mapped_column

from app.boutiques import Article, Boutique, boutique_json
from app.comptes import Compte, SessionCompte, public
from app.db import Base, session
from app.salons import Demande, Salon

router = APIRouter(prefix="/api", tags=["administration"])
TEXTE_ABONNEMENT = ("Votre boutique apparaîtra dans l'annuaire dès que l'abonnement sera activé. "
                    "Contactez l'administration du réseau pour connaître le tarif et le moyen de paiement.")


class Parametre(Base):
    __tablename__ = "carnet_parametres"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    cle: Mapped[str] = mapped_column(String(40), unique=True)
    valeur: Mapped[str] = mapped_column(Text)


def admin(authorization: str | None = Header(default=None)) -> None:
    attendu = os.getenv("NEXORA_ADMIN_TOKEN", "")
    if not attendu:
        raise HTTPException(503, "Administration non configurée (NEXORA_ADMIN_TOKEN).")
    donne = authorization[7:].strip() if authorization and authorization.lower().startswith("bearer ") else ""
    if not hmac.compare_digest(donne.encode(), attendu.encode()):
        raise HTTPException(401, "Jeton d'administration incorrect.")


class BoutiqueAdminIn(BaseModel):
    statut: str = Field(pattern="^(en_attente|active|suspendue)$")
    abonnement_fin: date | None = None


class CompteAdminIn(BaseModel):
    statut: str = Field(pattern="^(actif|bloque)$")


class ParametresIn(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    abonnement: str = Field(min_length=10, max_length=1500)


def _texte_abonnement(db: Session) -> str:
    p = db.scalar(select(Parametre).where(Parametre.cle == "abonnement"))
    return p.valeur if p else TEXTE_ABONNEMENT


@router.get("/parametres")
def parametres(db: Session = Depends(session)):
    return {"abonnement": _texte_abonnement(db)}


@router.put("/admin/parametres", dependencies=[Depends(admin)])
def modifier_parametres(data: ParametresIn, db: Session = Depends(session)):
    p = db.scalar(select(Parametre).where(Parametre.cle == "abonnement"))
    if p is None:
        db.add(Parametre(cle="abonnement", valeur=data.abonnement))
    else:
        p.valeur = data.abonnement
    db.commit()
    return {"abonnement": data.abonnement}


@router.get("/admin/boutiques", dependencies=[Depends(admin)])
def boutiques(statut: str = "", db: Session = Depends(session)):
    req = select(Boutique, Compte).join(Compte, Boutique.compte_id == Compte.id)
    if statut:
        req = req.where(Boutique.statut == statut)
    lignes = db.execute(req.order_by(Boutique.cree_le.desc()).limit(500)).all()
    nb = dict(db.execute(select(Article.boutique_id, func.count()).group_by(Article.boutique_id)).all())
    return [{**boutique_json(b, nb.get(b.id, 0), prive=True), "compte": public(c)} for b, c in lignes]


@router.post("/admin/boutiques/{boutique_id}", dependencies=[Depends(admin)])
def modifier_boutique(boutique_id: int, data: BoutiqueAdminIn, db: Session = Depends(session)):
    b = db.get(Boutique, boutique_id)
    if not b:
        raise HTTPException(404, "Boutique introuvable.")
    if data.statut == "active" and not data.abonnement_fin:
        raise HTTPException(422, "Indiquez la date de fin d'abonnement.")
    b.statut, b.abonnement_fin = data.statut, data.abonnement_fin
    db.commit()
    return boutique_json(b, prive=True)


@router.post("/admin/comptes/{compte_id}", dependencies=[Depends(admin)])
def moderer_compte(compte_id: int, data: CompteAdminIn, db: Session = Depends(session)):
    c = db.get(Compte, compte_id)
    if not c:
        raise HTTPException(404, "Compte introuvable.")
    c.statut = data.statut
    if data.statut == "bloque":
        for s in db.scalars(select(SessionCompte).where(SessionCompte.compte_id == c.id)):
            db.delete(s)
        for s in db.scalars(select(Salon).where(Salon.compte_id == c.id)):
            s.visible = False
        for b in db.scalars(select(Boutique).where(Boutique.compte_id == c.id)):
            b.statut = "suspendue"
    db.commit()
    return {**public(c), "statut": c.statut}


@router.get("/admin/chiffres", dependencies=[Depends(admin)])
def chiffres(db: Session = Depends(session)):
    roles = dict(db.execute(select(Compte.role, func.count()).group_by(Compte.role)).all())
    statuts = dict(db.execute(select(Boutique.statut, func.count()).group_by(Boutique.statut)).all())
    visibles = db.scalar(select(func.count()).select_from(Boutique).where(
        Boutique.statut == "active", Boutique.abonnement_fin >= date.today()))
    bientot = db.scalar(select(func.count()).select_from(Boutique).where(
        Boutique.statut == "active", Boutique.abonnement_fin >= date.today(),
        Boutique.abonnement_fin <= date.today() + timedelta(days=7)))
    depuis = datetime.now(timezone.utc) - timedelta(days=30)
    return {
        "comptes": {r: roles.get(r, 0) for r in ("salon", "vendeur", "cliente")},
        "boutiques": {"en_attente": statuts.get("en_attente", 0), "active": statuts.get("active", 0),
                      "suspendue": statuts.get("suspendue", 0), "visibles": visibles, "expirent_sous_7_jours": bientot,
                      "a_la_une": db.scalar(select(func.count()).select_from(Boutique).where(Boutique.une_fin >= date.today()))},
        "articles": db.scalar(select(func.count()).select_from(Article)),
        "salons_visibles": db.scalar(select(func.count()).select_from(Salon).where(Salon.visible.is_(True))),
        "demandes_30_jours": db.scalar(select(func.count()).select_from(Demande).where(Demande.cree_le >= depuis)),
    }
