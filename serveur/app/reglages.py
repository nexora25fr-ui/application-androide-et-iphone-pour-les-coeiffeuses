"""Réglages commerciaux du réseau (commissions, acomptes, prix des options), modifiables par l'administration."""
import json

from sqlalchemy import select
from sqlalchemy.orm import Session

OFFRE_DEFAUT = {
    "commission_pct": 8,          # sur chaque vente et chaque acompte payés dans l'application
    "commission_pro_pct": 5,      # sur les acomptes des Salons Pro
    "acompte_pct": 30,            # acompte proposé par défaut aux salons
    "acompte_seuil_xof": 5000,    # pas d'acompte en dessous de ce prix
    "une": {"code": "une1", "nom": "À la une, 1 mois", "mois": 1, "prix_xof": 10000},
    "une_salon": {"code": "unes1", "nom": "À la une, 1 mois", "mois": 1, "prix_xof": 5000},
    "pro": [{"code": "p1", "nom": "1 mois", "mois": 1, "prix_xof": 3000},
            {"code": "p3", "nom": "3 mois", "mois": 3, "prix_xof": 8000},
            {"code": "p12", "nom": "1 an", "mois": 12, "prix_xof": 30000}],
    "whatsapp": "",
}


def offre(db: Session) -> dict:
    from app.admin import Parametre  # import tardif (admin importe les modules métier)
    p = db.scalar(select(Parametre).where(Parametre.cle == "offre"))
    stocke = json.loads(p.valeur) if p else {}
    return {**OFFRE_DEFAUT, **{k: v for k, v in stocke.items() if k in OFFRE_DEFAUT}}
