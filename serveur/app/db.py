"""Connexion à la base de données.

- Sur Render : PostgreSQL, adresse donnée par la variable d'environnement DATABASE_URL
  (la même base que nexora-store peut servir : toutes les tables commencent par « carnet_ »).
- En local et pour les tests : SQLite.
- Sur Render sans DATABASE_URL : aucune écriture n'est acceptée (réponse 503 explicite),
  plutôt que d'enregistrer dans un fichier temporaire qui disparaîtrait au redémarrage.
"""
import os

from fastapi import HTTPException
from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker
from sqlalchemy.pool import StaticPool


class Base(DeclarativeBase):
    pass


engine = None
SessionLocal = None


def adresse_base() -> str | None:
    url = os.getenv("DATABASE_URL")
    if url:
        if url.startswith("postgres://"):
            url = url.replace("postgres://", "postgresql+psycopg://", 1)
        elif url.startswith("postgresql://"):
            url = url.replace("postgresql://", "postgresql+psycopg://", 1)
        return url
    if os.getenv("RENDER"):
        return None
    return "sqlite:///" + os.getenv("CARNET_SQLITE", "carnet-local.db")


def configurer(url: str | None) -> None:
    """Crée le moteur ; `url=None` laisse le service sans base (réponses 503)."""
    global engine, SessionLocal
    if url is None:
        engine, SessionLocal = None, None
        return
    options = {"pool_pre_ping": True}
    if url.startswith("sqlite"):
        options = {"connect_args": {"check_same_thread": False}}
        if url in ("sqlite://", "sqlite:///:memory:"):
            options["poolclass"] = StaticPool
    engine = create_engine(url, **options)
    SessionLocal = sessionmaker(bind=engine, expire_on_commit=False)


def creer_tables() -> None:
    if engine is not None:
        Base.metadata.create_all(bind=engine)


def session():
    """Dépendance FastAPI : une session par requête."""
    if SessionLocal is None:
        raise HTTPException(503, "Base de données non configurée sur le serveur (DATABASE_URL).")
    s: Session = SessionLocal()
    try:
        yield s
    finally:
        s.close()
