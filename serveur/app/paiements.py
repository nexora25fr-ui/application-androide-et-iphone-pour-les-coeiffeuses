"""Paiement dans l'application : CinetPay (Mobile Money et cartes), ou mode démonstration.

Configuration (variables d'environnement Render, jamais dans GitHub) :
- CINETPAY_APIKEY et CINETPAY_SITE_ID : compte marchand CinetPay ;
- CINETPAY_CANAUX (facultatif) : ALL (défaut), MOBILE_MONEY, CREDIT_CARD ou WALLET ;
- PUBLIC_URL (facultatif) : adresse publique du serveur ; à défaut RENDER_EXTERNAL_URL (fournie par Render) ;
- APP_URLS (facultatif) : adresses du site de l'application (séparées par des virgules) vers lesquelles
  ramener l'acheteur après paiement ; le site GitHub Pages du dépôt est autorisé d'office ;
- PAIEMENT_DEMO=1 : paiements fictifs pour essayer, SEULEMENT sans clés CinetPay. Ne jamais l'activer avec de
  vrais utilisateurs : rien n'est encaissé.

Déroulé : le serveur crée une transaction et obtient de CinetPay une adresse de paiement ; l'acheteur paie ;
CinetPay prévient le serveur (notification) ; le serveur VÉRIFIE toujours auprès de CinetPay (montant, monnaie,
statut) avant de considérer la transaction payée, puis appelle l'action liée (commande payée, acompte réglé…).
"""
import html
import json
import os
import secrets
import time
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from decimal import Decimal, ROUND_CEILING
from typing import Callable

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import HTMLResponse, PlainTextResponse
from sqlalchemy import DateTime, Integer, Numeric, String, Text, select
from sqlalchemy.orm import Mapped, Session, mapped_column

from app.comptes import Compte
from app.db import Base, session

router = APIRouter(tags=["paiements"])
_maintenant = lambda: datetime.now(timezone.utc)  # noqa: E731
CINETPAY = "https://api-checkout.cinetpay.com/v2/payment"
MONNAIES_CINETPAY = {"XOF", "XAF", "CDF", "GNF", "USD"}
SANS_DECIMALES = {"XOF", "XAF", "CDF", "GNF"}

# objet -> action à exécuter une fois le paiement confirmé (déclarées par les autres modules)
SUR_PAIEMENT: dict[str, Callable] = {}


def quand_paye(objet: str):
    def enregistrer(fonction):
        SUR_PAIEMENT[objet] = fonction
        return fonction
    return enregistrer


class Transaction(Base):
    __tablename__ = "carnet_transactions"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    reference: Mapped[str] = mapped_column(String(40), unique=True, index=True)
    objet: Mapped[str] = mapped_column(String(20))
    objet_id: Mapped[int] = mapped_column(Integer)
    compte_id: Mapped[int] = mapped_column(Integer, index=True)
    montant: Mapped[Decimal] = mapped_column(Numeric(14, 2))
    devise: Mapped[str] = mapped_column(String(3))
    statut: Mapped[str] = mapped_column(String(12), default="en_attente")  # en_attente | payee | echouee
    fournisseur: Mapped[str] = mapped_column(String(12))  # cinetpay | demo
    url: Mapped[str] = mapped_column(Text, default="")
    details: Mapped[str] = mapped_column(Text, default="")
    cree_le: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_maintenant)
    payee_le: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


def fournisseur() -> str | None:
    if os.getenv("CINETPAY_APIKEY") and os.getenv("CINETPAY_SITE_ID"):
        return "cinetpay"
    if os.getenv("PAIEMENT_DEMO") == "1":
        return "demo"
    return None


def actif() -> bool:
    return fournisseur() is not None


def payable(devise: str) -> bool:
    """Paiement en ligne ouvert ET monnaie encaissable (sinon, contact direct par WhatsApp)."""
    return actif() and devise in MONNAIES_CINETPAY


def adresse_publique(request: Request | None = None) -> str:
    url = os.getenv("PUBLIC_URL") or os.getenv("RENDER_EXTERNAL_URL") or (str(request.base_url) if request else "")
    return url.rstrip("/")


def retour_autorise(url: str, base: str) -> str:
    """Adresse de l'application où revenir après paiement, si elle fait partie des adresses connues."""
    autorisees = [u.strip() for u in os.getenv("APP_URLS", "").split(",") if u.strip()]
    autorisees += [base + "/", "https://nexora25fr-ui.github.io/"]
    return url if url and any(url.startswith(a) for a in autorisees) else ""


def montant_payable(montant: float, devise: str) -> Decimal:
    """CinetPay attend un montant entier multiple de 5 en F CFA (et GNF, CDF) : arrondi au-dessus."""
    m = Decimal(str(montant))
    if devise in SANS_DECIMALES:
        return (m / 5).to_integral_value(ROUND_CEILING) * 5
    return m.quantize(Decimal("0.01"), rounding=ROUND_CEILING)


def _post_json(url: str, corps: dict) -> dict:
    req = urllib.request.Request(url, data=json.dumps(corps).encode(), headers={"Content-Type": "application/json"}, method="POST")
    with urllib.request.urlopen(req, timeout=20) as r:
        return json.load(r)


def creer_paiement(db: Session, request: Request, compte: Compte, objet: str, objet_id: int,
                   montant: float, devise: str, description: str, retour_app: str = "") -> dict:
    four = fournisseur()
    if four is None:
        raise HTTPException(503, "Le paiement en ligne n'est pas encore ouvert sur le réseau.")
    if devise not in MONNAIES_CINETPAY:
        raise HTTPException(422, f"Paiement en ligne indisponible en {devise} pour l'instant.")
    a_payer = montant_payable(montant, devise)
    if a_payer < 100 and devise in SANS_DECIMALES:
        raise HTTPException(422, "Montant trop faible pour un paiement en ligne (100 minimum).")
    tx = Transaction(reference="CS" + secrets.token_hex(10).upper(), objet=objet, objet_id=objet_id, compte_id=compte.id,
                     montant=a_payer, devise=devise, fournisseur=four)
    db.add(tx)
    db.flush()
    base = adresse_publique(request)
    app = retour_autorise(retour_app, base)
    retour = f"{base}/paiement/retour?ref={tx.reference}" + ("&app=" + urllib.parse.quote(app, safe="") if app else "")
    if four == "demo":
        tx.url = f"{base}/paiement/demo/{tx.reference}" + ("?app=" + urllib.parse.quote(app, safe="") if app else "")
    else:
        corps = {"apikey": os.environ["CINETPAY_APIKEY"], "site_id": os.environ["CINETPAY_SITE_ID"],
                 "transaction_id": tx.reference, "amount": int(a_payer) if devise in SANS_DECIMALES else float(a_payer),
                 "currency": devise, "description": description[:120], "lang": "fr",
                 "channels": os.getenv("CINETPAY_CANAUX", "ALL"),
                 "notify_url": f"{base}/api/paiements/notification",
                 "return_url": retour,
                 "customer_id": str(compte.id), "customer_name": compte.nom[:60], "customer_surname": compte.nom[:60],
                 "customer_phone_number": compte.telephone, "customer_city": compte.ville[:60],
                 "customer_country": compte.pays, "metadata": f"{objet}:{objet_id}"}
        try:
            r = _post_json(CINETPAY, corps)
        except Exception:
            db.rollback()
            raise HTTPException(502, "Le service de paiement ne répond pas. Réessayez dans un instant.")
        if str(r.get("code")) != "201" or not (r.get("data") or {}).get("payment_url"):
            db.rollback()
            raise HTTPException(502, "Le service de paiement a refusé la demande : " + str(r.get("description") or r.get("message") or ""))
        tx.url = r["data"]["payment_url"]
    db.commit()
    return {"reference": tx.reference, "url": tx.url, "montant": float(a_payer), "devise": devise}


# ------------------------------------------------------------- vérification
_DERNIERE_VERIF: dict[str, float] = {}


def _etat_cinetpay(tx: Transaction) -> tuple[str, dict]:
    r = _post_json(CINETPAY + "/check", {"apikey": os.environ["CINETPAY_APIKEY"], "site_id": os.environ["CINETPAY_SITE_ID"],
                                         "transaction_id": tx.reference})
    d = r.get("data") or {}
    statut = d.get("status", "")
    if statut == "ACCEPTED":
        ok = Decimal(str(d.get("amount", "0"))) >= tx.montant and d.get("currency", tx.devise) == tx.devise
        return ("payee" if ok else "echouee"), d
    if statut in ("REFUSED", "CANCELED", "CANCELLED", "FAILED"):
        return "echouee", d
    return "en_attente", d


def confirmer(db: Session, tx: Transaction, statut: str, details: dict | None = None) -> None:
    if tx.statut != "en_attente":
        return
    tx.statut = statut
    tx.details = json.dumps(details or {}, ensure_ascii=False)[:2000]
    if statut == "payee":
        tx.payee_le = _maintenant()
        action = SUR_PAIEMENT.get(tx.objet)
        if action:
            action(db, tx)
    db.commit()


def verifier(db: Session, tx: Transaction, force: bool = False) -> None:
    if tx.statut != "en_attente" or tx.fournisseur != "cinetpay":
        return
    if not force and time.time() - _DERNIERE_VERIF.get(tx.reference, 0) < 10:
        return
    _DERNIERE_VERIF[tx.reference] = time.time()
    try:
        statut, details = _etat_cinetpay(tx)
    except Exception:
        return
    if statut != "en_attente":
        confirmer(db, tx, statut, details)


def _tx(db: Session, reference: str) -> Transaction:
    tx = db.scalar(select(Transaction).where(Transaction.reference == reference))
    if not tx:
        raise HTTPException(404, "Paiement introuvable.")
    return tx


@router.get("/api/paiements/{reference}")
def etat(reference: str, db: Session = Depends(session)):
    tx = _tx(db, reference)
    verifier(db, tx)
    return {"reference": tx.reference, "statut": tx.statut, "objet": tx.objet, "objet_id": tx.objet_id,
            "montant": float(tx.montant), "devise": tx.devise, "demo": tx.fournisseur == "demo"}


@router.api_route("/api/paiements/notification", methods=["GET", "POST"])
async def notification(request: Request, db: Session = Depends(session)):
    """Appelée par CinetPay. On ne croit pas le message : on revérifie auprès de CinetPay."""
    if request.method == "GET":
        return PlainTextResponse("ok")
    form = dict(await request.form())
    reference = str(form.get("cpm_trans_id") or form.get("transaction_id") or "")
    tx = db.scalar(select(Transaction).where(Transaction.reference == reference))
    if tx:
        verifier(db, tx, force=True)
    return PlainTextResponse("ok")


def _page(titre: str, corps: str) -> HTMLResponse:
    return HTMLResponse(f"""<!doctype html><html lang="fr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{html.escape(titre)}</title><style>body{{font:17px/1.5 system-ui,sans-serif;margin:0;background:#fff;color:#22151e}}
header{{background:#5a1846;color:#fff;padding:28px 20px}}h1{{margin:0;font-size:28px}}main{{padding:20px;max-width:560px;margin:auto}}
.btn{{display:inline-block;padding:14px 20px;border-radius:12px;background:#5a1846;color:#fff;text-decoration:none;font-weight:700;border:0;font-size:16px;margin:6px 6px 0 0;cursor:pointer}}
.gris{{background:#eee;color:#22151e}}</style></head><body><header><h1>{html.escape(titre)}</h1></header><main>{corps}</main></body></html>""")


@router.api_route("/paiement/retour", methods=["GET", "POST"])
def retour(request: Request, ref: str = "", app: str = "", db: Session = Depends(session)):
    tx = db.scalar(select(Transaction).where(Transaction.reference == ref)) if ref else None
    if tx:
        verifier(db, tx, force=True)
    statut = tx.statut if tx else "inconnu"
    message = {"payee": "Paiement reçu. Merci !", "echouee": "Le paiement n'a pas abouti. Vous pouvez réessayer depuis l'application.",
               "en_attente": "Paiement en cours de confirmation : l'application se mettra à jour d'elle-même."}.get(statut, "Paiement introuvable.")
    cible = (retour_autorise(app, adresse_publique(request)) or "/").split("?")[0] + "?paiement=" + urllib.parse.quote(ref)
    return _page("Carnet du salon", f"<p>{html.escape(message)}</p><p>Revenez dans l'application Carnet du salon pour suivre la suite.</p>"
                                    f"<a class='btn' href='{html.escape(cible)}'>Revenir au Carnet du salon</a>")


@router.get("/paiement/demo/{reference}")
def page_demo(reference: str, app: str = "", db: Session = Depends(session)):
    if fournisseur() != "demo":
        raise HTTPException(404, "Mode démonstration inactif.")
    tx = _tx(db, reference)
    return _page("Paiement de démonstration", f"<p><b>Aucun argent n'est encaissé.</b> Ce mode sert seulement à essayer l'application.</p>"
                 f"<p>Montant : <b>{html.escape(str(tx.montant))} {html.escape(tx.devise)}</b></p>"
                 f"<form method='post' action='/paiement/demo/{html.escape(reference)}?ok=1&app={urllib.parse.quote(app, safe='')}'><button class='btn'>Simuler un paiement réussi</button></form>"
                 f"<form method='post' action='/paiement/demo/{html.escape(reference)}?ok=0&app={urllib.parse.quote(app, safe='')}'><button class='btn gris'>Simuler un échec</button></form>")


@router.post("/paiement/demo/{reference}")
def payer_demo(request: Request, reference: str, ok: int = 1, app: str = "", db: Session = Depends(session)):
    if fournisseur() != "demo":
        raise HTTPException(404, "Mode démonstration inactif.")
    tx = _tx(db, reference)
    confirmer(db, tx, "payee" if ok else "echouee", {"demo": True})
    return retour(request, reference, app, db)
