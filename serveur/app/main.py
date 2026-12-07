"""Serveur « Réseau » de NEXORA Coiffure (FastAPI).

Démarrage local :  cd serveur && uvicorn app.main:app --reload
Sur Render :       voir render.yaml à la racine du dépôt.

Sert aussi l'application web (dossier www/ du dépôt) à la racine « / ».
"""
import logging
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
    db.creer_tables()
    logger.info("Base prête : %s", db.engine is not None)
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


@app.get("/api/pays")
def pays():
    return DONNEES


if WWW.is_dir():
    app.mount("/", StaticFiles(directory=WWW, html=True), name="appli")
