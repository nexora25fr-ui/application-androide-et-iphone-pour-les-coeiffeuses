"""Serveur « Réseau » de NEXORA Coiffure (FastAPI).

Démarrage local :  cd serveur && uvicorn app.main:app --reload
Sur Render :       voir render.yaml à la racine du dépôt.

Sert aussi l'application web (dossier www/ du dépôt) à la racine « / ».
"""
import json
import re
import logging
import time
import urllib.request
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import Depends, FastAPI, HTTPException
from fastapi.responses import RedirectResponse
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from sqlalchemy import text
from sqlalchemy.orm import Session

from app import admin, boutiques, commandes, commerce, comptes, paiements, salons, stats, tableau  # noqa: F401 (enregistre les tables)
from app import db
from app.pays import DONNEES

logger = logging.getLogger("carnet.reseau")
WWW = Path(__file__).resolve().parents[2] / "www"


@asynccontextmanager
async def demarrage(application: FastAPI):
    if db.engine is None and db.SessionLocal is None:
        db.configurer(db.adresse_base())
    # Sans base joignable, le site démarre quand même : téléchargement Android, pages légales
    # et carnet hors ligne restent disponibles ; seules les fonctions du réseau répondent en erreur.
    try:
        db.creer_tables()
        logger.info("Base prête : %s", db.engine is not None)
    except Exception:  # noqa: BLE001
        logger.exception("Base de données injoignable : le site démarre sans le réseau")
    yield


app = FastAPI(title="NEXORA Coiffure — Réseau", version="1.0.0", lifespan=demarrage)
# Jetons dans l'en-tête Authorization, jamais dans des cookies : l'ouverture à toutes les
# origines (appli Android/iPhone, site web, fichier ouvert sur le PC) ne donne accès à aucune session.
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])
for module in (comptes, tableau, boutiques, salons, admin, commerce, commandes, paiements):
    app.include_router(module.router)


@app.get("/health")
def sante():
    return {"statut": "ok"}


@app.get("/ready")
def pret(s: Session = Depends(db.session)):
    try:
        s.execute(text("select 1"))
    except Exception:
        raise HTTPException(503, "Base de données injoignable.")
    return {"statut": "ok"}


# Lien court à partager : télécharge toujours la dernière version de l'application Android
# (chaque version publie aussi l'APK sous ce nom fixe, voir .github/workflows/android.yml).
APK_ANDROID = "https://github.com/nexora25fr-ui/application-androide-et-iphone-pour-les-coeiffeuses/releases/latest/download/nexora-coiffure.apk"


@app.get("/android", include_in_schema=False)
def android():
    return RedirectResponse(APK_ANDROID, status_code=302)


# Dernière version publiée de l'application Android (page Releases de GitHub), gardée 15 minutes :
# l'application installée compare avec la sienne et propose « Nouvelle version disponible ».
DEPOT = "nexora25fr-ui/application-androide-et-iphone-pour-les-coeiffeuses"
_VERSION = {"t": 0.0, "v": None}


def _telecharger_version() -> str | None:
    """Last published Android version. The public releases page redirects to
    /releases/tag/vX.Y.Z and has no rate limit (unlike the GitHub API, shared
    by every service on Render); the API is only a fallback."""
    try:
        req = urllib.request.Request(f"https://github.com/{DEPOT}/releases/latest", method="HEAD",
                                     headers={"User-Agent": "nexora-coiffure"})
        with urllib.request.urlopen(req, timeout=5) as r:  # noqa: S310 (adresse fixe)
            m = re.search(r"/releases/tag/v?([0-9][0-9A-Za-z.\-]*)$", r.geturl())
        if m:
            return m.group(1)
    except Exception:  # noqa: BLE001
        pass
    req = urllib.request.Request(f"https://api.github.com/repos/{DEPOT}/releases/latest",
                                 headers={"Accept": "application/vnd.github+json", "User-Agent": "nexora-coiffure"})
    with urllib.request.urlopen(req, timeout=5) as r:  # noqa: S310 (adresse fixe)
        return (json.load(r).get("tag_name") or "").lstrip("v") or None


def derniere_version() -> str | None:
    if time.time() < _VERSION["t"]:
        return _VERSION["v"]
    try:
        v = _telecharger_version()
        if v:
            _VERSION["v"] = v
        _VERSION["t"] = time.time() + (900 if v else 120)
    except Exception:  # noqa: BLE001 — sans réponse de GitHub, on garde la dernière connue et on réessaie bientôt
        logger.warning("Version Android : GitHub injoignable")
        _VERSION["t"] = time.time() + 120
    return _VERSION["v"]


@app.get("/api/version")
def version():
    v = derniere_version()
    return {"android": {"version": v, "lien": "/android"} if v else None}


@app.get("/api/pays")
def pays():
    return DONNEES


if WWW.is_dir():
    app.mount("/", StaticFiles(directory=WWW, html=True), name="appli")
