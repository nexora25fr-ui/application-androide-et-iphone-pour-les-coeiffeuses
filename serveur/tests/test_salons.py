from datetime import date, timedelta

from conftest import inscrire

VITRINE = {"nom": "Salon Belle Tresse", "description": "Tresses, tissages, perruques", "whatsapp": "+2250707123456",
           "adresse": "Rue des Jardins", "pays": "CI", "ville": "Abidjan", "quartier": "Cocody", "horaires": "08:00-19:00",
           "prestations": [{"n": "Knotless braids", "p": 15000, "d": 360, "c": "tresses"}, {"n": "Pose perruque", "p": 5000, "d": 60}]}
DEMAIN = (date.today() + timedelta(days=1)).isoformat()


def test_vitrine_et_demande_de_rendez_vous(client):
    salon = inscrire(client, "salon", "0707123456")
    s = client.put("/api/mon-salon", headers=salon, json=VITRINE).json()
    assert client.get("/api/salons?q=knotless").json()[0]["nom"] == "Salon Belle Tresse"
    cliente = inscrire(client, "cliente", "0505050505", nom="Awa Koné")
    d = client.post(f"/api/salons/{s['id']}/demandes", headers=cliente,
                    json={"date": DEMAIN, "heure": "10:00", "prestation": "Knotless braids", "note": "Couleur 1B"})
    assert d.status_code == 201, d.text
    recues = client.get("/api/mon-salon/demandes", headers=salon).json()
    assert recues[0]["cliente"] == {"nom": "Awa Koné", "telephone": "+2250505050505"}
    r = client.post(f"/api/mon-salon/demandes/{recues[0]['id']}", headers=salon, json={"statut": "acceptee", "reponse": "À demain !"})
    assert r.json()["statut"] == "acceptee"
    mes = client.get("/api/mes-demandes", headers=cliente).json()
    assert mes[0]["statut"] == "acceptee" and mes[0]["salon"]["nom"] == "Salon Belle Tresse"


def test_regles_des_demandes(client):
    salon = inscrire(client, "salon", "0707123456")
    s = client.put("/api/mon-salon", headers=salon, json=VITRINE).json()
    cliente = inscrire(client, "cliente", "0505050505")
    hier = (date.today() - timedelta(days=1)).isoformat()
    assert client.post(f"/api/salons/{s['id']}/demandes", headers=cliente,
                       json={"date": hier, "heure": "10:00", "prestation": "Knotless braids"}).status_code == 422
    assert client.post(f"/api/salons/{s['id']}/demandes", headers=salon,
                       json={"date": DEMAIN, "heure": "10:00", "prestation": "Knotless braids"}).status_code == 403
    for _ in range(5):
        client.post(f"/api/salons/{s['id']}/demandes", headers=cliente, json={"date": DEMAIN, "heure": "11:00", "prestation": "Pose perruque"})
    assert client.post(f"/api/salons/{s['id']}/demandes", headers=cliente,
                       json={"date": DEMAIN, "heure": "12:00", "prestation": "Pose perruque"}).status_code == 429
    autre_salon = inscrire(client, "salon", "0606060606")
    client.put("/api/mon-salon", headers=autre_salon, json={**VITRINE, "nom": "Autre"})
    premiere = client.get("/api/mes-demandes", headers=cliente).json()[0]
    assert client.post(f"/api/mon-salon/demandes/{premiere['id']}", headers=autre_salon,
                       json={"statut": "refusee"}).status_code == 404
    assert client.post(f"/api/mes-demandes/{premiere['id']}/annuler", headers=cliente).json()["statut"] == "annulee"
    assert client.post(f"/api/mon-salon/demandes/{premiere['id']}", headers=salon, json={"statut": "acceptee"}).status_code == 409


def test_vitrine_masquee(client):
    salon = inscrire(client, "salon", "0707123456")
    s = client.put("/api/mon-salon", headers=salon, json={**VITRINE, "visible": False}).json()
    assert client.get("/api/salons").json() == []
    assert client.get(f"/api/salons/{s['id']}").status_code == 404


def test_maquilleuse_a_domicile(client):
    maq = inscrire(client, "salon", "0707123456", nom="Awa Make-up")
    s = client.put("/api/mon-salon", headers=maq, json={**VITRINE, "nom": "Awa Make-up", "domicile": True,
                   "prestations": [{"n": "Maquillage mariée", "p": 35000, "d": 90, "c": "maquillage"}]}).json()
    assert s["domicile"] is True
    public = client.get("/api/salons?q=mariée").json()
    assert public[0]["nom"] == "Awa Make-up" and public[0]["domicile"] is True
    assert client.get("/api/salons").json()[0]["prestations"][0]["c"] == "maquillage"
    assert client.put("/api/mon-salon", headers=maq, json=VITRINE).json()["domicile"] is False, "décochée par défaut"
