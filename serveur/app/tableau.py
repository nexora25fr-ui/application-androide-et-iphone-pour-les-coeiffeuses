"""Tableaux de bord : ce que rapporte la présence sur le réseau, pour un vendeur et pour un salon.

Visites et apparitions viennent des compteurs anonymes (`app.stats`) ; ventes et acomptes des
paiements réels (hors démonstration). Les sommes sont dans la monnaie de la boutique ou du salon.
"""
import json
from datetime import date, datetime, time, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app import paiements, stats
from app.boutiques import Boutique, a_la_une
from app.commandes import Commande
from app.comptes import Compte, exiger
from app.db import session
from app.pays import devise
from app.salons import Demande, Salon

router = APIRouter(prefix="/api", tags=["tableaux de bord"])
EN_COURS = ("payee", "expediee", "litige")


def _debut(jours: int) -> datetime:
    return datetime.combine(date.today() - timedelta(days=jours - 1), time.min, tzinfo=timezone.utc)


def _arrondi(x) -> float:
    return round(float(x or 0), 2)


@router.get("/ma-boutique/stats")
def stats_boutique(jours: int = Query(30, ge=1, le=90), compte: Compte = Depends(exiger("vendeur")),
                   db: Session = Depends(session)):
    b = db.scalar(select(Boutique).where(Boutique.compte_id == compte.id))
    if not b:
        raise HTTPException(404, "Créez d'abord la fiche de votre boutique.")
    debut = _debut(jours)
    ventes = db.scalars(select(Commande).where(Commande.boutique_id == b.id, Commande.demo.is_(False),
                                               Commande.payee_le >= debut, Commande.statut != "annulee")).all()
    top: dict[str, dict] = {}
    for c in ventes:
        for ligne in json.loads(c.lignes):
            t = top.setdefault(ligne["nom"], {"nom": ligne["nom"], "qte": 0, "montant": 0.0})
            t["qte"] += int(ligne["qte"])
            t["montant"] += float(ligne["prix"]) * int(ligne["qte"])
    a_venir = db.scalars(select(Commande).where(Commande.boutique_id == b.id, Commande.demo.is_(False),
                                                Commande.statut.in_(EN_COURS + ("recue",)))).all()
    return {"jours": jours, "devise": devise(b.pays), **stats.resume(db, "boutique", b.id, jours),
            "commandes": len(ventes), "chiffre": _arrondi(sum(c.total for c in ventes)),
            "commission": _arrondi(sum(c.commission for c in ventes)), "net": _arrondi(sum(c.net_vendeur for c in ventes)),
            "a_recevoir": _arrondi(sum(c.net_vendeur for c in a_venir if c.statut == "recue")),
            "en_cours": _arrondi(sum(c.net_vendeur for c in a_venir if c.statut in EN_COURS)),
            "meilleurs": sorted(({**t, "montant": _arrondi(t["montant"])} for t in top.values()),
                                key=lambda t: (-t["qte"], -t["montant"]))[:5],
            "une": a_la_une(b), "paiement_en_ligne": paiements.payable(devise(b.pays))}


@router.get("/mon-salon/stats")
def stats_salon(jours: int = Query(30, ge=1, le=90), compte: Compte = Depends(exiger("salon")),
                db: Session = Depends(session)):
    s = db.scalar(select(Salon).where(Salon.compte_id == compte.id))
    if not s:
        raise HTTPException(404, "Publiez d'abord la vitrine de votre salon.")
    debut = _debut(jours)
    demandes = db.scalars(select(Demande).where(Demande.salon_id == s.id, Demande.cree_le >= debut)).all()
    demo = {tx.objet_id for tx in db.scalars(select(paiements.Transaction).where(
        paiements.Transaction.objet == "acompte", paiements.Transaction.fournisseur == "demo"))}
    acomptes = [d for d in demandes if d.acompte_paye and d.id not in demo]
    return {"jours": jours, "devise": devise(s.pays), **stats.resume(db, "salon", s.id, jours),
            "demandes": len(demandes), "acceptees": sum(d.statut == "acceptee" for d in demandes),
            "acomptes": len(acomptes), "acomptes_montant": _arrondi(sum(d.acompte or 0 for d in acomptes)),
            "acomptes_net": _arrondi(sum((d.acompte or 0) - (d.acompte_commission or 0) for d in acomptes)),
            "une": bool(s.une_fin and s.une_fin >= date.today())}
