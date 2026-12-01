import os
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ["NEXORA_ADMIN_TOKEN"] = "jeton-admin-de-test"

from app import db  # noqa: E402
from app.main import app  # noqa: E402
from app import comptes  # noqa: E402

ADMIN = {"Authorization": "Bearer jeton-admin-de-test"}


@pytest.fixture
def client():
    db.configurer("sqlite://")
    db.creer_tables()
    comptes._ECHECS.clear()
    with TestClient(app) as c:
        yield c


def inscrire(client, role, telephone, pays="CI", nom="Test", ville="Abidjan", quartier="Cocody"):
    r = client.post("/api/comptes/inscription", json={"role": role, "nom": nom, "telephone": telephone,
                    "mot_de_passe": "secret123", "pays": pays, "ville": ville, "quartier": quartier})
    assert r.status_code == 201, r.text
    return {"Authorization": "Bearer " + r.json()["jeton"]}
