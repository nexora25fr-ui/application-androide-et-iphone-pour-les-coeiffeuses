from datetime import date

import pytest
from sqlalchemy import text

from app import db, devises
from app.commerce import ajouter_mois
from conftest import ADMIN, inscrire
from paiement_simule import CinetPaySimule
from test_boutiques import FICHE, creer_boutique


@pytest.fixture(autouse=True)
def sans_internet(monkeypatch):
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
    assert t["source"] == "open.er-api.com" and t["taux"]["NGN"] == 1800.0 and t["taux"]["XOF"] == 655.957
    assert client.put("/api/admin/taux", headers=ADMIN, json={"devise": "NGN", "pour_un_euro": 1750}).status_code == 200
    assert client.get("/api/devises").json()["taux"]["NGN"] == 1750
    assert client.put("/api/admin/taux", headers=ADMIN, json={"devise": "XOF", "pour_un_euro": 700}).status_code == 422
    client.put("/api/admin/taux", headers=ADMIN, json={"devise": "NGN"})
    assert client.get("/api/devises").json()["taux"]["NGN"] == 1800.0


def test_arrondi_commercial():
    assert devises.arrondi_commercial(7.622, "EUR") == 7.7
    assert devises.arrondi_commercial(12958.7, "NGN") == 13000
    assert devises.arrondi_commercial(13500, "XAF") == 13500


def test_offres_converties_par_pays(client):
    ci = client.get("/api/offres?pays=CI").json()
    assert ci["devise"] == "XOF" and ci["commission_pct"] == 8 and ci["une"]["prix"] == 10000
    assert [p["prix"] for p in ci["pro"]] == [3000, 8000, 30000] and ci["acompte_pct"] == 30
    assert ci["paiement_en_ligne"] is False
    fr = client.get("/api/offres?pays=FR").json()
    assert fr["devise"] == "EUR" and fr["pro"][0]["prix"] == 4.6 and fr["une"]["prix"] == 15.3
    assert client.get("/api/offres?pays=ZZ").status_code == 422


def test_offre_modifiable(client):
    o = client.get("/api/admin/offre", headers=ADMIN).json()
    o.update(commission_pct=10, whatsapp="+225 07 00 00 00 00")
    o["pro"][0]["prix_xof"] = 2500
    r = client.put("/api/admin/offre", headers=ADMIN, json=o)
    assert r.status_code == 200 and r.json()["whatsapp"] == "+2250700000000"
    sn = client.get("/api/offres?pays=SN").json()
    assert sn["commission_pct"] == 10 and sn["pro"][0]["prix"] == 2500
    assert client.put("/api/admin/offre", headers=ADMIN, json={**o, "whatsapp": "0700000000"}).status_code == 422
    assert client.put("/api/admin/offre", json=o).status_code == 401


def test_a_la_une_payee_dans_l_appli(client, monkeypatch):
    cp = CinetPaySimule(monkeypatch)
    h, b, _ = creer_boutique(client)
    client.post(f"/api/admin/boutiques/{b['id']}", headers=ADMIN, json={"statut": "active"})
    h2 = inscrire(client, "vendeur", "0506070809")
    b2 = client.put("/api/ma-boutique", headers=h2, json={**FICHE, "nom": "Zénith Mèches"}).json()
    client.post(f"/api/admin/boutiques/{b2['id']}", headers=ADMIN, json={"statut": "active"})
    assert [x["nom"] for x in client.get("/api/boutiques").json()] == ["Mèches de Treichville", "Zénith Mèches"]
    p = client.post("/api/options", headers=h2, json={"objet": "une"})
    assert p.status_code == 201 and p.json()["montant"] == 10000 and p.json()["url"].startswith("https://checkout.cinetpay.com/")
    assert client.get(f"/api/paiements/{p.json()['reference']}").json()["statut"] == "payee"
    liste = client.get("/api/boutiques").json()
    assert [x["nom"] for x in liste] == ["Zénith Mèches", "Mèches de Treichville"] and liste[0]["une"] is True
    rev = client.get("/api/admin/revenus", headers=ADMIN).json()
    assert rev["une_xof"] == 10000 and rev["total_xof"] == 10000 and rev["options"][0]["nom"] == "Zénith Mèches"
    assert client.post("/api/options", headers=h2, json={"objet": "pro", "code": "p1"}).status_code == 403


def test_paiement_manuel_en_euros(client):
    h = inscrire(client, "vendeur", "0612345678", pays="FR", ville="Paris")
    b = client.put("/api/ma-boutique", headers=h, json={**FICHE, "pays": "FR", "ville": "Paris", "international": True}).json()
    r = client.post("/api/admin/paiements-manuels", headers=ADMIN, json={"cible": "boutique", "id": b["id"], "objet": "une",
                    "mois": 1, "montant": 10, "moyen": "carte"})
    assert r.status_code == 201 and r.json()["devise"] == "EUR" and r.json()["montant_xof"] == pytest.approx(6559.57)
    assert client.get("/api/ma-boutique", headers=h).json()["une_fin"] == ajouter_mois(date.today(), 1).isoformat()


def test_annuaire_de_tous_les_pays(client):
    _, b, _ = creer_boutique(client)
    client.post(f"/api/admin/boutiques/{b['id']}", headers=ADMIN, json={"statut": "active"})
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
    assert sorted(db.migrer()) == ["carnet_boutiques.international", "carnet_boutiques.paiement_moyen",
                                   "carnet_boutiques.paiement_numero", "carnet_boutiques.une_fin"]
    with db.engine.connect() as cx:
        assert cx.execute(text("SELECT international FROM carnet_boutiques WHERE id = 1")).scalar() in (0, False)
    assert db.migrer() == []


def test_demande_d_option_sans_paiement_en_ligne_puis_activee_par_l_admin(client, monkeypatch):
    for v in ("CINETPAY_APIKEY", "CINETPAY_SITE_ID", "PAIEMENT_DEMO"):
        monkeypatch.delenv(v, raising=False)
    h, b, _ = creer_boutique(client)
    client.put("/api/admin/offre", headers=ADMIN, json={**client.get("/api/admin/offre", headers=ADMIN).json(), "whatsapp": "+22990000000"})
    r = client.post("/api/options/demande", headers=h, json={"objet": "une"})
    assert r.status_code == 201, r.text
    d = r.json()
    assert d["prix"] == 10000 and d["devise"] == "XOF" and d["whatsapp"] == "+22990000000"
    again = client.post("/api/options/demande", headers=h, json={"objet": "une"}).json()
    assert again["demande"]["id"] == d["demande"]["id"], "une seule demande en attente"
    liste = client.get("/api/admin/demandes-options", headers=ADMIN).json()
    assert [(x["nom"], x["objet"], x["montant"]) for x in liste] == [("Mèches de Treichville", "une", 10000)]
    assert liste[0]["telephone"] == "+2250102030405"
    assert client.get("/api/admin/demandes-options").status_code == 401
    assert client.get("/api/admin/revenus", headers=ADMIN).json()["une_xof"] == 0, "pas de revenu avant paiement"
    act = client.post(f"/api/admin/demandes-options/{d['demande']['id']}", headers=ADMIN,
                      json={"action": "activer", "moyen": "mtn", "reference": "MP-1"})
    assert act.status_code == 200 and act.json()["fin"]
    assert client.get("/api/ma-boutique", headers=h).json()["une_fin"] == act.json()["fin"]
    assert client.get("/api/admin/revenus", headers=ADMIN).json()["une_xof"] == 10000
    assert client.get("/api/admin/demandes-options", headers=ADMIN).json() == []
    assert client.post(f"/api/admin/demandes-options/{d['demande']['id']}", headers=ADMIN, json={"action": "activer"}).status_code == 404


def test_demande_salon_pro_refusee(client):
    salon = inscrire(client, "salon", "0707123456", nom="Nexora Haïr")
    plans = client.get("/api/offres?pays=CI").json()["pro"]
    d = client.post("/api/options/demande", headers=salon, json={"objet": "pro", "code": plans[1]["code"]}).json()
    assert d["nom"] == "Salon Pro " + plans[1]["nom"] and d["prix"] == plans[1]["prix"]
    assert client.get("/api/admin/demandes-options", headers=ADMIN).json()[0]["nom"] == "Nexora Haïr"
    fin_avant = client.get("/api/comptes/moi", headers=salon).json()["pro_fin"]
    assert client.post(f"/api/admin/demandes-options/{d['demande']['id']}", headers=ADMIN, json={"action": "refuser"}).json()["fin"] is None
    assert client.get("/api/comptes/moi", headers=salon).json()["pro_fin"] == fin_avant
    assert client.get("/api/admin/demandes-options", headers=ADMIN).json() == []
    cliente = inscrire(client, "cliente", "0505050505")
    assert client.post("/api/options/demande", headers=cliente, json={"objet": "pro", "code": plans[0]["code"]}).status_code == 403
