"""Commandes de mèches et de produits payées dans l'application, avec argent protégé et commission.

1. L'acheteur (salon, cliente ou autre vendeur) commande dans une boutique et paie (`app.paiements`).
2. Une fois payée : le vendeur voit la commande et le numéro de l'acheteur ; l'acheteur voit le WhatsApp du
   vendeur pour la livraison.
3. Le vendeur la marque « expédiée » (ou prête, en retrait) ; l'acheteur confirme la réception. Sans réponse
   7 jours après l'expédition, la réception est confirmée d'office.
4. Reçue : le montant net (total moins la commission du réseau) est dû au vendeur ; l'administration le verse
   (Mobile Money…) et l'enregistre. Un problème signalé avant la réception bloque le versement jusqu'à décision.

Les acomptes des salons (`app.salons`) suivent le même chemin : dus au salon une fois la date passée.
"""
import json
import secrets
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, Numeric, String, Text, false, select
from sqlalchemy.orm import Mapped, Session, mapped_column

from app import devises, paiements
from app.admin import admin
from app.boutiques import Article, Boutique, visible
from app.comptes import Compte, compte_courant, exiger
from app.db import Base, session
from app.pays import devise
from app.reglages import offre
from app.salons import Demande, Salon

router = APIRouter(prefix="/api", tags=["commandes"])
_maintenant = lambda: datetime.now(timezone.utc)  # noqa: E731
CONFIRMATION_AUTO = timedelta(days=7)
STATUTS = ("a_payer", "payee", "expediee", "recue", "versee", "litige", "annulee")


class Commande(Base):
    __tablename__ = "carnet_commandes"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    reference: Mapped[str] = mapped_column(String(20), unique=True, index=True)
    acheteur_id: Mapped[int] = mapped_column(ForeignKey("carnet_comptes.id"), index=True)
    boutique_id: Mapped[int] = mapped_column(ForeignKey("carnet_boutiques.id"), index=True)
    lignes: Mapped[str] = mapped_column(Text)
    total: Mapped[Decimal] = mapped_column(Numeric(14, 2))
    devise: Mapped[str] = mapped_column(String(3))
    commission_pct: Mapped[Decimal] = mapped_column(Numeric(5, 2))
    commission: Mapped[Decimal] = mapped_column(Numeric(14, 2))
    net_vendeur: Mapped[Decimal] = mapped_column(Numeric(14, 2))
    mode: Mapped[str] = mapped_column(String(10), default="retrait")  # retrait | livraison
    adresse: Mapped[str] = mapped_column(String(200), default="")
    note: Mapped[str] = mapped_column(String(300), default="")
    statut: Mapped[str] = mapped_column(String(10), default="a_payer")
    probleme: Mapped[str] = mapped_column(String(500), default="")
    demo: Mapped[bool] = mapped_column(Boolean, default=False, server_default=false())
    cree_le: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_maintenant)
    payee_le: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    expediee_le: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    recue_le: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class Versement(Base):
    """Argent reversé par le réseau à un vendeur ou un salon, ou remboursé à une cliente."""
    __tablename__ = "carnet_versements"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    beneficiaire: Mapped[str] = mapped_column(String(12))  # boutique | salon | remboursement
    beneficiaire_id: Mapped[int] = mapped_column(Integer, index=True)
    montant: Mapped[Decimal] = mapped_column(Numeric(14, 2))
    devise: Mapped[str] = mapped_column(String(3))
    moyen: Mapped[str] = mapped_column(String(20), default="")
    reference: Mapped[str] = mapped_column(String(60), default="")
    elements: Mapped[str] = mapped_column(Text, default="[]")
    cree_le: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_maintenant)


class LigneIn(BaseModel):
    article_id: int
    qte: int = Field(ge=1, le=100)


class CommandeIn(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    boutique_id: int
    lignes: list[LigneIn] = Field(min_length=1, max_length=30)
    mode: str = Field(default="retrait", pattern="^(retrait|livraison)$")
    adresse: str = Field(default="", max_length=200)
    note: str = Field(default="", max_length=300)
    retour: str = Field(default="", max_length=300)


class RetourIn(BaseModel):
    retour: str = Field(default="", max_length=300)


class ProblemeIn(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    texte: str = Field(min_length=5, max_length=500)


class DecisionIn(BaseModel):
    statut: str = Field(pattern="^(recue|annulee)$")


class VersementIn(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    beneficiaire: str = Field(pattern="^(boutique|salon|remboursement)$")
    id: int
    moyen: str = Field(default="", max_length=20)
    reference: str = Field(default="", max_length=60)


def commande_json(c: Commande, b: Boutique | None = None, acheteur: Compte | None = None, pour: str = "") -> dict:
    payee = c.statut not in ("a_payer", "annulee")
    d = {"id": c.id, "reference": c.reference, "boutique_id": c.boutique_id, "lignes": json.loads(c.lignes),
         "total": float(c.total), "devise": c.devise, "mode": c.mode, "adresse": c.adresse, "note": c.note,
         "statut": c.statut, "probleme": c.probleme, "demo": c.demo, "cree_le": c.cree_le.isoformat(),
         "expediee_le": c.expediee_le.isoformat() if c.expediee_le else None}
    if pour in ("vendeur", "admin"):
        d.update(commission=float(c.commission), commission_pct=float(c.commission_pct), net_vendeur=float(c.net_vendeur))
    if b is not None:
        d["boutique"] = {"id": b.id, "nom": b.nom, "ville": b.ville, "quartier": b.quartier, "adresse": b.adresse,
                         "whatsapp": b.whatsapp if payee else ""}
    if acheteur is not None and (payee or pour == "admin"):
        d["acheteur"] = {"nom": acheteur.nom, "telephone": acheteur.telephone, "ville": acheteur.ville}
    return d


def confirmer_d_office(db: Session) -> None:
    limite = _maintenant() - CONFIRMATION_AUTO
    for c in db.scalars(select(Commande).where(Commande.statut == "expediee", Commande.expediee_le < limite)):
        c.statut, c.recue_le = "recue", _maintenant()
    db.commit()


@paiements.quand_paye("commande")
def _commande_payee(db: Session, tx) -> None:
    c = db.get(Commande, tx.objet_id)
    if c and c.statut == "a_payer":
        c.statut, c.payee_le, c.demo = "payee", _maintenant(), tx.fournisseur == "demo"


# ------------------------------------------------------------- acheteur
@router.post("/commandes", status_code=201)
def commander(data: CommandeIn, request: Request, compte: Compte = Depends(compte_courant), db: Session = Depends(session)):
    b = db.get(Boutique, data.boutique_id)
    if not b or not visible(b):
        raise HTTPException(404, "Boutique introuvable.")
    if b.compte_id == compte.id:
        raise HTTPException(409, "Vous ne pouvez pas commander dans votre propre boutique.")
    if data.mode == "livraison" and not b.livraison and not b.international:
        raise HTTPException(422, "Cette boutique ne livre pas : choisissez le retrait.")
    if data.mode == "livraison" and not data.adresse:
        raise HTTPException(422, "Indiquez l'adresse de livraison.")
    articles = {a.id: a for a in db.scalars(select(Article).where(Article.id.in_([l.article_id for l in data.lignes])))}
    lignes, total = [], Decimal("0")
    for l in data.lignes:
        a = articles.get(l.article_id)
        if not a or a.boutique_id != b.id:
            raise HTTPException(422, "Article introuvable dans cette boutique.")
        if not a.disponible:
            raise HTTPException(409, f"« {a.nom} » est épuisé.")
        lignes.append({"article_id": a.id, "nom": a.nom, "couleur": a.couleur, "longueur": a.longueur,
                       "prix": float(a.prix), "qte": l.qte})
        total += a.prix * l.qte  # prix lus sur le serveur : l'application ne peut pas imposer les siens
    dev = devise(b.pays)
    total = paiements.montant_payable(float(total), dev)
    pct = Decimal(str(offre(db)["commission_pct"]))
    commission = (total * pct / 100).quantize(Decimal("0.01"))
    c = Commande(reference="C" + secrets.token_hex(5).upper(), acheteur_id=compte.id, boutique_id=b.id,
                 lignes=json.dumps(lignes, ensure_ascii=False), total=total, devise=dev, commission_pct=pct,
                 commission=commission, net_vendeur=total - commission, mode=data.mode, adresse=data.adresse, note=data.note)
    db.add(c)
    db.flush()
    p = paiements.creer_paiement(db, request, compte, "commande", c.id, float(total), dev, f"Commande {c.reference} - {b.nom}", data.retour)
    return {"commande": commande_json(c, b), "paiement": p}


def _ma_commande(db: Session, compte: Compte, commande_id: int) -> Commande:
    c = db.get(Commande, commande_id)
    if not c or c.acheteur_id != compte.id:
        raise HTTPException(404, "Commande introuvable.")
    return c


@router.post("/commandes/{commande_id}/payer", status_code=201)
def repayer(commande_id: int, request: Request, data: RetourIn | None = None, compte: Compte = Depends(compte_courant),
            db: Session = Depends(session)):
    c = _ma_commande(db, compte, commande_id)
    if c.statut != "a_payer":
        raise HTTPException(409, "Cette commande n'attend pas de paiement.")
    b = db.get(Boutique, c.boutique_id)
    return paiements.creer_paiement(db, request, compte, "commande", c.id, float(c.total), c.devise, f"Commande {c.reference} - {b.nom}",
                                    data.retour if data else "")


@router.get("/mes-commandes")
def mes_commandes(compte: Compte = Depends(compte_courant), db: Session = Depends(session)):
    confirmer_d_office(db)
    lignes = db.execute(select(Commande, Boutique).join(Boutique, Commande.boutique_id == Boutique.id)
                        .where(Commande.acheteur_id == compte.id).order_by(Commande.cree_le.desc()).limit(200)).all()
    return [commande_json(c, b) for c, b in lignes]


@router.post("/mes-commandes/{commande_id}/recue")
def reception(commande_id: int, compte: Compte = Depends(compte_courant), db: Session = Depends(session)):
    c = _ma_commande(db, compte, commande_id)
    if c.statut not in ("payee", "expediee", "litige"):
        raise HTTPException(409, "Cette commande ne peut pas être confirmée.")
    c.statut, c.recue_le = "recue", _maintenant()
    db.commit()
    return commande_json(c, db.get(Boutique, c.boutique_id))


@router.post("/mes-commandes/{commande_id}/probleme")
def probleme(commande_id: int, data: ProblemeIn, compte: Compte = Depends(compte_courant), db: Session = Depends(session)):
    c = _ma_commande(db, compte, commande_id)
    if c.statut not in ("payee", "expediee"):
        raise HTTPException(409, "Un problème se signale avant de confirmer la réception.")
    c.statut, c.probleme = "litige", data.texte
    db.commit()
    return commande_json(c, db.get(Boutique, c.boutique_id))


# ------------------------------------------------------------- vendeur
@router.get("/ma-boutique/commandes")
def commandes_recues(compte: Compte = Depends(exiger("vendeur")), db: Session = Depends(session)):
    confirmer_d_office(db)
    b = db.scalar(select(Boutique).where(Boutique.compte_id == compte.id))
    if not b:
        return []
    lignes = db.execute(select(Commande, Compte).join(Compte, Commande.acheteur_id == Compte.id)
                        .where(Commande.boutique_id == b.id, Commande.statut != "a_payer")
                        .order_by(Commande.cree_le.desc()).limit(200)).all()
    return [commande_json(c, acheteur=a, pour="vendeur") for c, a in lignes]


@router.post("/ma-boutique/commandes/{commande_id}/expediee")
def expedier(commande_id: int, compte: Compte = Depends(exiger("vendeur")), db: Session = Depends(session)):
    b = db.scalar(select(Boutique).where(Boutique.compte_id == compte.id))
    c = db.get(Commande, commande_id)
    if not b or not c or c.boutique_id != b.id:
        raise HTTPException(404, "Commande introuvable.")
    if c.statut != "payee":
        raise HTTPException(409, "Seule une commande payée peut être expédiée.")
    c.statut, c.expediee_le = "expediee", _maintenant()
    db.commit()
    return commande_json(c, acheteur=db.get(Compte, c.acheteur_id), pour="vendeur")


# ------------------------------------------------------------- administration
def _acomptes_dus(db: Session):
    """Acomptes payés dont la date est passée, pas encore versés au salon (hors demandes refusées par le salon)."""
    return db.scalars(select(Demande).where(Demande.acompte_paye.is_(True), Demande.acompte_verse.is_(False),
                                            Demande.statut != "refusee", Demande.date < date.today().isoformat())).all()


def _remboursements(db: Session):
    """Acomptes payés puis rendus impossibles par le salon : à rembourser à la cliente."""
    return db.scalars(select(Demande).where(Demande.acompte_paye.is_(True), Demande.acompte_verse.is_(False),
                                            Demande.statut == "refusee")).all()


@router.get("/admin/versements", dependencies=[Depends(admin)])
def a_verser(db: Session = Depends(session)):
    """Ce que le réseau doit verser : vendeurs (commandes reçues), salons (acomptes), clientes (remboursements)."""
    confirmer_d_office(db)
    dus = []
    par_boutique: dict[int, list[Commande]] = {}
    for c in db.scalars(select(Commande).where(Commande.statut == "recue", Commande.demo.is_(False))):
        par_boutique.setdefault(c.boutique_id, []).append(c)
    for bid, cs in par_boutique.items():
        b = db.get(Boutique, bid)
        dus.append({"beneficiaire": "boutique", "id": bid, "nom": b.nom, "pays": b.pays,
                    "numero": b.paiement_numero or b.whatsapp, "moyen": b.paiement_moyen or "",
                    "montant": float(sum(c.net_vendeur for c in cs)), "devise": cs[0].devise, "nb": len(cs)})
    par_salon: dict[int, list[Demande]] = {}
    for d in _acomptes_dus(db):
        par_salon.setdefault(d.salon_id, []).append(d)
    for sid, ds in par_salon.items():
        s = db.get(Salon, sid)
        dus.append({"beneficiaire": "salon", "id": sid, "nom": s.nom, "pays": s.pays,
                    "numero": s.paiement_numero or s.whatsapp, "moyen": s.paiement_moyen or "",
                    "montant": float(sum(d.acompte - (d.acompte_commission or 0) for d in ds)),
                    "devise": ds[0].devise or devise(s.pays), "nb": len(ds)})
    for d in _remboursements(db):
        cl = db.get(Compte, d.cliente_id)
        dus.append({"beneficiaire": "remboursement", "id": d.id, "nom": f"{cl.nom} (acompte, salon a annulé)", "pays": cl.pays,
                    "numero": cl.telephone, "moyen": "", "montant": float(d.acompte), "devise": d.devise, "nb": 1})
    litiges = db.execute(select(Commande, Boutique, Compte).join(Boutique, Commande.boutique_id == Boutique.id)
                         .join(Compte, Commande.acheteur_id == Compte.id).where(Commande.statut == "litige")).all()
    return {"a_verser": dus, "litiges": [commande_json(c, b, a, pour="admin") for c, b, a in litiges]}


@router.post("/admin/versements", status_code=201, dependencies=[Depends(admin)])
def verser(data: VersementIn, db: Session = Depends(session)):
    """Enregistre un versement fait par l'administration et solde les éléments correspondants."""
    if data.beneficiaire == "boutique":
        elems = db.scalars(select(Commande).where(Commande.boutique_id == data.id, Commande.statut == "recue",
                                                  Commande.demo.is_(False))).all()
        montant = sum(c.net_vendeur for c in elems)
        for c in elems:
            c.statut = "versee"
    elif data.beneficiaire == "salon":
        elems = [d for d in _acomptes_dus(db) if d.salon_id == data.id]
        montant = sum(d.acompte - (d.acompte_commission or 0) for d in elems)
        for d in elems:
            d.acompte_verse = True
    else:
        elems = [d for d in _remboursements(db) if d.id == data.id]
        montant = sum(d.acompte for d in elems)
        for d in elems:
            d.acompte_verse = True
            d.acompte_commission = Decimal("0")
    if not elems:
        raise HTTPException(409, "Rien à verser.")
    dev = elems[0].devise or "XOF"
    v = Versement(beneficiaire=data.beneficiaire, beneficiaire_id=data.id, montant=montant, devise=dev, moyen=data.moyen,
                  reference=data.reference, elements=json.dumps([e.id for e in elems]))
    db.add(v)
    db.commit()
    return {"id": v.id, "montant": float(montant), "devise": dev, "nb": len(elems)}


@router.post("/admin/commandes/{commande_id}", dependencies=[Depends(admin)])
def decider(commande_id: int, data: DecisionIn, db: Session = Depends(session)):
    """Litige : « recue » (le vendeur sera payé) ou « annulee » (rembourser l'acheteur hors application)."""
    c = db.get(Commande, commande_id)
    if not c or c.statut != "litige":
        raise HTTPException(404, "Litige introuvable.")
    c.statut = data.statut
    if data.statut == "recue":
        c.recue_le = _maintenant()
    db.commit()
    return commande_json(c, pour="admin")


def commissions_du_mois(db: Session, debut: datetime, fin: datetime) -> dict:
    """Commissions gagnées (en F CFA) sur les ventes et les acomptes payés dans le mois, hors démonstration."""
    t = devises.taux_actuels(db)["taux"]
    en_xof = lambda m, dev: devises.convertir(float(m), dev, "XOF", t) or 0  # noqa: E731
    ventes = db.scalars(select(Commande).where(Commande.payee_le >= debut, Commande.payee_le < fin,
                                               Commande.demo.is_(False), Commande.statut != "annulee")).all()
    acomptes = db.scalars(select(Demande).where(Demande.acompte_paye_le >= debut, Demande.acompte_paye_le < fin)).all()
    demo = {tx.objet_id for tx in db.scalars(select(paiements.Transaction).where(
        paiements.Transaction.objet == "acompte", paiements.Transaction.fournisseur == "demo"))}
    acomptes = [d for d in acomptes if d.id not in demo]
    return {"ventes_xof": round(sum(en_xof(c.commission, c.devise) for c in ventes), 2),
            "volume_xof": round(sum(en_xof(c.total, c.devise) for c in ventes), 2), "nb_ventes": len(ventes),
            "acomptes_xof": round(sum(en_xof(d.acompte_commission or 0, d.devise or "XOF") for d in acomptes), 2),
            "nb_acomptes": len(acomptes)}


# ------------------------------------------------------------- Salon Pro : carnet sauvegardé en ligne
class Sauvegarde(Base):
    __tablename__ = "carnet_sauvegardes"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    compte_id: Mapped[int] = mapped_column(ForeignKey("carnet_comptes.id"), unique=True, index=True)
    donnees: Mapped[str] = mapped_column(Text)
    maj_le: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_maintenant, onupdate=_maintenant)


MAX_SAUVEGARDE = 3_000_000


@router.put("/mon-carnet")
async def sauvegarder(request: Request, compte: Compte = Depends(exiger("salon")), db: Session = Depends(session)):
    from app.comptes import est_pro
    if not est_pro(compte):
        raise HTTPException(402, "La sauvegarde en ligne fait partie de Salon Pro.")
    corps = await request.body()
    if len(corps) > MAX_SAUVEGARDE:
        raise HTTPException(413, "Carnet trop volumineux pour la sauvegarde en ligne.")
    try:
        contenu = json.loads(corps)
        assert isinstance(contenu, dict) and contenu.get("app") == "carnet-salon"
    except Exception:
        raise HTTPException(422, "Sauvegarde invalide.")
    s = db.scalar(select(Sauvegarde).where(Sauvegarde.compte_id == compte.id))
    if s is None:
        s = Sauvegarde(compte_id=compte.id, donnees=corps.decode())
        db.add(s)
    else:
        s.donnees = corps.decode()
    db.commit()
    return {"maj_le": s.maj_le.isoformat()}


@router.get("/mon-carnet")
def recuperer(compte: Compte = Depends(exiger("salon")), db: Session = Depends(session)):
    s = db.scalar(select(Sauvegarde).where(Sauvegarde.compte_id == compte.id))
    if not s:
        return None
    return {"maj_le": s.maj_le.isoformat(), "carnet": json.loads(s.donnees)}
