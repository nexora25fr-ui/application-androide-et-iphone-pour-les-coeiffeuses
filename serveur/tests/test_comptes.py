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


def test_mot_de_passe_oublie_code_par_l_administration(client):
    from conftest import ADMIN
    h = inscrire(client, "salon", "0140135714", pays="BJ", nom="Soft Haïr")
    assert client.post("/api/comptes/mot-de-passe-oublie", json={"telephone": "0140135714", "pays": "BJ"}).json()["envoye"] is True
    client.post("/api/comptes/mot-de-passe-oublie", json={"telephone": "0140135714", "pays": "BJ"})
    assert client.post("/api/comptes/mot-de-passe-oublie", json={"telephone": "0199999999", "pays": "BJ"}).json()["envoye"] is True, "même réponse sans compte"
    demandes = client.get("/api/admin/mots-de-passe", headers=ADMIN).json()
    assert len(demandes) == 1 and demandes[0]["compte"]["nom"] == "Soft Haïr" and demandes[0]["compte"]["telephone"] == "+2290140135714"
    assert client.get("/api/admin/mots-de-passe").status_code == 401
    assert client.post("/api/comptes/nouveau-mot-de-passe", json={"telephone": "0140135714", "pays": "BJ", "code": "123456", "mot_de_passe": "nouveau123"}).status_code == 400, "pas encore de code"
    code = client.post(f"/api/admin/mots-de-passe/{demandes[0]['id']}/code", headers=ADMIN).json()["code"]
    assert len(code) == 6 and code.isdigit()
    faux = "000000" if code != "000000" else "111111"
    r = client.post("/api/comptes/nouveau-mot-de-passe", json={"telephone": "0140135714", "pays": "BJ", "code": faux, "mot_de_passe": "nouveau123"})
    assert r.status_code == 400 and "incorrect" in r.json()["detail"]
    ok = client.post("/api/comptes/nouveau-mot-de-passe", json={"telephone": "0140135714", "pays": "BJ", "code": code, "mot_de_passe": "nouveau123"})
    assert ok.status_code == 200 and ok.json()["compte"]["nom"] == "Soft Haïr"
    assert client.get("/api/comptes/moi", headers=h).status_code == 401, "anciennes connexions coupées"
    assert client.post("/api/comptes/connexion", json={"telephone": "0140135714", "pays": "BJ", "mot_de_passe": "nouveau123"}).status_code == 200
    assert client.post("/api/comptes/connexion", json={"telephone": "0140135714", "pays": "BJ", "mot_de_passe": "secret123"}).status_code == 401
    assert client.post("/api/comptes/nouveau-mot-de-passe", json={"telephone": "0140135714", "pays": "BJ", "code": code, "mot_de_passe": "autre1234"}).status_code == 400, "code à usage unique"
    assert client.get("/api/admin/mots-de-passe", headers=ADMIN).json() == []


def test_code_bloque_apres_cinq_erreurs_et_expire(client):
    from datetime import datetime, timedelta, timezone
    from app import db
    from app.comptes import Reinitialisation, _ECHECS
    from conftest import ADMIN
    inscrire(client, "cliente", "0505050505")
    client.post("/api/comptes/mot-de-passe-oublie", json={"telephone": "0505050505", "pays": "CI"})
    d = client.get("/api/admin/mots-de-passe", headers=ADMIN).json()[0]
    code = client.post(f"/api/admin/mots-de-passe/{d['id']}/code", headers=ADMIN).json()["code"]
    faux = "000000" if code != "000000" else "111111"
    for _ in range(5):
        _ECHECS.clear()
        client.post("/api/comptes/nouveau-mot-de-passe", json={"telephone": "0505050505", "pays": "CI", "code": faux, "mot_de_passe": "nouveau123"})
    _ECHECS.clear()
    assert client.post("/api/comptes/nouveau-mot-de-passe", json={"telephone": "0505050505", "pays": "CI", "code": code, "mot_de_passe": "nouveau123"}).status_code == 400, "bloqué après 5 erreurs"
    client.post("/api/comptes/mot-de-passe-oublie", json={"telephone": "0505050505", "pays": "CI"})
    d2 = client.get("/api/admin/mots-de-passe", headers=ADMIN).json()[0]
    code2 = client.post(f"/api/admin/mots-de-passe/{d2['id']}/code", headers=ADMIN).json()["code"]
    with db.SessionLocal() as s:
        s.get(Reinitialisation, d2["id"]).expire_le = datetime.now(timezone.utc) - timedelta(minutes=1)
        s.commit()
    r = client.post("/api/comptes/nouveau-mot-de-passe", json={"telephone": "0505050505", "pays": "CI", "code": code2, "mot_de_passe": "nouveau123"})
    assert r.status_code == 400 and "expiré" in r.json()["detail"]


def test_changer_son_mot_de_passe(client):
    h = inscrire(client, "vendeur", "0102030405")
    assert client.put("/api/comptes/moi/mot-de-passe", headers=h, json={"ancien": "mauvais", "nouveau": "nouveau123"}).status_code == 403
    r = client.put("/api/comptes/moi/mot-de-passe", headers=h, json={"ancien": "secret123", "nouveau": "nouveau123"})
    assert r.status_code == 200 and r.json()["jeton"]
    assert client.get("/api/comptes/moi", headers=h).status_code == 401
    assert client.get("/api/comptes/moi", headers={"Authorization": "Bearer " + r.json()["jeton"]}).status_code == 200


def test_liste_des_comptes_et_suspension(client):
    from conftest import ADMIN
    s = inscrire(client, "salon", "0707123456", nom="Nexora Haïr", ville="Ouedo")
    inscrire(client, "vendeur", "0102030405", nom="Alxesia Shop", ville="Lomé")
    inscrire(client, "cliente", "0505050505", nom="Awa Koné")
    assert client.get("/api/admin/comptes").status_code == 401
    tous = client.get("/api/admin/comptes", headers=ADMIN).json()
    assert {c["nom"] for c in tous} == {"Nexora Haïr", "Alxesia Shop", "Awa Koné"}
    hair = next(c for c in tous if c["nom"] == "Nexora Haïr")
    assert hair["en_ligne"] is True and hair["vu_le"] and hair["appareils"] == 1 and hair["pro"] is True and hair["role"] == "salon"
    assert [c["nom"] for c in client.get("/api/admin/comptes?role=vendeur", headers=ADMIN).json()] == ["Alxesia Shop"]
    assert [c["nom"] for c in client.get("/api/admin/comptes?q=lom", headers=ADMIN).json()] == ["Alxesia Shop"]
    assert client.post(f"/api/admin/comptes/{hair['id']}", headers=ADMIN, json={"statut": "bloque"}).json()["statut"] == "bloque"
    bloque = next(c for c in client.get("/api/admin/comptes", headers=ADMIN).json() if c["nom"] == "Nexora Haïr")
    assert bloque["statut"] == "bloque" and bloque["appareils"] == 0
    assert client.get("/api/comptes/moi", headers=s).status_code == 401, "déconnecté"
    assert client.post("/api/comptes/connexion", json={"telephone": "0707123456", "pays": "CI", "mot_de_passe": "secret123"}).status_code == 403
    assert client.post(f"/api/admin/comptes/{hair['id']}", headers=ADMIN, json={"statut": "actif"}).json()["statut"] == "actif"
    assert client.post("/api/comptes/connexion", json={"telephone": "0707123456", "pays": "CI", "mot_de_passe": "secret123"}).status_code == 200
    assert client.post("/api/admin/comptes/9999", headers=ADMIN, json={"statut": "bloque"}).status_code == 404


def test_derniere_version_android(client, monkeypatch):
    from app import main
    main._VERSION.update(t=0.0, v=None)
    monkeypatch.setattr(main, "_telecharger_version", lambda: "1.9.0")
    assert client.get("/api/version").json() == {"android": {"version": "1.9.0", "lien": "/android"}}
    monkeypatch.setattr(main, "_telecharger_version", lambda: (_ for _ in ()).throw(OSError("pas de réseau")))
    main._VERSION["t"] = 0.0
    assert client.get("/api/version").json()["android"]["version"] == "1.9.0", "garde la dernière connue"
    main._VERSION.update(t=0.0, v=None)
