"""Ce qui rapporte : offres d'abonnement des vendeurs, mise « à la une », paiements, taux de change.

- Les prix des offres sont fixés en F CFA (XOF) par l'administration et affichés dans la monnaie
  de chaque pays (conversion + arrondi commercial, `app.devises`).
- Le vendeur paie hors de l'application (Mobile Money, virement…) ; l'administration enregistre
  le paiement, ce qui prolonge l'abonnement (ou la mise à la une) et alimente le suivi des revenus,
  converti en F CFA.
"""
import calendar
import json
from datetime import date, datetime, timezone
from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import Date, DateTime, ForeignKey, Integer, Numeric, String, select
from sqlalchemy.orm import Mapped, Session, mapped_column

from app import devises
from app.admin import Parametre, admin
from app.boutiques import Boutique, boutique_json
from app.db import Base, session
from app.pays import CODES, PAYS, devise

router = APIRouter(prefix="/api", tags=["commerce"])
_maintenant = lambda: datetime.now(timezone.utc)  # noqa: E731

OFFRE_DEFAUT = {
    "plans": [{"code": "m1", "nom": "1 mois", "mois": 1, "prix_xof": 5000},
              {"code": "m3", "nom": "3 mois", "mois": 3, "prix_xof": 13500},
              {"code": "m12", "nom": "1 an", "mois": 12, "prix_xof": 48000}],
    "une": {"code": "une1", "nom": "À la une, 1 mois", "mois": 1, "prix_xof": 10000},
    "whatsapp": "",
}


class Paiement(Base):
    __tablename__ = "carnet_paiements"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    boutique_id: Mapped[int] = mapped_column(ForeignKey("carnet_boutiques.id"), index=True)
    objet: Mapped[str] = mapped_column(String(12))  # abonnement | une
    mois: Mapped[int] = mapped_column(Integer)
    montant: Mapped[Decimal] = mapped_column(Numeric(14, 2))
    devise: Mapped[str] = mapped_column(String(3))
    montant_xof: Mapped[Decimal] = mapped_column(Numeric(14, 2))
    moyen: Mapped[str] = mapped_column(String(20), default="")
    reference: Mapped[str] = mapped_column(String(60), default="")
    fin: Mapped[date] = mapped_column(Date)
    cree_le: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_maintenant, index=True)


class PlanIn(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    code: str = Field(pattern=r"^[a-z0-9]{1,10}$")
    nom: str = Field(min_length=2, max_length=40)
    mois: int = Field(ge=1, le=24)
    prix_xof: int = Field(ge=0, le=100_000_000)


class OffreIn(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    plans: list[PlanIn] = Field(min_length=1, max_length=6)
    une: PlanIn
    whatsapp: str = Field(default="", max_length=25)


class PaiementIn(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    objet: str = Field(pattern="^(abonnement|une)$")
    mois: int = Field(ge=1, le=24)
    montant: Decimal = Field(ge=0, le=Decimal("999999999"))
    devise: str = Field(default="", max_length=3)
    moyen: str = Field(default="", max_length=20)
    reference: str = Field(default="", max_length=60)


class TauxIn(BaseModel):
    devise: str = Field(pattern=r"^[A-Z]{3}$")
    pour_un_euro: float | None = Field(default=None, gt=0)


def offre(db: Session) -> dict:
    p = db.scalar(select(Parametre).where(Parametre.cle == "offre"))
    return json.loads(p.valeur) if p else OFFRE_DEFAUT


def ajouter_mois(depart: date, mois: int) -> date:
    m = depart.month - 1 + mois
    annee, mois_ = depart.year + m // 12, m % 12 + 1
    return date(annee, mois_, min(depart.day, calendar.monthrange(annee, mois_)[1]))


def _prix(plan: dict, dev: str, taux: dict) -> dict:
    v = devises.convertir(plan["prix_xof"], "XOF", dev, taux)
    return {**plan, "prix": devises.arrondi_commercial(v, dev) if v is not None else None, "devise": dev}


# ------------------------------------------------------------- public
@router.get("/devises")
def taux(db: Session = Depends(session)):
    return devises.taux_actuels(db)


@router.get("/abonnements")
def abonnements(pays: str = "CI", db: Session = Depends(session)):
    """Offres dans la monnaie du pays demandé, avec le texte et le WhatsApp de l'administration."""
    if pays not in CODES:
        raise HTTPException(422, "Pays inconnu.")
    o, t, dev = offre(db), devises.taux_actuels(db)["taux"], devise(pays)
    texte = db.scalar(select(Parametre).where(Parametre.cle == "abonnement"))
    from app.admin import TEXTE_ABONNEMENT
    return {"devise": dev, "plans": [_prix(p, dev, t) for p in o["plans"]], "une": _prix(o["une"], dev, t),
            "whatsapp": o.get("whatsapp", ""), "texte": texte.valeur if texte else TEXTE_ABONNEMENT}


# ------------------------------------------------------------- administration
@router.get("/admin/offre", dependencies=[Depends(admin)])
def lire_offre(db: Session = Depends(session)):
    return offre(db)


@router.put("/admin/offre", dependencies=[Depends(admin)])
def modifier_offre(data: OffreIn, db: Session = Depends(session)):
    valeur = data.model_dump()
    chiffres = "".join(ch for ch in valeur["whatsapp"] if ch.isdigit())
    if valeur["whatsapp"] and not (valeur["whatsapp"].startswith(("+", "00")) and 8 <= len(chiffres.lstrip("0")) <= 15):
        raise HTTPException(422, "Numéro WhatsApp avec l'indicatif du pays attendu, par exemple +225 07 00 00 00 00.")
    valeur["whatsapp"] = "+" + chiffres.lstrip("0") if chiffres else ""
    p = db.scalar(select(Parametre).where(Parametre.cle == "offre"))
    if p is None:
        db.add(Parametre(cle="offre", valeur=json.dumps(valeur, ensure_ascii=False)))
    else:
        p.valeur = json.dumps(valeur, ensure_ascii=False)
    db.commit()
    return valeur


@router.post("/admin/boutiques/{boutique_id}/paiements", status_code=201, dependencies=[Depends(admin)])
def enregistrer_paiement(boutique_id: int, data: PaiementIn, db: Session = Depends(session)):
    """Enregistre un paiement et prolonge l'abonnement (ou la mise à la une) d'autant de mois."""
    b = db.get(Boutique, boutique_id)
    if not b:
        raise HTTPException(404, "Boutique introuvable.")
    dev = (data.devise or devise(b.pays)).upper()
    t = devises.taux_actuels(db)["taux"]
    en_xof = devises.convertir(float(data.montant), dev, "XOF", t)
    if en_xof is None:
        raise HTTPException(422, f"Monnaie sans taux de change : {dev}.")
    aujourd_hui = date.today()
    if data.objet == "abonnement":
        depart = b.abonnement_fin if b.statut == "active" and b.abonnement_fin and b.abonnement_fin >= aujourd_hui else aujourd_hui
        b.abonnement_fin, b.statut = ajouter_mois(depart, data.mois), "active"
        fin = b.abonnement_fin
    else:
        depart = b.une_fin if b.une_fin and b.une_fin >= aujourd_hui else aujourd_hui
        b.une_fin = fin = ajouter_mois(depart, data.mois)
    p = Paiement(boutique_id=b.id, objet=data.objet, mois=data.mois, montant=data.montant, devise=dev,
                 montant_xof=Decimal(str(round(en_xof, 2))), moyen=data.moyen, reference=data.reference, fin=fin)
    db.add(p)
    db.commit()
    return {"paiement": paiement_json(p, b), "boutique": boutique_json(b, prive=True)}


def paiement_json(p: Paiement, b: Boutique | None = None) -> dict:
    d = {"id": p.id, "boutique_id": p.boutique_id, "objet": p.objet, "mois": p.mois, "montant": float(p.montant),
         "devise": p.devise, "montant_xof": float(p.montant_xof), "moyen": p.moyen, "reference": p.reference,
         "fin": p.fin.isoformat(), "cree_le": p.cree_le.isoformat()}
    if b is not None:
        d["boutique"] = {"id": b.id, "nom": b.nom, "pays": b.pays}
    return d


@router.get("/admin/paiements", dependencies=[Depends(admin)])
def paiements(mois: str = "", db: Session = Depends(session)):
    """Revenus d'un mois (AAAA-MM, par défaut le mois en cours), totalisés en F CFA."""
    if not mois:
        mois = date.today().strftime("%Y-%m")
    try:
        debut = datetime.strptime(mois + "-01", "%Y-%m-%d").replace(tzinfo=timezone.utc)
    except ValueError:
        raise HTTPException(422, "Mois attendu au format AAAA-MM.")
    fin = datetime.combine(ajouter_mois(debut.date(), 1), datetime.min.time(), tzinfo=timezone.utc)
    lignes = db.execute(select(Paiement, Boutique).join(Boutique, Paiement.boutique_id == Boutique.id)
                        .where(Paiement.cree_le >= debut, Paiement.cree_le < fin).order_by(Paiement.cree_le.desc())).all()
    par_devise: dict[str, float] = {}
    for p, _ in lignes:
        par_devise[p.devise] = par_devise.get(p.devise, 0) + float(p.montant)
    return {"mois": mois, "nb": len(lignes), "total_xof": round(sum(float(p.montant_xof) for p, _ in lignes), 2),
            "par_devise": par_devise,
            "abonnements_xof": round(sum(float(p.montant_xof) for p, _ in lignes if p.objet == "abonnement"), 2),
            "une_xof": round(sum(float(p.montant_xof) for p, _ in lignes if p.objet == "une"), 2),
            "paiements": [paiement_json(p, b) for p, b in lignes]}


@router.put("/admin/taux", dependencies=[Depends(admin)])
def corriger(data: TauxIn, db: Session = Depends(session)):
    try:
        manuels = devises.corriger_taux(db, data.devise, data.pour_un_euro)
    except ValueError as e:
        raise HTTPException(422, str(e))
    return {"manuels": manuels, **{k: v for k, v in devises.taux_actuels(db).items() if k != "manuels"}}


__all__ = ["router", "Paiement", "offre", "ajouter_mois", "PAYS"]
