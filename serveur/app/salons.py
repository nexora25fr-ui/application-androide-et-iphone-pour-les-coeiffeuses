"""Vitrines des salons (visibles par les clientes), demandes de rendez-vous et acomptes.

1. La cliente envoie une demande (date, heure, prestation).
2. Le salon accepte ou refuse. S'il demande un acompte (réglage de sa vitrine, par défaut 30 % pour les
   prestations à partir de 5 000 F CFA), la cliente le paie dans l'application pour confirmer.
3. L'acompte est gardé par le réseau : il revient au salon (commission déduite : 8 %, 5 % pour un Salon Pro)
   une fois la date passée, que la cliente soit venue ou non. Si le salon annule, la cliente est remboursée.
Quand le paiement en ligne est ouvert, le WhatsApp du salon n'est plus affiché publiquement :
la réservation passe par l'application.
"""
import json
from datetime import date, datetime, timezone
from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import Boolean, Date, DateTime, ForeignKey, Integer, Numeric, String, Text, case, false, func, or_, select
from sqlalchemy.orm import Mapped, Session, mapped_column

from app import devises, paiements
from app.comptes import Compte, est_pro, exiger
from app.db import Base, session
from app.pays import CODES, devise
from app.reglages import offre

router = APIRouter(prefix="/api", tags=["salons"])
_maintenant = lambda: datetime.now(timezone.utc)  # noqa: E731
MAX_DEMANDES_EN_COURS = 5  # par cliente et par salon, contre les abus


class Salon(Base):
    __tablename__ = "carnet_salons"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    compte_id: Mapped[int] = mapped_column(ForeignKey("carnet_comptes.id"), unique=True, index=True)
    nom: Mapped[str] = mapped_column(String(100))
    description: Mapped[str] = mapped_column(Text, default="")
    whatsapp: Mapped[str] = mapped_column(String(20), default="")
    adresse: Mapped[str] = mapped_column(String(200), default="")
    pays: Mapped[str] = mapped_column(String(2))
    ville: Mapped[str] = mapped_column(String(80))
    quartier: Mapped[str] = mapped_column(String(80), default="")
    horaires: Mapped[str] = mapped_column(String(80), default="")
    prestations: Mapped[str] = mapped_column(Text, default="[]")
    visible: Mapped[bool] = mapped_column(Boolean, default=True)
    acompte_pct: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    une_fin: Mapped[date | None] = mapped_column(Date, nullable=True)
    paiement_numero: Mapped[str | None] = mapped_column(String(25), nullable=True)
    paiement_moyen: Mapped[str | None] = mapped_column(String(20), nullable=True)
    cree_le: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_maintenant)


class Demande(Base):
    __tablename__ = "carnet_demandes"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    salon_id: Mapped[int] = mapped_column(ForeignKey("carnet_salons.id"), index=True)
    cliente_id: Mapped[int] = mapped_column(ForeignKey("carnet_comptes.id"), index=True)
    date: Mapped[str] = mapped_column(String(10))
    heure: Mapped[str] = mapped_column(String(5))
    prestation: Mapped[str] = mapped_column(String(120))
    note: Mapped[str] = mapped_column(String(300), default="")
    statut: Mapped[str] = mapped_column(String(10), default="nouvelle")
    reponse: Mapped[str] = mapped_column(String(300), default="")
    prix: Mapped[Decimal | None] = mapped_column(Numeric(14, 2), nullable=True)
    devise: Mapped[str | None] = mapped_column(String(3), nullable=True)
    acompte: Mapped[Decimal | None] = mapped_column(Numeric(14, 2), nullable=True)
    acompte_paye: Mapped[bool] = mapped_column(Boolean, default=False, server_default=false())
    acompte_commission: Mapped[Decimal | None] = mapped_column(Numeric(14, 2), nullable=True)
    acompte_verse: Mapped[bool] = mapped_column(Boolean, default=False, server_default=false())  # versé au salon ou remboursé
    acompte_paye_le: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    cree_le: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_maintenant)
    maj_le: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_maintenant, onupdate=_maintenant)


class PrestationIn(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    n: str = Field(min_length=1, max_length=80)
    p: float = Field(ge=0, le=999999999)
    d: int = Field(ge=5, le=720)
    c: str = Field(default="", max_length=15)


class SalonIn(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    nom: str = Field(min_length=2, max_length=100)
    description: str = Field(default="", max_length=1000)
    whatsapp: str = Field(default="", max_length=25)
    adresse: str = Field(default="", max_length=200)
    pays: str = Field(min_length=2, max_length=2)
    ville: str = Field(min_length=2, max_length=80)
    quartier: str = Field(default="", max_length=80)
    horaires: str = Field(default="", max_length=80)
    prestations: list[PrestationIn] = Field(default_factory=list, max_length=80)
    visible: bool = True
    acompte_pct: int = Field(default=0, ge=0, le=100)
    paiement_numero: str = Field(default="", max_length=25)
    paiement_moyen: str = Field(default="", max_length=20)


class DemandeIn(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    date: str = Field(pattern=r"^\d{4}-\d{2}-\d{2}$")
    heure: str = Field(pattern=r"^([01]\d|2[0-3]):[0-5]\d$")
    prestation: str = Field(min_length=2, max_length=120)
    note: str = Field(default="", max_length=300)


class ReponseIn(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    statut: str = Field(pattern="^(acceptee|refusee)$")
    reponse: str = Field(default="", max_length=300)


def salon_json(s: Salon, prive: bool = False, compte: Compte | None = None) -> dict:
    d = {"id": s.id, "nom": s.nom, "description": s.description, "adresse": s.adresse,
         "whatsapp": s.whatsapp if prive or not paiements.payable(devise(s.pays)) else "",
         "paiement_en_ligne": paiements.payable(devise(s.pays)),
         "pays": s.pays, "ville": s.ville, "quartier": s.quartier, "horaires": s.horaires,
         "devise": devise(s.pays), "prestations": json.loads(s.prestations or "[]"), "acompte_pct": s.acompte_pct or 0,
         "une": bool(s.une_fin and s.une_fin >= date.today()), "pro": bool(compte and est_pro(compte))}
    if prive:
        d.update(visible=s.visible, une_fin=s.une_fin.isoformat() if s.une_fin else None,
                 paiement_numero=s.paiement_numero or "", paiement_moyen=s.paiement_moyen or "")
    return d


def demande_json(d: Demande, salon: Salon | None = None, cliente: Compte | None = None) -> dict:
    r = {"id": d.id, "salon_id": d.salon_id, "date": d.date, "heure": d.heure, "prestation": d.prestation,
         "note": d.note, "statut": d.statut, "reponse": d.reponse, "cree_le": d.cree_le.isoformat(),
         "prix": float(d.prix) if d.prix is not None else None, "devise": d.devise,
         "acompte": float(d.acompte) if d.acompte else 0, "acompte_paye": d.acompte_paye}
    if salon is not None:
        r["salon"] = {"id": salon.id, "nom": salon.nom, "ville": salon.ville, "quartier": salon.quartier,
                      "whatsapp": salon.whatsapp if d.statut == "acceptee" and (d.acompte_paye or not d.acompte) else ""}
    if cliente is not None:
        r["cliente"] = {"nom": cliente.nom, "telephone": cliente.telephone}
    return r


def _contient(colonne, texte: str):
    return func.lower(colonne).contains(texte.lower())


def acompte_pour(db: Session, s: Salon, prestation: str) -> tuple[Decimal | None, Decimal | None]:
    """(prix, acompte) de la prestation demandée, selon le réglage du salon et le seuil du réseau."""
    prix = next((p["p"] for p in json.loads(s.prestations or "[]") if p["n"].strip().lower() == prestation.strip().lower()), None)
    if prix is None:
        return None, None
    prix = Decimal(str(prix))
    if not s.acompte_pct or not paiements.payable(devise(s.pays)):
        return prix, None
    o, dev = offre(db), devise(s.pays)
    seuil = devises.convertir(o["acompte_seuil_xof"], "XOF", dev, devises.taux_actuels(db)["taux"]) or 0
    if float(prix) < seuil:
        return prix, None
    return prix, paiements.montant_payable(float(prix) * s.acompte_pct / 100, dev)


# ------------------------------------------------------------- annuaire public
@router.get("/salons")
def lister_salons(pays: str = "", ville: str = "", q: str = "", db: Session = Depends(session)):
    aujourd_hui = date.today()
    req = select(Salon, Compte).join(Compte, Salon.compte_id == Compte.id).where(Salon.visible.is_(True), Compte.statut == "actif")
    if pays:
        req = req.where(Salon.pays == pays)
    if ville:
        req = req.where(_contient(Salon.ville, ville))
    if q:
        req = req.where(or_(_contient(Salon.nom, q), _contient(Salon.quartier, q), _contient(Salon.prestations, q)))
    ordre = (case((Salon.une_fin >= aujourd_hui, 0), else_=1), case((Compte.pro_fin >= aujourd_hui, 0), else_=1), Salon.nom)
    return [salon_json(s, compte=c) for s, c in db.execute(req.order_by(*ordre).limit(200))]


@router.get("/salons/{salon_id}")
def voir_salon(salon_id: int, db: Session = Depends(session)):
    s = db.get(Salon, salon_id)
    if not s or not s.visible:
        raise HTTPException(404, "Salon introuvable.")
    return salon_json(s, compte=db.get(Compte, s.compte_id))


# ------------------------------------------------------------- espace salon
def _mon_salon(compte: Compte, db: Session) -> Salon | None:
    return db.scalar(select(Salon).where(Salon.compte_id == compte.id))


@router.get("/mon-salon")
def mon_salon(compte: Compte = Depends(exiger("salon")), db: Session = Depends(session)):
    s = _mon_salon(compte, db)
    return salon_json(s, prive=True, compte=compte) if s else None


@router.put("/mon-salon")
def enregistrer_salon(data: SalonIn, compte: Compte = Depends(exiger("salon")), db: Session = Depends(session)):
    if data.pays not in CODES:
        raise HTTPException(422, "Pays inconnu.")
    champs = data.model_dump()
    champs["prestations"] = json.dumps(champs["prestations"], ensure_ascii=False)
    s = _mon_salon(compte, db)
    if s is None:
        s = Salon(compte_id=compte.id, **champs)
        db.add(s)
    else:
        for k, v in champs.items():
            setattr(s, k, v)
    db.commit()
    return salon_json(s, prive=True, compte=compte)


@router.get("/mon-salon/demandes")
def demandes_recues(compte: Compte = Depends(exiger("salon")), db: Session = Depends(session)):
    s = _mon_salon(compte, db)
    if not s:
        return []
    lignes = db.execute(select(Demande, Compte).join(Compte, Demande.cliente_id == Compte.id)
                        .where(Demande.salon_id == s.id).order_by(Demande.cree_le.desc()).limit(200)).all()
    return [demande_json(d, cliente=c) for d, c in lignes]


@router.post("/mon-salon/demandes/{demande_id}")
def repondre(demande_id: int, data: ReponseIn, compte: Compte = Depends(exiger("salon")), db: Session = Depends(session)):
    s = _mon_salon(compte, db)
    d = db.get(Demande, demande_id)
    if not s or not d or d.salon_id != s.id:
        raise HTTPException(404, "Demande introuvable.")
    if d.statut == "annulee":
        raise HTTPException(409, "La cliente a annulé cette demande.")
    d.statut, d.reponse = data.statut, data.reponse
    if data.statut == "acceptee" and not d.acompte_paye:
        d.prix, d.acompte = acompte_pour(db, s, d.prestation)
        d.devise = devise(s.pays)
    db.commit()
    return demande_json(d, cliente=db.get(Compte, d.cliente_id))


# ------------------------------------------------------------- espace cliente
@router.post("/salons/{salon_id}/demandes", status_code=201)
def demander(salon_id: int, data: DemandeIn, compte: Compte = Depends(exiger("cliente")), db: Session = Depends(session)):
    s = db.get(Salon, salon_id)
    if not s or not s.visible:
        raise HTTPException(404, "Salon introuvable.")
    try:
        jour = date.fromisoformat(data.date)
    except ValueError:
        raise HTTPException(422, "Date invalide.")
    if jour < date.today():
        raise HTTPException(422, "Choisissez une date à venir.")
    en_cours = db.scalar(select(func.count()).select_from(Demande).where(
        Demande.salon_id == s.id, Demande.cliente_id == compte.id, Demande.statut == "nouvelle"))
    if en_cours >= MAX_DEMANDES_EN_COURS:
        raise HTTPException(429, "Vous avez déjà plusieurs demandes en attente pour ce salon.")
    d = Demande(salon_id=s.id, cliente_id=compte.id, **data.model_dump())
    db.add(d)
    db.commit()
    return demande_json(d, salon=s)


@router.get("/mes-demandes")
def mes_demandes(compte: Compte = Depends(exiger("cliente")), db: Session = Depends(session)):
    lignes = db.execute(select(Demande, Salon).join(Salon, Demande.salon_id == Salon.id)
                        .where(Demande.cliente_id == compte.id).order_by(Demande.cree_le.desc()).limit(200)).all()
    return [demande_json(d, salon=s) for d, s in lignes]


class RetourIn(BaseModel):
    retour: str = Field(default="", max_length=300)


@router.post("/mes-demandes/{demande_id}/acompte", status_code=201)
def payer_acompte(demande_id: int, request: Request, data: RetourIn | None = None, compte: Compte = Depends(exiger("cliente")),
                  db: Session = Depends(session)):
    d = db.get(Demande, demande_id)
    if not d or d.cliente_id != compte.id:
        raise HTTPException(404, "Demande introuvable.")
    if d.statut != "acceptee" or not d.acompte or d.acompte_paye:
        raise HTTPException(409, "Pas d'acompte à payer pour cette demande.")
    s = db.get(Salon, d.salon_id)
    return paiements.creer_paiement(db, request, compte, "acompte", d.id, float(d.acompte), d.devise or devise(s.pays),
                                    f"Acompte {s.nom} : {d.prestation} le {d.date}", data.retour if data else "")


@paiements.quand_paye("acompte")
def _acompte_paye(db: Session, tx) -> None:
    d = db.get(Demande, tx.objet_id)
    if not d or d.acompte_paye:
        return
    s = db.get(Salon, d.salon_id)
    o = offre(db)
    pct = o["commission_pro_pct"] if est_pro(db.get(Compte, s.compte_id)) else o["commission_pct"]
    d.acompte_paye, d.acompte_paye_le = True, _maintenant()
    d.acompte = tx.montant
    d.acompte_commission = (tx.montant * Decimal(str(pct)) / 100).quantize(Decimal("0.01"))


@router.post("/mes-demandes/{demande_id}/annuler")
def annuler(demande_id: int, compte: Compte = Depends(exiger("cliente")), db: Session = Depends(session)):
    """La cliente annule ; un acompte déjà payé reste au salon (règle annoncée avant le paiement)."""
    d = db.get(Demande, demande_id)
    if not d or d.cliente_id != compte.id:
        raise HTTPException(404, "Demande introuvable.")
    d.statut = "annulee"
    db.commit()
    return demande_json(d, salon=db.get(Salon, d.salon_id))
