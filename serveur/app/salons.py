"""Vitrines des salons (visibles par les clientes) et demandes de rendez-vous.

La vitrine reprend les tarifs du carnet du salon. Une cliente envoie une demande
(date, heure, prestation) ; le salon l'accepte ou la refuse depuis son carnet, et la
cliente voit la réponse dans « Mes demandes ».
"""
import json
from datetime import date, datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, String, Text, func, or_, select
from sqlalchemy.orm import Mapped, Session, mapped_column

from app.comptes import Compte, exiger
from app.db import Base, session
from app.pays import CODES, devise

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


def salon_json(s: Salon, prive: bool = False) -> dict:
    d = {"id": s.id, "nom": s.nom, "description": s.description, "whatsapp": s.whatsapp, "adresse": s.adresse,
         "pays": s.pays, "ville": s.ville, "quartier": s.quartier, "horaires": s.horaires,
         "devise": devise(s.pays), "prestations": json.loads(s.prestations or "[]")}
    if prive:
        d["visible"] = s.visible
    return d


def demande_json(d: Demande, salon: Salon | None = None, cliente: Compte | None = None) -> dict:
    r = {"id": d.id, "salon_id": d.salon_id, "date": d.date, "heure": d.heure, "prestation": d.prestation,
         "note": d.note, "statut": d.statut, "reponse": d.reponse, "cree_le": d.cree_le.isoformat()}
    if salon is not None:
        r["salon"] = {"id": salon.id, "nom": salon.nom, "whatsapp": salon.whatsapp, "ville": salon.ville, "quartier": salon.quartier}
    if cliente is not None:
        r["cliente"] = {"nom": cliente.nom, "telephone": cliente.telephone}
    return r


def _contient(colonne, texte: str):
    return func.lower(colonne).contains(texte.lower())


# ------------------------------------------------------------- annuaire public
@router.get("/salons")
def lister_salons(pays: str = "", ville: str = "", q: str = "", db: Session = Depends(session)):
    req = select(Salon).where(Salon.visible.is_(True))
    if pays:
        req = req.where(Salon.pays == pays)
    if ville:
        req = req.where(_contient(Salon.ville, ville))
    if q:
        req = req.where(or_(_contient(Salon.nom, q), _contient(Salon.quartier, q), _contient(Salon.prestations, q)))
    return [salon_json(s) for s in db.scalars(req.order_by(Salon.nom).limit(200))]


@router.get("/salons/{salon_id}")
def voir_salon(salon_id: int, db: Session = Depends(session)):
    s = db.get(Salon, salon_id)
    if not s or not s.visible:
        raise HTTPException(404, "Salon introuvable.")
    return salon_json(s)


# ------------------------------------------------------------- espace salon
def _mon_salon(compte: Compte, db: Session) -> Salon | None:
    return db.scalar(select(Salon).where(Salon.compte_id == compte.id))


@router.get("/mon-salon")
def mon_salon(compte: Compte = Depends(exiger("salon")), db: Session = Depends(session)):
    s = _mon_salon(compte, db)
    return salon_json(s, prive=True) if s else None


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
    return salon_json(s, prive=True)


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


@router.post("/mes-demandes/{demande_id}/annuler")
def annuler(demande_id: int, compte: Compte = Depends(exiger("cliente")), db: Session = Depends(session)):
    d = db.get(Demande, demande_id)
    if not d or d.cliente_id != compte.id:
        raise HTTPException(404, "Demande introuvable.")
    d.statut = "annulee"
    db.commit()
    return demande_json(d, salon=db.get(Salon, d.salon_id))
