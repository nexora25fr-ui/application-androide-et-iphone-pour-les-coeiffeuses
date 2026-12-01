"""Comptes : salons, vendeurs (mèches, produits) et clientes.

- Connexion par numéro de téléphone + mot de passe (pas de SMS payant).
- Mots de passe hachés avec scrypt, jamais stockés en clair (`app.securite`).
- Sessions par jeton opaque : seule l'empreinte SHA-256 est en base ; le jeton brut n'est
  donné qu'une fois, puis envoyé dans l'en-tête `Authorization: Bearer <jeton>`.
- Verrouillage temporaire d'un numéro après plusieurs mots de passe erronés.
"""
import time
from datetime import date, datetime, timedelta, timezone

from fastapi import APIRouter, Depends, Header, HTTPException
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import Date, DateTime, Integer, String, select
from sqlalchemy.orm import Mapped, Session, mapped_column

from app.db import Base, session
from app.pays import CODES, normaliser_telephone
from app.securite import hash_password, new_session_token, token_fingerprint, verify_password

router = APIRouter(prefix="/api/comptes", tags=["comptes"])
ROLES = ("salon", "vendeur", "cliente")
_maintenant = lambda: datetime.now(timezone.utc)  # noqa: E731


class Compte(Base):
    __tablename__ = "carnet_comptes"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    role: Mapped[str] = mapped_column(String(10))
    nom: Mapped[str] = mapped_column(String(100))
    telephone: Mapped[str] = mapped_column(String(20), unique=True, index=True)
    mot_de_passe: Mapped[str] = mapped_column(String(255))
    pays: Mapped[str] = mapped_column(String(2))
    ville: Mapped[str] = mapped_column(String(80))
    quartier: Mapped[str] = mapped_column(String(80), default="")
    statut: Mapped[str] = mapped_column(String(10), default="actif")
    pro_fin: Mapped[date | None] = mapped_column(Date, nullable=True)  # Salon Pro jusqu'à cette date
    cree_le: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_maintenant)


ESSAI_PRO_JOURS = 30  # Salon Pro offert à l'inscription


def est_pro(c: Compte) -> bool:
    return c.role == "salon" and c.pro_fin is not None and c.pro_fin >= date.today()


class SessionCompte(Base):
    __tablename__ = "carnet_sessions"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    empreinte: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    compte_id: Mapped[int] = mapped_column(Integer, index=True)
    cree_le: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_maintenant)


class InscriptionIn(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    role: str = Field(pattern="^(salon|vendeur|cliente)$")
    nom: str = Field(min_length=2, max_length=100)
    telephone: str = Field(min_length=6, max_length=25)
    mot_de_passe: str = Field(min_length=6, max_length=128)
    pays: str = Field(min_length=2, max_length=2)
    ville: str = Field(min_length=2, max_length=80)
    quartier: str = Field(default="", max_length=80)


class ConnexionIn(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    telephone: str = Field(min_length=6, max_length=25)
    pays: str = Field(min_length=2, max_length=2)
    mot_de_passe: str = Field(min_length=1, max_length=128)


class ProfilIn(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    nom: str = Field(min_length=2, max_length=100)
    pays: str = Field(min_length=2, max_length=2)
    ville: str = Field(min_length=2, max_length=80)
    quartier: str = Field(default="", max_length=80)


def public(c: Compte) -> dict:
    return {"id": c.id, "role": c.role, "nom": c.nom, "telephone": c.telephone,
            "pays": c.pays, "ville": c.ville, "quartier": c.quartier,
            "pro": est_pro(c), "pro_fin": c.pro_fin.isoformat() if c.pro_fin else None}


def _telephone(saisie: str, pays: str) -> str:
    if pays not in CODES:
        raise HTTPException(422, "Pays inconnu.")
    try:
        return normaliser_telephone(saisie, pays)
    except ValueError as e:
        raise HTTPException(422, str(e))


def _ouvrir_session(db: Session, compte: Compte) -> str:
    jeton = new_session_token()
    db.add(SessionCompte(empreinte=token_fingerprint(jeton), compte_id=compte.id))
    db.commit()
    return jeton


# ------------------------------------------------------------- protection des connexions
_ECHECS: dict[str, list[float]] = {}
_MAX_ECHECS, _FENETRE = 5, 15 * 60


def _verrouille(tel: str) -> bool:
    maintenant = time.time()
    _ECHECS[tel] = [t for t in _ECHECS.get(tel, []) if maintenant - t < _FENETRE]
    return len(_ECHECS[tel]) >= _MAX_ECHECS


# ------------------------------------------------------------- dépendances
def compte_courant(authorization: str | None = Header(default=None), db: Session = Depends(session)) -> Compte:
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(401, "Connexion requise.")
    s = db.scalar(select(SessionCompte).where(SessionCompte.empreinte == token_fingerprint(authorization[7:].strip())))
    compte = db.get(Compte, s.compte_id) if s else None
    if not compte or compte.statut != "actif":
        raise HTTPException(401, "Session expirée : reconnectez-vous.")
    return compte


def exiger(*roles: str):
    def verifier(compte: Compte = Depends(compte_courant)) -> Compte:
        if compte.role not in roles:
            raise HTTPException(403, "Cette action est réservée aux comptes : " + ", ".join(roles) + ".")
        return compte
    return verifier


# ------------------------------------------------------------- routes
@router.post("/inscription", status_code=201)
def inscription(data: InscriptionIn, db: Session = Depends(session)):
    tel = _telephone(data.telephone, data.pays)
    if db.scalar(select(Compte).where(Compte.telephone == tel)):
        raise HTTPException(409, "Un compte existe déjà avec ce numéro : connectez-vous.")
    compte = Compte(role=data.role, nom=data.nom, telephone=tel, mot_de_passe=hash_password(data.mot_de_passe),
                    pays=data.pays, ville=data.ville, quartier=data.quartier,
                    pro_fin=date.today() + timedelta(days=ESSAI_PRO_JOURS) if data.role == "salon" else None)
    db.add(compte)
    db.commit()
    return {"jeton": _ouvrir_session(db, compte), "compte": public(compte)}


@router.post("/connexion")
def connexion(data: ConnexionIn, db: Session = Depends(session)):
    tel = _telephone(data.telephone, data.pays)
    if _verrouille(tel):
        raise HTTPException(429, "Trop d'essais : réessayez dans 15 minutes.")
    compte = db.scalar(select(Compte).where(Compte.telephone == tel))
    if not compte or not verify_password(data.mot_de_passe, compte.mot_de_passe):
        _ECHECS.setdefault(tel, []).append(time.time())
        raise HTTPException(401, "Numéro ou mot de passe incorrect.")
    if compte.statut != "actif":
        raise HTTPException(403, "Ce compte est suspendu.")
    _ECHECS.pop(tel, None)
    return {"jeton": _ouvrir_session(db, compte), "compte": public(compte)}


@router.post("/deconnexion", status_code=204)
def deconnexion(authorization: str | None = Header(default=None), db: Session = Depends(session)):
    if authorization and authorization.lower().startswith("bearer "):
        s = db.scalar(select(SessionCompte).where(SessionCompte.empreinte == token_fingerprint(authorization[7:].strip())))
        if s:
            db.delete(s)
            db.commit()


@router.get("/moi")
def moi(compte: Compte = Depends(compte_courant)):
    return public(compte)


class SuppressionIn(BaseModel):
    mot_de_passe: str = Field(min_length=1, max_length=128)


@router.post("/moi/suppression")
def supprimer_moi(data: SuppressionIn, compte: Compte = Depends(compte_courant), db: Session = Depends(session)):
    """Supprime (anonymise) le compte du demandeur, après confirmation par mot de passe."""
    if not verify_password(data.mot_de_passe, compte.mot_de_passe):
        raise HTTPException(403, "Mot de passe incorrect.")
    from app.suppression import supprimer_compte  # import tardif : ce module dépend de tous les autres
    supprimer_compte(db, compte)
    return {"supprime": True}


@router.put("/moi")
def modifier_moi(data: ProfilIn, compte: Compte = Depends(compte_courant), db: Session = Depends(session)):
    if data.pays not in CODES:
        raise HTTPException(422, "Pays inconnu.")
    compte = db.merge(compte)
    compte.nom, compte.pays, compte.ville, compte.quartier = data.nom, data.pays, data.ville, data.quartier
    db.commit()
    return public(compte)
