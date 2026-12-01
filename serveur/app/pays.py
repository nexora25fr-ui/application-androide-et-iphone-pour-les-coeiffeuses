"""Pays, devises, indicatifs et moyens de paiement (source unique : donnees/pays.json)."""
import json
import re
from pathlib import Path

_FICHIER = Path(__file__).resolve().parents[2] / "donnees" / "pays.json"
DONNEES = json.loads(_FICHIER.read_text(encoding="utf-8"))
PAYS = {p["code"]: p for p in DONNEES["pays"]}
CODES = set(PAYS)


def devise(code_pays: str) -> str:
    return PAYS.get(code_pays, PAYS["XX"])["devise"]


def normaliser_telephone(saisie: str, code_pays: str) -> str:
    """Numéro au format international (+225…), à partir de ce que la personne tape.

    « 07 07 12 34 56 » en Côte d'Ivoire -> « +2250707123456 » ; « 06 12 34 56 78 » en France
    -> « +33612345678 » (le 0 initial disparaît) ; « +33… » ou « 0033… » restent tels quels.
    """
    brut = saisie.strip()
    chiffres = re.sub(r"\D", "", brut)
    if brut.startswith("+"):
        numero = chiffres
    elif chiffres.startswith("00"):
        numero = chiffres[2:]
    else:
        p = PAYS.get(code_pays, PAYS["XX"])
        if not p["indicatif"]:
            raise ValueError("Indiquez le numéro avec l'indicatif du pays (par exemple +225…).")
        local = chiffres[1:] if p["zero"] and chiffres.startswith("0") else chiffres
        numero = p["indicatif"] + local
    if not 8 <= len(numero) <= 15:
        raise ValueError("Numéro de téléphone invalide.")
    return "+" + numero
