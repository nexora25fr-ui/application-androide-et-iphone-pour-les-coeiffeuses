from conftest import ADMIN, inscrire
from paiement_simule import CinetPaySimule
from test_boutiques import creer_boutique


def test_vendeur_supprime_son_compte(client):
    h, b, a = creer_boutique(client)
    client.post(f"/api/admin/boutiques/{b['id']}", headers=ADMIN, json={"statut": "active"})
    assert len(client.get("/api/boutiques").json()) == 1
    assert client.post("/api/comptes/moi/suppression", headers=h, json={"mot_de_passe": "faux"}).status_code == 403
    assert client.post("/api/comptes/moi/suppression", headers=h, json={"mot_de_passe": "secret123"}).json() == {"supprime": True}
    assert client.get("/api/boutiques").json() == [] and client.get("/api/articles").json() == []
    assert client.get("/api/comptes/moi", headers=h).status_code == 401
    assert client.post("/api/comptes/connexion", json={"telephone": "0102030405", "pays": "CI", "mot_de_passe": "secret123"}).status_code == 401
    inscrire(client, "vendeur", "0102030405")  # le numéro est libéré


def test_suppression_refusee_tant_que_de_l_argent_est_en_jeu(client, monkeypatch):
    CinetPaySimule(monkeypatch)
    hv, b, a = creer_boutique(client)
    client.post(f"/api/admin/boutiques/{b['id']}", headers=ADMIN, json={"statut": "active"})
    cliente = inscrire(client, "cliente", "0505050505")
    pay = client.post("/api/commandes", headers=cliente, json={"boutique_id": b["id"], "lignes": [{"article_id": a["id"], "qte": 1}]}).json()["paiement"]
    client.get(f"/api/paiements/{pay['reference']}")
    for h in (hv, cliente):
        r = client.post("/api/comptes/moi/suppression", headers=h, json={"mot_de_passe": "secret123"})
        assert r.status_code == 409
    cid = client.get("/api/mes-commandes", headers=cliente).json()[0]["id"]
    client.post(f"/api/mes-commandes/{cid}/recue", headers=cliente)
    assert client.post("/api/comptes/moi/suppression", headers=cliente, json={"mot_de_passe": "secret123"}).status_code == 200
    assert client.post("/api/comptes/moi/suppression", headers=hv, json={"mot_de_passe": "secret123"}).status_code == 409, "argent à verser au vendeur"
    client.post("/api/admin/versements", headers=ADMIN, json={"beneficiaire": "boutique", "id": b["id"], "moyen": "wave"})
    assert client.post("/api/comptes/moi/suppression", headers=hv, json={"mot_de_passe": "secret123"}).status_code == 200


def test_salon_supprime_retire_sa_vitrine_et_sa_sauvegarde(client):
    h = inscrire(client, "salon", "0707123456")
    client.put("/api/mon-salon", headers=h, json={"nom": "Salon Test", "pays": "CI", "ville": "Abidjan"})
    client.put("/api/mon-carnet", headers=h, json={"app": "carnet-salon", "clients": {}})
    assert len(client.get("/api/salons").json()) == 1
    assert client.post("/api/comptes/moi/suppression", headers=h, json={"mot_de_passe": "secret123"}).status_code == 200
    assert client.get("/api/salons").json() == []
    h2 = inscrire(client, "salon", "0707123456")
    assert client.get("/api/mon-carnet", headers=h2).json() is None
