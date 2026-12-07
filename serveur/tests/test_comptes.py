from conftest import inscrire


def test_inscription_connexion_et_profil(client):
    h = inscrire(client, "salon", "07 07 12 34 56")
    moi = client.get("/api/comptes/moi", headers=h).json()
    assert moi["telephone"] == "+2250707123456" and moi["role"] == "salon"
    r = client.post("/api/comptes/connexion", json={"telephone": "0707123456", "pays": "CI", "mot_de_passe": "secret123"})
    assert r.status_code == 200 and r.json()["jeton"]


def test_numero_francais_et_international(client):
    h = inscrire(client, "cliente", "06 12 34 56 78", pays="FR", ville="Paris")
    assert client.get("/api/comptes/moi", headers=h).json()["telephone"] == "+33612345678"
    r = client.post("/api/comptes/connexion", json={"telephone": "+33 6 12 34 56 78", "pays": "CI", "mot_de_passe": "secret123"})
    assert r.status_code == 200


def test_numero_deja_utilise(client):
    inscrire(client, "salon", "0707123456")
    r = client.post("/api/comptes/inscription", json={"role": "vendeur", "nom": "Autre", "telephone": "+2250707123456",
                    "mot_de_passe": "secret123", "pays": "CI", "ville": "Abidjan"})
    assert r.status_code == 409


def test_mauvais_mot_de_passe_puis_verrouillage(client):
    inscrire(client, "salon", "0707123456")
    for _ in range(5):
        r = client.post("/api/comptes/connexion", json={"telephone": "0707123456", "pays": "CI", "mot_de_passe": "faux"})
        assert r.status_code == 401
    r = client.post("/api/comptes/connexion", json={"telephone": "0707123456", "pays": "CI", "mot_de_passe": "secret123"})
    assert r.status_code == 429


def test_deconnexion_invalide_le_jeton(client):
    h = inscrire(client, "salon", "0707123456")
    assert client.post("/api/comptes/deconnexion", headers=h).status_code == 204
    assert client.get("/api/comptes/moi", headers=h).status_code == 401


def test_sans_jeton_ou_role_inconnu(client):
    assert client.get("/api/comptes/moi").status_code == 401
    r = client.post("/api/comptes/inscription", json={"role": "admin", "nom": "X", "telephone": "0707123456",
                    "mot_de_passe": "secret123", "pays": "CI", "ville": "Abidjan"})
    assert r.status_code == 422


def test_pays_et_application_servie(client):
    pays = client.get("/api/pays").json()
    assert {"CI", "SN", "CM", "BJ", "FR"} <= {p["code"] for p in pays["pays"]}
    assert client.get("/health").json() == {"statut": "ok"}
    assert client.get("/ready").status_code == 200
    page = client.get("/")
    assert page.status_code == 200 and "NEXORA Coiffure" in page.text
    assert client.get("/api/pays", headers={"Origin": "https://exemple.org"}).headers["access-control-allow-origin"] == "*"


def test_lien_court_android(client):
    r = client.get("/android", follow_redirects=False)
    assert r.status_code == 302
    assert r.headers["location"].endswith("/releases/latest/download/nexora-coiffure.apk")
