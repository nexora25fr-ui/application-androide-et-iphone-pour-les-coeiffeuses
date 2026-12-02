"""Galerie photos des salons et tableaux de bord (visites, ventes, acomptes)."""
from datetime import date, timedelta

import pytest

from app import db, devises
from app.comptes import Compte
from app.salons import PhotoSalon
from conftest import inscrire
from paiement_simule import CinetPaySimule
from test_boutiques import FICHE, PHOTO
from test_commandes import boutique_active
from test_salons import DEMAIN, VITRINE


@pytest.fixture(autouse=True)
def sans_internet(monkeypatch):
    monkeypatch.setattr(devises, "_telecharger", lambda: (_ for _ in ()).throw(OSError("pas de réseau")))
    devises._DERNIER_ESSAI["t"] = 0


def fin_du_pro(telephone):
    with db.SessionLocal() as s:
        s.query(Compte).filter(Compte.telephone == telephone).one().pro_fin = date.today() - timedelta(days=1)
        s.commit()


def test_galerie_du_salon(client):
    salon = inscrire(client, "salon", "0707123456")
    assert client.post("/api/mon-salon/photos", headers=salon, json={"image": PHOTO}).status_code == 404, "vitrine d'abord"
    s = client.put("/api/mon-salon", headers=salon, json=VITRINE).json()
    assert s["photos"] == [] and s["photos_max"] == 12, "essai Salon Pro : 12 photos"
    assert client.post("/api/mon-salon/photos", headers=salon, json={"image": "data:text/html;base64,PHA+"}).status_code == 422
    ids = []
    for k in range(4):
        r = client.post("/api/mon-salon/photos", headers=salon, json={"image": PHOTO, "legende": f"Knotless {k}"})
        assert r.status_code == 201, r.text
        ids.append(r.json()["id"])
    public = client.get(f"/api/salons/{s['id']}").json()
    assert [p["id"] for p in public["photos"]] == ids and public["photos"][0]["legende"] == "Knotless 0"
    assert client.get("/api/salons").json()[0]["photos"] == [{"id": ids[0], "legende": "Knotless 0"}], "couverture seulement"
    img = client.get(f"/api/salons/{s['id']}/photos/{ids[0]}")
    assert img.status_code == 200 and img.headers["content-type"] == "image/png" and "immutable" in img.headers["cache-control"]
    assert client.get(f"/api/salons/{s['id'] + 1}/photos/{ids[0]}").status_code == 404

    # fin de Salon Pro : les photos restent, seules 3 sont montrées et on ne peut plus en ajouter
    fin_du_pro("+2250707123456")
    assert len(client.get(f"/api/salons/{s['id']}").json()["photos"]) == 3
    moi = client.get("/api/mon-salon", headers=salon).json()
    assert len(moi["photos"]) == 4 and moi["photos_max"] == 3
    refus = client.post("/api/mon-salon/photos", headers=salon, json={"image": PHOTO})
    assert refus.status_code == 409 and "Salon Pro" in refus.json()["detail"]

    autre = inscrire(client, "salon", "0606060606")
    client.put("/api/mon-salon", headers=autre, json={**VITRINE, "nom": "Autre"})
    assert client.delete(f"/api/mon-salon/photos/{ids[0]}", headers=autre).status_code == 404
    assert client.delete(f"/api/mon-salon/photos/{ids[0]}", headers=salon).status_code == 204
    assert [p["id"] for p in client.get(f"/api/salons/{s['id']}").json()["photos"]] == ids[1:]


def test_photos_effacees_avec_le_compte(client):
    salon = inscrire(client, "salon", "0707123456")
    client.put("/api/mon-salon", headers=salon, json=VITRINE)
    client.post("/api/mon-salon/photos", headers=salon, json={"image": PHOTO})
    assert client.post("/api/comptes/moi/suppression", headers=salon, json={"mot_de_passe": "secret123"}).status_code == 200
    with db.SessionLocal() as s:
        assert s.query(PhotoSalon).count() == 0


def test_tableau_de_bord_du_vendeur(client, monkeypatch):
    cp = CinetPaySimule(monkeypatch, statut="ACCEPTED")
    hv, b, a = boutique_active(client)
    client.put("/api/ma-boutique", headers=hv, json={**FICHE, "paiement_numero": "+2250102030405", "paiement_moyen": "wave"})
    vide = client.get("/api/ma-boutique/stats", headers=hv).json()
    assert vide["visites"] == 0 and vide["commandes"] == 0 and len(vide["serie"]) == 30 and vide["une"] is False

    client.get("/api/boutiques")                        # apparition dans la liste
    client.get("/api/articles?q=pression")              # apparition dans une recherche
    client.get(f"/api/boutiques/{b['id']}")             # visite de la boutique
    client.get(f"/api/boutiques/{b['id']}")
    salon = inscrire(client, "salon", "0707123456")
    r = client.post("/api/commandes", headers=salon, json={"boutique_id": b["id"], "lignes": [{"article_id": a["id"], "qte": 3}]})
    client.get(f"/api/paiements/{r.json()['paiement']['reference']}")
    assert cp.creations

    t = client.get("/api/ma-boutique/stats?jours=7", headers=hv).json()
    assert t["visites"] == 2 and t["apparitions"] == 2 and t["serie"][-1] == {"jour": date.today().isoformat(), "visites": 2, "apparitions": 2}
    assert len(t["serie"]) == 7 and t["devise"] == "XOF"
    assert t["commandes"] == 1 and t["chiffre"] == 4500 and t["commission"] == 360 and t["net"] == 4140
    assert t["en_cours"] == 4140 and t["a_recevoir"] == 0
    assert t["meilleurs"] == [{"nom": "X-pression 3X", "qte": 3, "montant": 4500}]
    assert client.get("/api/ma-boutique/stats", headers=salon).status_code == 403
    assert client.get("/api/ma-boutique/stats?jours=400", headers=hv).status_code == 422


def test_tableau_de_bord_du_salon(client, monkeypatch):
    CinetPaySimule(monkeypatch, statut="ACCEPTED")
    salon = inscrire(client, "salon", "0707123456")
    assert client.get("/api/mon-salon/stats", headers=salon).status_code == 404
    s = client.put("/api/mon-salon", headers=salon, json={**VITRINE, "acompte_pct": 30}).json()
    client.get("/api/salons?ville=Abidjan")
    client.get(f"/api/salons/{s['id']}")
    cliente = inscrire(client, "cliente", "0505050505")
    d = client.post(f"/api/salons/{s['id']}/demandes", headers=cliente,
                    json={"date": DEMAIN, "heure": "10:00", "prestation": "Knotless braids"}).json()
    client.post(f"/api/mon-salon/demandes/{d['id']}", headers=salon, json={"statut": "acceptee"})
    pay = client.post(f"/api/mes-demandes/{d['id']}/acompte", headers=cliente).json()
    client.get(f"/api/paiements/{pay['reference']}")
    t = client.get("/api/mon-salon/stats", headers=salon).json()
    assert t["visites"] == 1 and t["apparitions"] == 1 and t["demandes"] == 1 and t["acceptees"] == 1
    assert t["acomptes"] == 1 and t["acomptes_montant"] == 4500 and t["acomptes_net"] == 4275, "5 % en Salon Pro (essai)"


def test_un_compteur_en_panne_ne_casse_pas_la_page(client, monkeypatch):
    from app import stats
    _, b, _ = boutique_active(client)
    monkeypatch.setattr(stats, "Vue", None)  # provoque une erreur dans le compteur
    assert client.get(f"/api/boutiques/{b['id']}").status_code == 200
    assert client.get("/api/articles").status_code == 200
