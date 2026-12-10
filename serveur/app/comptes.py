"""Comptes : salons, vendeurs (mèches, produits) et clientes.

- Connexion par numéro de téléphone + mot de passe (pas de SMS payant).
- Mots de passe hachés avec scrypt, jamais stockés en clair (`app.securite`).
- Sessions par jeton opaque : seule l'empreinte SHA-256 est en base ; le jeton brut n'est
  donné qu'une fois, puis envoyé dans l'en-tête `Authorization: Bearer <jeton>`.
- Verrouillage temporaire d'un numéro après plusieurs mots de passe erronés.
- Mot de passe oublié (sans e-mail ni SMS payant) : la demande arrive dans l'administration, qui vérifie
  que le numéro est bien celui de la personne puis lui envoie par WhatsApp un code à 6 chiffres valable
  24 h (`app.admin`). Le code, gardé haché, sert une fois ; 5 essais au plus.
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
    vu_le: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)  # dernière activité connue
    cree_le: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_maintenant)


ESSAI_PRO_JOURS = 30  # Salon Pro offert à l'inscription


def est_pro(c: Compte) -> bool:
    return c.role == "salon" and c.pro_fin is not None and c.pro_fin >= date.today()


class Reinitialisation(Base):
    """Mot de passe oublié : demande, puis code donné par l'administration."""
    __tablename__ = "carnet_reinitialisations"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    compte_id: Mapped[int] = mapped_column(Integer, index=True)
    statut: Mapped[str] = mapped_column(String(10), default="demandee")  # demandee | code | utilisee | annulee | bloquee
    code: Mapped[str | None] = mapped_column(String(255), nullable=True)  # empreinte scrypt du code
    expire_le: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    essais: Mapped[int] = mapped_column(Integer, default=0)
    cree_le: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_maintenant)


CODE_DUREE, CODE_ESSAIS = timedelta(hours=24), 5
ACTIVITE_PAS = timedelta(minutes=5)  # « en ligne » = actif depuis moins de 5 minutes


def utc(d: datetime | None) -> datetime | None:
    """SQLite rend des dates sans fuseau : on les lit comme UTC."""
    return d.replace(tzinfo=timezone.utc) if d is not None and d.tzinfo is None else d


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
    maintenant = _maintenant()
    if compte.vu_le is None or maintenant - utc(compte.vu_le) > ACTIVITE_PAS:  # au plus une écriture toutes les 5 minutes
        compte.vu_le = maintenant
        db.commit()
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
    compte.vu_le = _maintenant()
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
    compte.vu_le = _maintenant()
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


class OubliIn(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    telephone: str = Field(min_length=6, max_length=25)
    pays: str = Field(min_length=2, max_length=2)


class NouveauMotDePasseIn(OubliIn):
    code: str = Field(pattern=r"^\d{6}$")
    mot_de_passe: str = Field(min_length=6, max_length=128)


class ChangementIn(BaseModel):
    ancien: str = Field(min_length=1, max_length=128)
    nouveau: str = Field(min_length=6, max_length=128)


@router.post("/mot-de-passe-oublie")
def mot_de_passe_oublie(data: OubliIn, db: Session = Depends(session)):
    """Enregistre la demande ; la réponse est la même que le numéro ait un compte ou non."""
    tel = _telephone(data.telephone, data.pays)
    compte = db.scalar(select(Compte).where(Compte.telephone == tel))
    if compte and compte.statut == "actif":
        en_cours = db.scalars(select(Reinitialisation).where(Reinitialisation.compte_id == compte.id,
                                                             Reinitialisation.statut.in_(("demandee", "code")))).all()
        if not any(r.statut == "demandee" or (r.expire_le and utc(r.expire_le) > _maintenant()) for r in en_cours):
            for r in en_cours:
                r.statut = "annulee"
            db.add(Reinitialisation(compte_id=compte.id))
            db.commit()
    from app.reglages import offre  # import tardif : les réglages passent par l'administration
    return {"envoye": True, "whatsapp": offre(db).get("whatsapp", "")}


@router.post("/nouveau-mot-de-passe")
def nouveau_mot_de_passe(data: NouveauMotDePasseIn, db: Session = Depends(session)):
    tel = _telephone(data.telephone, data.pays)
    if _verrouille(tel):
        raise HTTPException(429, "Trop d'essais : réessayez dans 15 minutes.")
    compte = db.scalar(select(Compte).where(Compte.telephone == tel, Compte.statut == "actif"))
    r = db.scalar(select(Reinitialisation).where(Reinitialisation.compte_id == compte.id, Reinitialisation.statut == "code")
                  .order_by(Reinitialisation.id.desc())) if compte else None
    if not r or not r.expire_le or utc(r.expire_le) < _maintenant():
        _ECHECS.setdefault(tel, []).append(time.time())
        raise HTTPException(400, "Code invalide ou expiré : demandez un nouveau code.")
    if not verify_password(data.code, r.code or ""):
        r.essais += 1
        if r.essais >= CODE_ESSAIS:
            r.statut = "bloquee"
        db.commit()
        _ECHECS.setdefault(tel, []).append(time.time())
        raise HTTPException(400, "Code incorrect." + (" Demandez un nouveau code." if r.statut == "bloquee" else ""))
    compte.mot_de_passe, r.statut = hash_password(data.mot_de_passe), "utilisee"
    for s in db.scalars(select(SessionCompte).where(SessionCompte.compte_id == compte.id)):
        db.delete(s)  # les téléphones déjà connectés doivent se reconnecter
    db.commit()
    _ECHECS.pop(tel, None)
    return {"jeton": _ouvrir_session(db, compte), "compte": public(compte)}


@router.put("/moi/mot-de-passe")
def changer_mot_de_passe(data: ChangementIn, compte: Compte = Depends(compte_courant), db: Session = Depends(session)):
    if not verify_password(data.ancien, compte.mot_de_passe):
        raise HTTPException(403, "Mot de passe actuel incorrect.")
    compte = db.merge(compte)
    compte.mot_de_passe = hash_password(data.nouveau)
    for s in db.scalars(select(SessionCompte).where(SessionCompte.compte_id == compte.id)):
        db.delete(s)
    db.commit()
    return {"jeton": _ouvrir_session(db, compte), "compte": public(compte)}


@router.put("/moi")
def modifier_moi(data: ProfilIn, compte: Compte = Depends(compte_courant), db: Session = Depends(session)):
    if data.pays not in CODES:
        raise HTTPException(422, "Pays inconnu.")
    compte = db.merge(compte)
    compte.nom, compte.pays, compte.ville, compte.quartier = data.nom, data.pays, data.ville, data.quartier
    db.commit()
    return public(compte)
