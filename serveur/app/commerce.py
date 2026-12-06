"""Ce qui rapporte (hors commissions sur les ventes, voir `app.commandes`) et les taux de change.

- Options payantes : « à la une » pour une boutique ou un salon, abonnement « Salon Pro ».
  Prix fixés en F CFA (XOF) par l'administration, affichés dans la monnaie de chaque pays
  (conversion + arrondi commercial, `app.devises`), payés dans l'application (`app.paiements`)
  ou enregistrés à la main par l'administration (espèces, virement…).
- Réglages de commission : taux sur les ventes et les acomptes, taux réduit pour les Salons Pro.
- Revenus du mois, totalisés en F CFA.
"""
import calendar
import json
from datetime import date, datetime, timezone
from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import Boolean, Date, DateTime, Integer, Numeric, String, false, select
from sqlalchemy.orm import Mapped, Session, mapped_column

from app import devises, paiements
from app.admin import TEXTE_ABONNEMENT, Parametre, admin
from app.boutiques import Boutique
from app.comptes import Compte, compte_courant
from app.db import Base, session
from app.pays import CODES, devise
from app.reglages import OFFRE_DEFAUT, offre  # noqa: F401
from app.salons import Salon

router = APIRouter(prefix="/api", tags=["commerce"])
_maintenant = lambda: datetime.now(timezone.utc)  # noqa: E731



class Paiement(Base):
    """Une option payée (à la une, Salon Pro), en ligne ou enregistrée à la main."""
    __tablename__ = "carnet_options"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    cible: Mapped[str] = mapped_column(String(10))  # boutique | salon
    cible_id: Mapped[int] = mapped_column(Integer, index=True)  # boutique.id, ou compte.id du salon
    objet: Mapped[str] = mapped_column(String(10))  # une | pro
    mois: Mapped[int] = mapped_column(Integer)
    montant: Mapped[Decimal] = mapped_column(Numeric(14, 2))
    devise: Mapped[str] = mapped_column(String(3))
    montant_xof: Mapped[Decimal] = mapped_column(Numeric(14, 2))
    moyen: Mapped[str] = mapped_column(String(20), default="")
    reference: Mapped[str] = mapped_column(String(60), default="")
    en_ligne: Mapped[bool] = mapped_column(Boolean, default=False, server_default=false())
    # a_payer (en ligne, en attente) | demandee (paiement hors appli attendu) | payee | annulee
    statut: Mapped[str] = mapped_column(String(12), default="payee")
    fin: Mapped[date | None] = mapped_column(Date, nullable=True)
    cree_le: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_maintenant, index=True)


class PlanIn(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    code: str = Field(pattern=r"^[a-z0-9]{1,10}$")
    nom: str = Field(min_length=2, max_length=40)
    mois: int = Field(ge=1, le=24)
    prix_xof: int = Field(ge=0, le=100_000_000)


class OffreIn(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    commission_pct: float = Field(ge=0, le=50)
    commission_pro_pct: float = Field(ge=0, le=50)
    acompte_pct: int = Field(ge=0, le=100)
    acompte_seuil_xof: int = Field(ge=0, le=100_000_000)
    une: PlanIn
    une_salon: PlanIn
    pro: list[PlanIn] = Field(min_length=1, max_length=6)
    whatsapp: str = Field(default="", max_length=25)


class AchatIn(BaseModel):
    objet: str = Field(pattern="^(une|une_salon|pro)$")
    code: str = Field(default="", max_length=10)
    retour: str = Field(default="", max_length=300)


class PaiementManuelIn(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    cible: str = Field(pattern="^(boutique|salon)$")
    id: int
    objet: str = Field(pattern="^(une|pro)$")
    mois: int = Field(ge=1, le=24)
    montant: Decimal = Field(ge=0, le=Decimal("999999999"))
    devise: str = Field(default="", max_length=3)
    moyen: str = Field(default="", max_length=20)
    reference: str = Field(default="", max_length=60)


class TauxIn(BaseModel):
    devise: str = Field(pattern=r"^[A-Z]{3}$")
    pour_un_euro: float | None = Field(default=None, gt=0)


def ajouter_mois(depart: date, mois: int) -> date:
    m = depart.month - 1 + mois
    annee, mois_ = depart.year + m // 12, m % 12 + 1
    return date(annee, mois_, min(depart.day, calendar.monthrange(annee, mois_)[1]))


def prolonger(fin_actuelle: date | None, mois: int) -> date:
    depart = fin_actuelle if fin_actuelle and fin_actuelle >= date.today() else date.today()
    return ajouter_mois(depart, mois)


def _prix(plan: dict, dev: str, taux: dict) -> dict:
    v = devises.convertir(plan["prix_xof"], "XOF", dev, taux)
    return {**plan, "prix": devises.arrondi_commercial(v, dev) if v is not None else None, "devise": dev}


def _cible(db: Session, cible: str, ident: int):
    """La boutique, ou le compte du salon (pour Pro) avec sa vitrine (pour « à la une »)."""
    if cible == "boutique":
        b = db.get(Boutique, ident)
        if not b:
            raise HTTPException(404, "Boutique introuvable.")
        return b
    c = db.get(Compte, ident)
    if not c or c.role != "salon":
        raise HTTPException(404, "Salon introuvable.")
    return c


def appliquer(db: Session, p: Paiement) -> None:
    """Prolonge l'option payée et note la nouvelle date de fin sur le paiement."""
    if p.cible == "boutique":
        b = db.get(Boutique, p.cible_id)
        b.une_fin = p.fin = prolonger(b.une_fin, p.mois)
    elif p.objet == "pro":
        c = db.get(Compte, p.cible_id)
        c.pro_fin = p.fin = prolonger(c.pro_fin, p.mois)
    else:
        s = db.scalar(select(Salon).where(Salon.compte_id == p.cible_id))
        if not s:
            raise HTTPException(409, "Publiez d'abord la vitrine du salon.")
        s.une_fin = p.fin = prolonger(s.une_fin, p.mois)


@paiements.quand_paye("option")
def _option_payee(db: Session, tx) -> None:
    p = db.get(Paiement, tx.objet_id)
    if p and p.statut != "payee":
        p.statut, p.reference = "payee", tx.reference
        if tx.fournisseur == "demo":  # option accordée pour l'essai, mais rien n'a été encaissé
            p.montant_xof, p.moyen = Decimal("0"), "demo"
        appliquer(db, p)


# ------------------------------------------------------------- public
@router.get("/devises")
def taux(db: Session = Depends(session)):
    return devises.taux_actuels(db)


@router.get("/offres")
def offres(pays: str = "CI", db: Session = Depends(session)):
    """Options payantes et commissions, dans la monnaie du pays demandé."""
    if pays not in CODES:
        raise HTTPException(422, "Pays inconnu.")
    o, t, dev = offre(db), devises.taux_actuels(db)["taux"], devise(pays)
    texte = db.scalar(select(Parametre).where(Parametre.cle == "abonnement"))
    return {"devise": dev, "commission_pct": o["commission_pct"], "commission_pro_pct": o["commission_pro_pct"],
            "acompte_pct": o["acompte_pct"], "acompte_seuil": _prix({"prix_xof": o["acompte_seuil_xof"]}, dev, t)["prix"],
            "une": _prix(o["une"], dev, t), "une_salon": _prix(o["une_salon"], dev, t), "pro": [_prix(p, dev, t) for p in o["pro"]],
            "whatsapp": o.get("whatsapp", ""), "texte": texte.valeur if texte else TEXTE_ABONNEMENT,
            "paiement_en_ligne": paiements.actif(), "paiement_demo": paiements.fournisseur() == "demo"}


def _option_voulue(db: Session, compte: Compte, data: AchatIn) -> tuple[str, int, str, dict, str]:
    """(cible, cible_id, objet, formule, pays) de l'option demandée par ce compte."""
    o = offre(db)
    if data.objet == "une":
        if compte.role != "vendeur":
            raise HTTPException(403, "Option réservée aux vendeurs.")
        b = db.scalar(select(Boutique).where(Boutique.compte_id == compte.id))
        if not b:
            raise HTTPException(409, "Créez d'abord la fiche de votre boutique.")
        cible, cible_id, objet, plan, pays = "boutique", b.id, "une", o["une"], b.pays
    else:
        if compte.role != "salon":
            raise HTTPException(403, "Option réservée aux salons.")
        if data.objet == "une_salon":
            if not db.scalar(select(Salon).where(Salon.compte_id == compte.id)):
                raise HTTPException(409, "Publiez d'abord la vitrine du salon.")
            cible, cible_id, objet, plan = "salon", compte.id, "une", o["une_salon"]
        else:
            plan = next((p for p in o["pro"] if p["code"] == data.code), None)
            if not plan:
                raise HTTPException(422, "Formule inconnue.")
            cible, cible_id, objet = "salon", compte.id, "pro"
        pays = compte.pays
    return cible, cible_id, objet, plan, pays


@router.post("/options", status_code=201)
def acheter_option(data: AchatIn, request: Request, compte: Compte = Depends(compte_courant), db: Session = Depends(session)):
    """Payer une option dans l'application : « à la une » (vendeur ou salon) ou Salon Pro."""
    cible, cible_id, objet, plan, pays = _option_voulue(db, compte, data)
    dev = devise(pays)
    prix = _prix(plan, dev, devises.taux_actuels(db)["taux"])["prix"]
    p = Paiement(cible=cible, cible_id=cible_id, objet=objet, mois=plan["mois"], montant=Decimal(str(prix)), devise=dev,
                 montant_xof=Decimal(str(plan["prix_xof"])), moyen="en ligne", en_ligne=True, statut="a_payer")
    db.add(p)
    db.flush()
    nom = ("Salon Pro " + plan["nom"]) if objet == "pro" else plan["nom"]
    return paiements.creer_paiement(db, request, compte, "option", p.id, prix, dev, f"NEXORA Coiffure : {nom}", data.retour)


@router.post("/options/demande", status_code=201)
def demander_option(data: AchatIn, compte: Compte = Depends(compte_courant), db: Session = Depends(session)):
    """Tant que le paiement en ligne n'est pas ouvert : la demande est enregistrée, l'administration
    la voit et l'active quand elle a reçu l'argent (Mobile Money, espèces…)."""
    cible, cible_id, objet, plan, pays = _option_voulue(db, compte, data)
    dev = devise(pays)
    prix = _prix(plan, dev, devises.taux_actuels(db)["taux"])["prix"]
    p = db.scalar(select(Paiement).where(Paiement.statut == "demandee", Paiement.cible == cible, Paiement.cible_id == cible_id,
                                         Paiement.objet == objet, Paiement.mois == plan["mois"]))
    if p is None:  # une seule demande en attente par option
        p = Paiement(cible=cible, cible_id=cible_id, objet=objet, mois=plan["mois"], montant=Decimal(str(prix)), devise=dev,
                     montant_xof=Decimal(str(plan["prix_xof"])), statut="demandee")
        db.add(p)
        db.commit()
    nom = ("Salon Pro " + plan["nom"]) if objet == "pro" else plan["nom"]
    return {"demande": option_json(p), "nom": nom, "prix": float(p.montant), "devise": p.devise, "whatsapp": offre(db).get("whatsapp", "")}


# ------------------------------------------------------------- administration
def _nom_cible(db: Session, p: Paiement) -> tuple[str, str, str]:
    """(nom affiché, téléphone, pays) de la boutique ou du salon concerné."""
    if p.cible == "boutique":
        b = db.get(Boutique, p.cible_id)
        c = db.get(Compte, b.compte_id) if b else None
        return (b.nom if b else "Boutique supprimée"), (c.telephone if c else ""), (b.pays if b else "")
    c = db.get(Compte, p.cible_id)
    s = db.scalar(select(Salon).where(Salon.compte_id == p.cible_id)) if c else None
    return (s.nom if s else c.nom if c else "Salon supprimé"), (c.telephone if c else ""), (c.pays if c else "")


@router.get("/admin/demandes-options", dependencies=[Depends(admin)])
def demandes_options(db: Session = Depends(session)):
    r = []
    for p in db.scalars(select(Paiement).where(Paiement.statut == "demandee").order_by(Paiement.cree_le)):
        nom, tel, pays = _nom_cible(db, p)
        r.append({**option_json(p, nom), "telephone": tel, "pays": pays})
    return r


class DecisionOptionIn(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    action: str = Field(pattern="^(activer|refuser)$")
    montant: Decimal | None = Field(default=None, ge=0, le=Decimal("999999999"))
    moyen: str = Field(default="", max_length=20)
    reference: str = Field(default="", max_length=60)


@router.post("/admin/demandes-options/{demande_id}", dependencies=[Depends(admin)])
def decider_option(demande_id: int, data: DecisionOptionIn, db: Session = Depends(session)):
    """Activer une option payée hors de l'application (elle compte alors dans les revenus du mois), ou la refuser."""
    p = db.get(Paiement, demande_id)
    if not p or p.statut != "demandee":
        raise HTTPException(404, "Demande introuvable ou déjà traitée.")
    if data.action == "refuser":
        p.statut = "annulee"
        db.commit()
        return option_json(p, _nom_cible(db, p)[0])
    if data.montant is not None and data.montant != p.montant:
        en_xof = devises.convertir(float(data.montant), p.devise, "XOF", devises.taux_actuels(db)["taux"])
        if en_xof is None:
            raise HTTPException(422, f"Monnaie sans taux de change : {p.devise}.")
        p.montant, p.montant_xof = data.montant, Decimal(str(round(en_xof, 2)))
    p.statut, p.moyen, p.reference, p.cree_le = "payee", data.moyen, data.reference, _maintenant()
    appliquer(db, p)
    db.commit()
    return option_json(p, _nom_cible(db, p)[0])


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


@router.post("/admin/paiements-manuels", status_code=201, dependencies=[Depends(admin)])
def paiement_manuel(data: PaiementManuelIn, db: Session = Depends(session)):
    """Option payée hors de l'application (espèces, virement…) : prolonge et compte dans les revenus."""
    if data.cible == "boutique" and data.objet == "pro":
        raise HTTPException(422, "Salon Pro concerne les salons.")
    c = _cible(db, data.cible, data.id)
    dev = (data.devise or devise(c.pays)).upper()
    en_xof = devises.convertir(float(data.montant), dev, "XOF", devises.taux_actuels(db)["taux"])
    if en_xof is None:
        raise HTTPException(422, f"Monnaie sans taux de change : {dev}.")
    p = Paiement(cible=data.cible, cible_id=data.id, objet=data.objet, mois=data.mois, montant=data.montant, devise=dev,
                 montant_xof=Decimal(str(round(en_xof, 2))), moyen=data.moyen, reference=data.reference)
    db.add(p)
    appliquer(db, p)
    db.commit()
    return option_json(p)


def option_json(p: Paiement, nom: str = "") -> dict:
    return {"id": p.id, "cible": p.cible, "cible_id": p.cible_id, "nom": nom, "objet": p.objet, "mois": p.mois,
            "montant": float(p.montant), "devise": p.devise, "montant_xof": float(p.montant_xof), "moyen": p.moyen,
            "reference": p.reference, "en_ligne": p.en_ligne, "fin": p.fin.isoformat() if p.fin else None,
            "cree_le": p.cree_le.isoformat()}


def bornes_mois(mois: str) -> tuple[datetime, datetime]:
    try:
        debut = datetime.strptime(mois + "-01", "%Y-%m-%d").replace(tzinfo=timezone.utc)
    except ValueError:
        raise HTTPException(422, "Mois attendu au format AAAA-MM.")
    return debut, datetime.combine(ajouter_mois(debut.date(), 1), datetime.min.time(), tzinfo=timezone.utc)


@router.get("/admin/revenus", dependencies=[Depends(admin)])
def revenus(mois: str = "", db: Session = Depends(session)):
    """Ce que le réseau a gagné dans le mois (AAAA-MM, défaut : mois en cours), en F CFA."""
    from app.commandes import commissions_du_mois
    mois = mois or date.today().strftime("%Y-%m")
    debut, fin = bornes_mois(mois)
    opts = db.scalars(select(Paiement).where(Paiement.statut == "payee", Paiement.cree_le >= debut, Paiement.cree_le < fin)
                      .order_by(Paiement.cree_le.desc())).all()
    noms_b = {b.id: b.nom for b in db.scalars(select(Boutique).where(Boutique.id.in_([p.cible_id for p in opts if p.cible == "boutique"] or [0])))}
    noms_s = {c.id: c.nom for c in db.scalars(select(Compte).where(Compte.id.in_([p.cible_id for p in opts if p.cible == "salon"] or [0])))}
    une = round(sum(float(p.montant_xof) for p in opts if p.objet == "une"), 2)
    pro = round(sum(float(p.montant_xof) for p in opts if p.objet == "pro"), 2)
    com = commissions_du_mois(db, debut, fin)
    return {"mois": mois, "total_xof": round(une + pro + com["ventes_xof"] + com["acomptes_xof"], 2),
            "commissions_ventes_xof": com["ventes_xof"], "commissions_acomptes_xof": com["acomptes_xof"],
            "une_xof": une, "pro_xof": pro, "volume_ventes_xof": com["volume_xof"], "nb_ventes": com["nb_ventes"],
            "nb_acomptes": com["nb_acomptes"],
            "options": [option_json(p, (noms_b if p.cible == "boutique" else noms_s).get(p.cible_id, "")) for p in opts]}


@router.put("/admin/taux", dependencies=[Depends(admin)])
def corriger(data: TauxIn, db: Session = Depends(session)):
    try:
        manuels = devises.corriger_taux(db, data.devise, data.pour_un_euro)
    except ValueError as e:
        raise HTTPException(422, str(e))
    return {"manuels": manuels, **{k: v for k, v in devises.taux_actuels(db).items() if k != "manuels"}}
