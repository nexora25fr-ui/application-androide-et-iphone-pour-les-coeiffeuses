from datetime import date

import pytest
from sqlalchemy import text

from app import db, devises
from app.commerce import ajouter_mois
from conftest import ADMIN, inscrire
from test_boutiques import FICHE, creer_boutique


@pytest.fixture(autouse=True)
def sans_internet(monkeypatch):
    """Pas de téléchargement réel des taux pendant les tests."""
    def refus():
        raise OSError("pas de réseau")
    monkeypatch.setattr(devises, "_telecharger", refus)
    devises._DERNIER_ESSAI["t"] = 0


def test_parite_fixe_du_franc_cfa(client):
    t = client.get("/api/devises").json()
    assert t["taux"]["XOF"] == t["taux"]["XAF"] == 655.957
    assert devises.convertir(655.957, "XOF", "EUR", t["taux"]) == pytest.approx(1.0)
    assert devises.convertir(5000, "XOF", "XAF", t["taux"]) == pytest.approx(5000)
    assert "référence" in t["source"]


def test_taux_telecharges_puis_corrige_par_l_admin(client, monkeypatch):
    monkeypatch.setattr(devises, "_telecharger", lambda: {"USD": 1.2, "NGN": 1800.0, "XOF": 600.0})
    t = client.get("/api/devises").json()
    assert t["source"] == "open.er-api.com" and t["taux"]["NGN"] == 1800.0
    assert t["taux"]["XOF"] == 655.957, "la parité fixe l'emporte sur la source"
    r = client.put("/api/admin/taux", headers=ADMIN, json={"devise": "NGN", "pour_un_euro": 1750})
    assert r.status_code == 200 and client.get("/api/devises").json()["taux"]["NGN"] == 1750
    assert client.put("/api/admin/taux", headers=ADMIN, json={"devise": "XOF", "pour_un_euro": 700}).status_code == 422
    client.put("/api/admin/taux", headers=ADMIN, json={"devise": "NGN"})
    assert client.get("/api/devises").json()["taux"]["NGN"] == 1800.0


def test_arrondi_commercial():
    assert devises.arrondi_commercial(7.622, "EUR") == 7.7
    assert devises.arrondi_commercial(12958.7, "NGN") == 13000
    assert devises.arrondi_commercial(13500, "XAF") == 13500
    assert devises.arrondi_commercial(0, "EUR") == 0


def test_offres_converties_par_pays(client):
    ci = client.get("/api/abonnements?pays=CI").json()
    assert ci["devise"] == "XOF" and [p["prix"] for p in ci["plans"]] == [5000, 13500, 48000]
    cm = client.get("/api/abonnements?pays=CM").json()
    assert cm["devise"] == "XAF" and cm["plans"][0]["prix"] == 5000
    fr = client.get("/api/abonnements?pays=FR").json()
    assert fr["devise"] == "EUR" and fr["plans"][0]["prix"] == 7.7 and fr["une"]["prix"] == 15.3
    assert client.get("/api/abonnements?pays=ZZ").status_code == 422


def test_offre_modifiable(client):
    o = client.get("/api/admin/offre", headers=ADMIN).json()
    o["plans"][0]["prix_xof"] = 3000
    o["whatsapp"] = "+225 07 00 00 00 00"
    r = client.put("/api/admin/offre", headers=ADMIN, json=o)
    assert r.status_code == 200 and r.json()["whatsapp"] == "+2250700000000"
    assert client.get("/api/abonnements?pays=SN").json()["plans"][0]["prix"] == 3000
    assert client.put("/api/admin/offre", headers=ADMIN, json={**o, "whatsapp": "0700000000"}).status_code == 422
    assert client.put("/api/admin/offre", json=o).status_code == 401


def test_paiement_active_et_prolonge_l_abonnement(client):
    h, b, _ = creer_boutique(client)
    r = client.post(f"/api/admin/boutiques/{b['id']}/paiements", headers=ADMIN,
                    json={"objet": "abonnement", "mois": 3, "montant": 13500, "moyen": "wave", "reference": "TX123"})
    assert r.status_code == 201, r.text
    fin = ajouter_mois(date.today(), 3)
    assert r.json()["boutique"]["abonnement_fin"] == fin.isoformat() and r.json()["boutique"]["visible"] is True
    r2 = client.post(f"/api/admin/boutiques/{b['id']}/paiements", headers=ADMIN,
                     json={"objet": "abonnement", "mois": 1, "montant": 5000, "moyen": "orange"})
    assert r2.json()["boutique"]["abonnement_fin"] == ajouter_mois(fin, 1).isoformat(), "prolongé à partir de la fin en cours"
    rev = client.get("/api/admin/paiements", headers=ADMIN).json()
    assert rev["nb"] == 2 and rev["total_xof"] == 18500 and rev["par_devise"] == {"XOF": 18500}


def test_paiement_en_euros_compte_en_francs_cfa(client):
    h = inscrire(client, "vendeur", "0612345678", pays="FR", ville="Paris")
    b = client.put("/api/ma-boutique", headers=h, json={**FICHE, "pays": "FR", "ville": "Paris", "international": True}).json()
    p = client.post(f"/api/admin/boutiques/{b['id']}/paiements", headers=ADMIN,
                    json={"objet": "abonnement", "mois": 1, "montant": 10, "moyen": "carte"}).json()["paiement"]
    assert p["devise"] == "EUR" and p["montant_xof"] == pytest.approx(6559.57)
    assert client.get("/api/boutiques").json()[0]["international"] is True


def test_a_la_une_passe_devant(client):
    _, b1, _ = creer_boutique(client)
    h2 = inscrire(client, "vendeur", "0506070809")
    b2 = client.put("/api/ma-boutique", headers=h2, json={**FICHE, "nom": "Zénith Mèches"}).json()
    for b in (b1, b2):
        client.post(f"/api/admin/boutiques/{b['id']}/paiements", headers=ADMIN, json={"objet": "abonnement", "mois": 1, "montant": 0})
    assert [x["nom"] for x in client.get("/api/boutiques").json()] == ["Mèches de Treichville", "Zénith Mèches"]
    client.post(f"/api/admin/boutiques/{b2['id']}/paiements", headers=ADMIN, json={"objet": "une", "mois": 1, "montant": 10000})
    liste = client.get("/api/boutiques").json()
    assert [x["nom"] for x in liste] == ["Zénith Mèches", "Mèches de Treichville"] and liste[0]["une"] is True
    rev = client.get("/api/admin/paiements", headers=ADMIN).json()
    assert rev["une_xof"] == 10000 and rev["abonnements_xof"] == 0


def test_annuaire_de_tous_les_pays(client):
    _, b, _ = creer_boutique(client)
    client.post(f"/api/admin/boutiques/{b['id']}/paiements", headers=ADMIN, json={"objet": "abonnement", "mois": 1, "montant": 0})
    assert len(client.get("/api/boutiques?pays=FR").json()) == 0
    assert len(client.get("/api/boutiques").json()) == 1
    assert client.get("/api/articles").json()[0]["boutique"]["pays"] == "CI"


def test_ajouter_mois_fin_de_mois():
    assert ajouter_mois(date(2027, 1, 31), 1) == date(2027, 2, 28)
    assert ajouter_mois(date(2026, 12, 15), 12) == date(2027, 12, 15)


def test_migration_ajoute_les_colonnes_manquantes(client):
    with db.engine.begin() as cx:
        cx.exec_driver_sql("ALTER TABLE carnet_boutiques RENAME TO ancienne")
        cx.exec_driver_sql("CREATE TABLE carnet_boutiques (id INTEGER PRIMARY KEY, compte_id INTEGER, nom VARCHAR(100), types VARCHAR(30), "
                           "description TEXT, whatsapp VARCHAR(20), adresse VARCHAR(200), livraison BOOLEAN, pays VARCHAR(2), ville VARCHAR(80), "
                           "quartier VARCHAR(80), statut VARCHAR(12), abonnement_fin DATE, cree_le DATETIME)")
        cx.exec_driver_sql("INSERT INTO carnet_boutiques (id, compte_id, nom, types, pays, ville, statut) VALUES (1, 1, 'Ancienne', 'meches', 'CI', 'Abidjan', 'en_attente')")
    assert sorted(db.migrer()) == ["carnet_boutiques.international", "carnet_boutiques.une_fin"]
    with db.engine.connect() as cx:
        assert cx.execute(text("SELECT international FROM carnet_boutiques WHERE id = 1")).scalar() in (0, False)
    assert db.migrer() == []
