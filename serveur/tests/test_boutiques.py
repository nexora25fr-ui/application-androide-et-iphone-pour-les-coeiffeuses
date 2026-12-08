from datetime import date, timedelta

from conftest import ADMIN, inscrire

FICHE = {"nom": "Mèches de Treichville", "types": ["meches", "produits"], "description": "Mèches X-pression, Ultra Braid",
         "whatsapp": "+2250102030405", "adresse": "Marché de Treichville", "livraison": True,
         "pays": "CI", "ville": "Abidjan", "quartier": "Treichville"}
PHOTO = "data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg=="


def creer_boutique(client):
    h = inscrire(client, "vendeur", "0102030405")
    b = client.put("/api/ma-boutique", headers=h, json=FICHE).json()
    a = client.post("/api/ma-boutique/articles", headers=h, json={"nom": "X-pression 3X", "categorie": "meches",
                    "marque": "X-pression", "couleur": "1B", "longueur": "48 pouces", "prix": 1500, "photo": PHOTO})
    assert a.status_code == 201, a.text
    return h, b, a.json()


def activer(client, boutique_id, jours=30):
    fin = (date.today() + timedelta(days=jours)).isoformat()
    r = client.post(f"/api/admin/boutiques/{boutique_id}", headers=ADMIN, json={"statut": "active", "abonnement_fin": fin})
    assert r.status_code == 200, r.text


def test_boutique_cachee_tant_que_non_validee(client):
    h, b, _ = creer_boutique(client)
    assert b["statut"] == "en_attente" and b["visible"] is False
    assert client.get("/api/boutiques").json() == []
    assert client.get(f"/api/boutiques/{b['id']}").status_code == 404
    assert client.get("/api/articles?q=1B").json() == []


def test_validation_puis_recherche(client):
    h, b, a = creer_boutique(client)
    activer(client, b["id"])
    liste = client.get("/api/boutiques?pays=CI&type=meches").json()
    assert [x["nom"] for x in liste] == ["Mèches de Treichville"] and liste[0]["nb_articles"] == 1
    assert liste[0]["devise"] == "XOF"
    trouve = client.get("/api/articles?q=1b&ville=abidjan").json()
    assert trouve[0]["nom"] == "X-pression 3X" and trouve[0]["boutique"]["whatsapp"] == "+2250102030405"
    assert client.get("/api/boutiques?pays=SN").json() == []
    photo = client.get(f"/api/articles/{a['id']}/photo")
    assert photo.status_code == 200 and photo.headers["content-type"] == "image/png"


def test_validation_gratuite_suffit(client):
    h, b, _ = creer_boutique(client)
    assert client.post(f"/api/admin/boutiques/{b['id']}", headers=ADMIN, json={"statut": "active"}).status_code == 200
    assert client.get("/api/ma-boutique", headers=h).json()["visible"] is True
    assert client.post(f"/api/admin/boutiques/{b['id']}", headers=ADMIN, json={"statut": "suspendue"}).status_code == 200
    assert client.get("/api/boutiques").json() == []


def test_droits_du_vendeur(client):
    h, b, a = creer_boutique(client)
    autre = inscrire(client, "vendeur", "0506070809")
    client.put("/api/ma-boutique", headers=autre, json={**FICHE, "nom": "Autre boutique"})
    assert client.put(f"/api/ma-boutique/articles/{a['id']}", headers=autre,
                      json={"nom": "Volé", "categorie": "meches", "prix": 1}).status_code == 404
    assert client.delete(f"/api/ma-boutique/articles/{a['id']}", headers=autre).status_code == 404
    cliente = inscrire(client, "cliente", "0708091011")
    assert client.put("/api/ma-boutique", headers=cliente, json=FICHE).status_code == 403


def test_modifier_article_en_gardant_la_photo(client):
    h, b, a = creer_boutique(client)
    r = client.put(f"/api/ma-boutique/articles/{a['id']}?garder_photo=true", headers=h,
                   json={"nom": "X-pression 3X", "categorie": "meches", "prix": 1200, "disponible": False})
    assert r.json()["prix"] == 1200 and r.json()["photo"] is True and r.json()["disponible"] is False
    assert client.delete(f"/api/ma-boutique/articles/{a['id']}", headers=h).status_code == 204


def test_photo_refusee_si_pas_une_image(client):
    h, b, _ = creer_boutique(client)
    r = client.post("/api/ma-boutique/articles", headers=h, json={"nom": "Test", "categorie": "meches", "prix": 10,
                    "photo": "data:text/html;base64,PHNjcmlwdD4="})
    assert r.status_code == 422


def test_administration_protegee_et_chiffres(client):
    creer_boutique(client)
    assert client.get("/api/admin/boutiques").status_code == 401
    assert client.get("/api/admin/boutiques", headers={"Authorization": "Bearer faux"}).status_code == 401
    attente = client.get("/api/admin/boutiques?statut=en_attente", headers=ADMIN).json()
    assert attente[0]["compte"]["telephone"] == "+2250102030405"
    chiffres = client.get("/api/admin/chiffres", headers=ADMIN).json()
    assert chiffres["comptes"]["vendeur"] == 1 and chiffres["boutiques"]["en_attente"] == 1


def test_texte_abonnement_modifiable(client):
    assert "gratuite" in client.get("/api/parametres").json()["abonnement"]
    texte = "Abonnement : 5 000 F CFA par mois, à payer par Wave au +225 01 00 00 00 00."
    assert client.put("/api/admin/parametres", headers=ADMIN, json={"abonnement": texte}).status_code == 200
    assert client.get("/api/parametres").json()["abonnement"] == texte


def test_compte_bloque_retire_la_boutique(client):
    h, b, _ = creer_boutique(client)
    activer(client, b["id"])
    compte_id = client.get("/api/comptes/moi", headers=h).json()["id"]
    assert client.post(f"/api/admin/comptes/{compte_id}", headers=ADMIN, json={"statut": "bloque"}).status_code == 200
    assert client.get("/api/boutiques").json() == []
    assert client.get("/api/comptes/moi", headers=h).status_code == 401


def test_produits_de_maquillage(client):
    h, b, _ = creer_boutique(client)
    r = client.post("/api/ma-boutique/articles", headers=h, json={"nom": "Rouge à lèvres mat", "categorie": "maquillage", "prix": 2500})
    assert r.status_code == 201 and r.json()["categorie"] == "maquillage"
    activer(client, b["id"])
    assert [a["nom"] for a in client.get("/api/articles?categorie=maquillage").json()] == ["Rouge à lèvres mat"]
