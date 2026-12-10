"""Administration du réseau : validation des boutiques, modération, chiffres, texte aux vendeurs.

Protégée par le jeton `NEXORA_ADMIN_TOKEN` (variable d'environnement Render, jamais dans
GitHub), envoyé dans l'en-tête `Authorization: Bearer <jeton>`, comme pour nexora-store.
"""
import hmac
import os
import secrets
from datetime import date, datetime, timedelta, timezone

from fastapi import APIRouter, Depends, Header, HTTPException
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import Integer, String, Text, func, select
from sqlalchemy.orm import Mapped, Session, mapped_column

from app.boutiques import Article, Boutique, boutique_json
from app.comptes import ACTIVITE_PAS, CODE_DUREE, Compte, Reinitialisation, SessionCompte, est_pro, public, utc
from app.securite import hash_password
from app.db import Base, session
from app.salons import Demande, Salon

router = APIRouter(prefix="/api", tags=["administration"])
TEXTE_ABONNEMENT = ("Inscription gratuite : votre boutique apparaît dans l'annuaire dès sa validation par l'administration. "
                    "Vous ne payez qu'une commission sur les ventes payées dans l'application, retenue automatiquement.")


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
    from app import paiements
    return {"abonnement": _texte_abonnement(db), "paiement_en_ligne": paiements.actif(),
            "paiement_demo": paiements.fournisseur() == "demo"}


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
    b.statut = data.statut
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
    visibles = statuts.get("active", 0)
    depuis = datetime.now(timezone.utc) - timedelta(days=30)
    return {
        "comptes": {r: roles.get(r, 0) for r in ("salon", "vendeur", "cliente")},
        "boutiques": {"en_attente": statuts.get("en_attente", 0), "active": statuts.get("active", 0),
                      "suspendue": statuts.get("suspendue", 0), "visibles": visibles,
                      "a_la_une": db.scalar(select(func.count()).select_from(Boutique).where(Boutique.une_fin >= date.today()))},
        "articles": db.scalar(select(func.count()).select_from(Article)),
        "salons_visibles": db.scalar(select(func.count()).select_from(Salon).where(Salon.visible.is_(True))),
        "demandes_30_jours": db.scalar(select(func.count()).select_from(Demande).where(Demande.cree_le >= depuis)),
    }


# ------------------------------------------------------------- mots de passe oubliés
def _reinit_json(r: Reinitialisation, c: Compte | None) -> dict:
    return {"id": r.id, "statut": r.statut, "cree_le": r.cree_le.isoformat(), "expire_le": utc(r.expire_le).isoformat() if r.expire_le else None,
            "compte": {"nom": c.nom, "role": c.role, "telephone": c.telephone, "pays": c.pays, "ville": c.ville} if c else None}


@router.get("/admin/mots-de-passe", dependencies=[Depends(admin)])
def demandes_mot_de_passe(db: Session = Depends(session)):
    lignes = db.scalars(select(Reinitialisation).where(Reinitialisation.statut.in_(("demandee", "code"))).order_by(Reinitialisation.cree_le)).all()
    return [_reinit_json(r, db.get(Compte, r.compte_id)) for r in lignes]


@router.post("/admin/mots-de-passe/{demande_id}/code", dependencies=[Depends(admin)])
def code_mot_de_passe(demande_id: int, db: Session = Depends(session)):
    """Code à 6 chiffres, valable 24 h, montré une seule fois : à envoyer par WhatsApp au numéro du compte."""
    r = db.get(Reinitialisation, demande_id)
    if not r or r.statut not in ("demandee", "code"):
        raise HTTPException(404, "Demande introuvable ou déjà traitée.")
    code = f"{secrets.randbelow(1_000_000):06d}"
    r.code, r.expire_le, r.essais, r.statut = hash_password(code), datetime.now(timezone.utc) + CODE_DUREE, 0, "code"
    db.commit()
    return {**_reinit_json(r, db.get(Compte, r.compte_id)), "code": code}


@router.post("/admin/mots-de-passe/{demande_id}/annuler", dependencies=[Depends(admin)])
def annuler_mot_de_passe(demande_id: int, db: Session = Depends(session)):
    r = db.get(Reinitialisation, demande_id)
    if not r or r.statut not in ("demandee", "code"):
        raise HTTPException(404, "Demande introuvable ou déjà traitée.")
    r.statut = "annulee"
    db.commit()
    return _reinit_json(r, db.get(Compte, r.compte_id))


# ------------------------------------------------------------- comptes inscrits
def _compte_admin(c: Compte, appareils: int) -> dict:
    vu = utc(c.vu_le)
    return {"id": c.id, "nom": c.nom, "role": c.role, "telephone": c.telephone, "pays": c.pays, "ville": c.ville,
            "quartier": c.quartier, "statut": c.statut, "pro": est_pro(c), "cree_le": utc(c.cree_le).isoformat(),
            "vu_le": vu.isoformat() if vu else None, "en_ligne": bool(vu and datetime.now(timezone.utc) - vu < ACTIVITE_PAS),
            "appareils": appareils}


@router.get("/admin/comptes", dependencies=[Depends(admin)])
def comptes_inscrits(role: str = "", q: str = "", db: Session = Depends(session)):
    """Tous les comptes (hors supprimés), les plus récemment actifs d'abord."""
    req = select(Compte).where(Compte.statut != "supprime")
    if role in ("salon", "vendeur", "cliente"):
        req = req.where(Compte.role == role)
    if q.strip():
        m = "%" + q.strip().lower() + "%"
        req = req.where(func.lower(Compte.nom).like(m) | func.lower(Compte.telephone).like(m) | func.lower(Compte.ville).like(m))
    comptes = db.scalars(req.order_by(Compte.vu_le.desc().nulls_last(), Compte.cree_le.desc()).limit(300)).all()
    appareils = dict(db.execute(select(SessionCompte.compte_id, func.count()).where(SessionCompte.compte_id.in_([c.id for c in comptes] or [0]))
                                .group_by(SessionCompte.compte_id)).all())
    return [_compte_admin(c, appareils.get(c.id, 0)) for c in comptes]
