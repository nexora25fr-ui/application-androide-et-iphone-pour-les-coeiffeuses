"""Monnaies et conversions.

Base : l'euro. Le franc CFA est à parité fixe avec l'euro : 1 € = 655,957 F CFA, pour l'Afrique
de l'Ouest (XOF) comme pour l'Afrique centrale (XAF) ; XOF et XAF valent donc la même chose.
Même principe pour le franc comorien et l'escudo cap-verdien. Ces parités sont toujours appliquées.

Les autres taux sont mis à jour une fois par jour depuis open.er-api.com (gratuit, sans clé).
Si cette source ne répond pas : derniers taux enregistrés, sinon taux de référence intégrés
(approximatifs, donnees/taux.json). L'administration peut corriger n'importe quel taux non fixe.
"""
import json
import math
import time
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

_FICHIER = Path(__file__).resolve().parents[2] / "donnees" / "taux.json"
_DONNEES = json.loads(_FICHIER.read_text(encoding="utf-8"))
FIXES: dict[str, float] = _DONNEES["fixes"]
REFERENCE: dict[str, float] = _DONNEES["reference"]
SOURCE = "https://open.er-api.com/v6/latest/EUR"
_DERNIER_ESSAI = {"t": 0.0}


def _telecharger() -> dict[str, float]:
    with urllib.request.urlopen(SOURCE, timeout=6) as r:
        d = json.load(r)
    if d.get("result") != "success":
        raise ValueError("réponse inattendue")
    return {k: float(v) for k, v in d["rates"].items() if isinstance(v, (int, float)) and v > 0}


def _lire(db: Session, cle: str):
    from app.admin import Parametre  # import tardif : admin importe les autres modules
    p = db.scalar(select(Parametre).where(Parametre.cle == cle))
    return json.loads(p.valeur) if p else None


def _ecrire(db: Session, cle: str, valeur) -> None:
    from app.admin import Parametre
    p = db.scalar(select(Parametre).where(Parametre.cle == cle))
    texte = json.dumps(valeur, ensure_ascii=False)
    if p is None:
        db.add(Parametre(cle=cle, valeur=texte))
    else:
        p.valeur = texte
    db.commit()


def taux_actuels(db: Session) -> dict:
    """Taux pour 1 €, avec leur source et leur date."""
    auto = _lire(db, "taux_auto")
    perime = not auto or datetime.fromisoformat(auto["maj_le"]) < datetime.now(timezone.utc) - timedelta(hours=24)
    if perime and time.time() - _DERNIER_ESSAI["t"] > 3600:
        _DERNIER_ESSAI["t"] = time.time()
        try:
            auto = {"taux": _telecharger(), "maj_le": datetime.now(timezone.utc).isoformat(), "source": "open.er-api.com"}
            _ecrire(db, "taux_auto", auto)
        except Exception:
            pass
    manuels = _lire(db, "taux_manuels") or {}
    taux = {**REFERENCE, **(auto["taux"] if auto else {}), **manuels, **FIXES, "EUR": 1.0}
    return {"base": "EUR", "taux": taux, "fixes": sorted(FIXES), "manuels": manuels,
            "source": auto["source"] if auto else "taux de référence intégrés (approximatifs)",
            "maj_le": auto["maj_le"] if auto else None}


def corriger_taux(db: Session, devise: str, valeur: float | None) -> dict:
    """Taux manuel pour 1 € (None : retour au taux automatique). Les parités fixes ne se corrigent pas."""
    if devise in FIXES or devise == "EUR":
        raise ValueError("Taux fixe : il ne se modifie pas.")
    manuels = _lire(db, "taux_manuels") or {}
    if valeur is None:
        manuels.pop(devise, None)
    else:
        manuels[devise] = float(valeur)
    _ecrire(db, "taux_manuels", manuels)
    return manuels


def convertir(montant: float, de: str, vers: str, taux: dict[str, float]) -> float | None:
    if de == vers:
        return float(montant)
    if de not in taux or vers not in taux:
        return None
    return float(montant) / taux[de] * taux[vers]


def arrondi_commercial(v: float, devise: str) -> float:
    """Prix affiché : jamais en dessous de la conversion, arrondi à un montant « propre ».

    5 000 F CFA -> 7,7 € ; -> 13 000 NGN ; XOF <-> XAF reste exact (même valeur).
    """
    if v <= 0:
        return 0.0
    if devise in ("XOF", "XAF"):
        return float(round(v))
    pas = 10 ** (math.floor(math.log10(v)) - 1) if v >= 100 else (0.1 if v >= 1 else 0.01)
    return round(math.ceil(v / pas - 1e-9) * pas, 2)
