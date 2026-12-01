from datetime import date, datetime, timedelta, timezone

import pytest

from app import db, devises
from app.commandes import Commande
from app.salons import Demande
from conftest import ADMIN, inscrire
from paiement_simule import CinetPaySimule
from test_boutiques import FICHE, creer_boutique


@pytest.fixture(autouse=True)
def sans_internet(monkeypatch):
    monkeypatch.setattr(devises, "_telecharger", lambda: (_ for _ in ()).throw(OSError("pas de réseau")))
    devises._DERNIER_ESSAI["t"] = 0


def boutique_active(client):
    h, b, a = creer_boutique(client)
    client.post(f"/api/admin/boutiques/{b['id']}", headers=ADMIN, json={"statut": "active"})
    return h, b, a


def test_sans_paiement_configure_rien_n_est_vendu_et_le_whatsapp_reste_visible(client, monkeypatch):
    monkeypatch.delenv("PAIEMENT_DEMO", raising=False)
    _, b, a = boutique_active(client)
    salon = inscrire(client, "salon", "0707123456")
    r = client.post("/api/commandes", headers=salon, json={"boutique_id": b["id"], "lignes": [{"article_id": a["id"], "qte": 2}]})
    assert r.status_code == 503
    assert client.get("/api/boutiques").json()[0]["whatsapp"] == "+2250102030405"
    with db.SessionLocal() as s:
        assert s.query(Commande).count() == 0, "aucune commande fantôme"


def test_achat_paye_argent_protege_puis_verse_au_vendeur(client, monkeypatch):
    cp = CinetPaySimule(monkeypatch, statut="PENDING")
    hv, b, a = boutique_active(client)
    client.put("/api/ma-boutique", headers=hv, json={**FICHE, "paiement_numero": "+2250102030405", "paiement_moyen": "wave"})
    assert client.get("/api/boutiques").json()[0]["whatsapp"] == "", "numéro masqué avant achat"
    assert client.get("/api/articles").json()[0]["boutique"]["whatsapp"] == ""
    salon = inscrire(client, "salon", "0707123456", nom="Salon Belle Tresse")
    r = client.post("/api/commandes", headers=salon, json={"boutique_id": b["id"], "lignes": [{"article_id": a["id"], "qte": 3}],
                    "mode": "livraison", "adresse": "Cocody, rue des Jardins"})
    assert r.status_code == 201, r.text
    cmd, pay = r.json()["commande"], r.json()["paiement"]
    assert cmd["total"] == 4500 and pay["montant"] == 4500 and cp.creations[pay["reference"]]["currency"] == "XOF"
    assert cmd["boutique"]["whatsapp"] == ""
    assert client.get(f"/api/paiements/{pay['reference']}").json()["statut"] == "en_attente"
    assert client.get("/api/ma-boutique/commandes", headers=hv).json() == [], "le vendeur ne voit pas une commande impayée"
    cp.statut = "ACCEPTED"
    assert client.post("/api/paiements/notification", data={"cpm_trans_id": pay["reference"]}).status_code == 200
    mes = client.get("/api/mes-commandes", headers=salon).json()[0]
    assert mes["statut"] == "payee" and mes["boutique"]["whatsapp"] == "+2250102030405"
    vue = client.get("/api/ma-boutique/commandes", headers=hv).json()[0]
    assert vue["acheteur"]["telephone"] == "+2250707123456" and vue["commission"] == 360 and vue["net_vendeur"] == 4140
    assert client.post(f"/api/ma-boutique/commandes/{vue['id']}/expediee", headers=hv).json()["statut"] == "expediee"
    assert client.get("/api/admin/versements", headers=ADMIN).json()["a_verser"] == [], "rien à verser avant réception"
    assert client.post(f"/api/mes-commandes/{vue['id']}/recue", headers=salon).json()["statut"] == "recue"
    dus = client.get("/api/admin/versements", headers=ADMIN).json()["a_verser"]
    assert dus == [{"beneficiaire": "boutique", "id": b["id"], "nom": "Mèches de Treichville", "pays": "CI", "numero": "+2250102030405",
                    "moyen": "wave", "montant": 4140.0, "devise": "XOF", "nb": 1}]
    v = client.post("/api/admin/versements", headers=ADMIN, json={"beneficiaire": "boutique", "id": b["id"], "moyen": "wave", "reference": "W-1"})
    assert v.status_code == 201 and v.json()["montant"] == 4140
    assert client.get("/api/admin/versements", headers=ADMIN).json()["a_verser"] == []
    rev = client.get("/api/admin/revenus", headers=ADMIN).json()
    assert rev["commissions_ventes_xof"] == 360 and rev["volume_ventes_xof"] == 4500 and rev["nb_ventes"] == 1


def test_le_serveur_fixe_les_prix_et_refuse_les_commandes_douteuses(client, monkeypatch):
    CinetPaySimule(monkeypatch)
    hv, b, a = boutique_active(client)
    cliente = inscrire(client, "cliente", "0505050505")
    r = client.post("/api/commandes", headers=cliente, json={"boutique_id": b["id"], "lignes": [{"article_id": a["id"], "qte": 1, "prix": 1}]})
    assert r.json()["commande"]["total"] == 1500
    assert client.post("/api/commandes", headers=hv, json={"boutique_id": b["id"], "lignes": [{"article_id": a["id"], "qte": 1}]}).status_code == 409
    client.put(f"/api/ma-boutique/articles/{a['id']}?garder_photo=true", headers=hv, json={"nom": "X-pression", "categorie": "meches", "prix": 1500, "disponible": False})
    assert client.post("/api/commandes", headers=cliente, json={"boutique_id": b["id"], "lignes": [{"article_id": a["id"], "qte": 1}]}).status_code == 409
    assert client.post("/api/commandes", headers=cliente, json={"boutique_id": b["id"], "lignes": [{"article_id": 999, "qte": 1}]}).status_code == 422


def test_montant_paye_insuffisant_refuse(client, monkeypatch):
    cp = CinetPaySimule(monkeypatch, montant_paye=100)
    _, b, a = boutique_active(client)
    cliente = inscrire(client, "cliente", "0505050505")
    pay = client.post("/api/commandes", headers=cliente, json={"boutique_id": b["id"], "lignes": [{"article_id": a["id"], "qte": 1}]}).json()["paiement"]
    assert client.get(f"/api/paiements/{pay['reference']}").json()["statut"] == "echouee"
    assert client.get("/api/mes-commandes", headers=cliente).json()[0]["statut"] == "a_payer"


def test_litige_et_confirmation_d_office(client, monkeypatch):
    CinetPaySimule(monkeypatch)
    hv, b, a = boutique_active(client)
    cliente = inscrire(client, "cliente", "0505050505")
    ids = []
    for _ in range(2):
        pay = client.post("/api/commandes", headers=cliente, json={"boutique_id": b["id"], "lignes": [{"article_id": a["id"], "qte": 1}]}).json()["paiement"]
        client.get(f"/api/paiements/{pay['reference']}")
    ids = [c["id"] for c in client.get("/api/ma-boutique/commandes", headers=hv).json()]
    for i in ids:
        client.post(f"/api/ma-boutique/commandes/{i}/expediee", headers=hv)
    assert client.post(f"/api/mes-commandes/{ids[0]}/probleme", headers=cliente, json={"texte": "Couleur différente de la photo"}).json()["statut"] == "litige"
    with db.SessionLocal() as s:
        c = s.get(Commande, ids[1])
        c.expediee_le = datetime.now(timezone.utc) - timedelta(days=8)
        s.commit()
    statuts = {c["id"]: c["statut"] for c in client.get("/api/mes-commandes", headers=cliente).json()}
    assert statuts == {ids[0]: "litige", ids[1]: "recue"}, "reçue d'office après 7 jours"
    lit = client.get("/api/admin/versements", headers=ADMIN).json()["litiges"]
    assert lit[0]["probleme"] == "Couleur différente de la photo" and lit[0]["acheteur"]["telephone"] == "+2250505050505"
    assert client.post(f"/api/admin/commandes/{ids[0]}", headers=ADMIN, json={"statut": "recue"}).json()["statut"] == "recue"
    assert client.get("/api/admin/versements", headers=ADMIN).json()["a_verser"][0]["nb"] == 2


def test_mode_demo_ne_compte_ni_versement_ni_revenu(client, monkeypatch):
    monkeypatch.delenv("CINETPAY_APIKEY", raising=False)
    monkeypatch.setenv("PAIEMENT_DEMO", "1")
    hv, b, a = boutique_active(client)
    cliente = inscrire(client, "cliente", "0505050505")
    pay = client.post("/api/commandes", headers=cliente, json={"boutique_id": b["id"], "lignes": [{"article_id": a["id"], "qte": 1}]}).json()["paiement"]
    assert "/paiement/demo/" in pay["url"] and "Aucun argent" in client.get(pay["url"].split("testserver")[-1]).text
    assert "Paiement reçu" in client.post(f"/paiement/demo/{pay['reference']}?ok=1").text
    c = client.get("/api/mes-commandes", headers=cliente).json()[0]
    assert c["statut"] == "payee" and c["demo"] is True
    client.post(f"/api/mes-commandes/{c['id']}/recue", headers=cliente)
    assert client.get("/api/admin/versements", headers=ADMIN).json()["a_verser"] == []
    salon = inscrire(client, "salon", "0707123456")
    pro = client.post("/api/options", headers=salon, json={"objet": "pro", "code": "p1"}).json()
    client.post(f"/paiement/demo/{pro['reference']}?ok=1")
    assert client.get("/api/admin/revenus", headers=ADMIN).json()["total_xof"] == 0, "la démonstration ne rapporte rien"


VITRINE = {"nom": "Salon Belle Tresse", "pays": "CI", "ville": "Abidjan", "quartier": "Cocody", "whatsapp": "+2250707123456",
           "acompte_pct": 30, "paiement_numero": "+2250707123456", "paiement_moyen": "orange",
           "prestations": [{"n": "Knotless braids", "p": 15000, "d": 360, "c": "tresses"}, {"n": "Brushing", "p": 3000, "d": 45}]}
DEMAIN = (date.today() + timedelta(days=1)).isoformat()


def test_acompte_de_reservation(client, monkeypatch):
    CinetPaySimule(monkeypatch)
    salon = inscrire(client, "salon", "0707123456")
    assert client.get("/api/comptes/moi", headers=salon).json()["pro"] is True, "1 mois Pro offert"
    s = client.put("/api/mon-salon", headers=salon, json=VITRINE).json()
    assert client.get("/api/salons").json()[0]["whatsapp"] == "", "réservation par l'application"
    cliente = inscrire(client, "cliente", "0505050505")
    d1 = client.post(f"/api/salons/{s['id']}/demandes", headers=cliente, json={"date": DEMAIN, "heure": "08:00", "prestation": "Knotless braids"}).json()
    d2 = client.post(f"/api/salons/{s['id']}/demandes", headers=cliente, json={"date": DEMAIN, "heure": "15:00", "prestation": "Brushing"}).json()
    r1 = client.post(f"/api/mon-salon/demandes/{d1['id']}", headers=salon, json={"statut": "acceptee"}).json()
    r2 = client.post(f"/api/mon-salon/demandes/{d2['id']}", headers=salon, json={"statut": "acceptee"}).json()
    assert r1["acompte"] == 4500 and r2["acompte"] == 0, "pas d'acompte sous 5 000 F CFA"
    mes = {d["id"]: d for d in client.get("/api/mes-demandes", headers=cliente).json()}
    assert mes[d1["id"]]["salon"]["whatsapp"] == "" and mes[d2["id"]]["salon"]["whatsapp"] == "+2250707123456"
    pay = client.post(f"/api/mes-demandes/{d1['id']}/acompte", headers=cliente).json()
    assert pay["montant"] == 4500
    client.get(f"/api/paiements/{pay['reference']}")
    assert client.get("/api/mes-demandes", headers=cliente).json()[-1]["acompte_paye"] is True
    assert client.post(f"/api/mes-demandes/{d2['id']}/acompte", headers=cliente).status_code == 409
    assert client.get("/api/admin/versements", headers=ADMIN).json()["a_verser"] == [], "dû au salon après la date"
    with db.SessionLocal() as sess:
        sess.get(Demande, d1["id"]).date = (date.today() - timedelta(days=1)).isoformat()
        sess.commit()
    du = client.get("/api/admin/versements", headers=ADMIN).json()["a_verser"]
    assert du[0]["beneficiaire"] == "salon" and du[0]["montant"] == 4275 and du[0]["moyen"] == "orange", "commission Pro 5 %"
    assert client.get("/api/admin/revenus", headers=ADMIN).json()["commissions_acomptes_xof"] == 225


def test_salon_qui_annule_apres_acompte_rembourse_la_cliente(client, monkeypatch):
    CinetPaySimule(monkeypatch)
    salon = inscrire(client, "salon", "0707123456")
    s = client.put("/api/mon-salon", headers=salon, json=VITRINE).json()
    cliente = inscrire(client, "cliente", "0505050505", nom="Awa Koné")
    d = client.post(f"/api/salons/{s['id']}/demandes", headers=cliente, json={"date": DEMAIN, "heure": "08:00", "prestation": "Knotless braids"}).json()
    client.post(f"/api/mon-salon/demandes/{d['id']}", headers=salon, json={"statut": "acceptee"})
    client.get(f"/api/paiements/{client.post(f'/api/mes-demandes/{d['id']}/acompte', headers=cliente).json()['reference']}")
    client.post(f"/api/mon-salon/demandes/{d['id']}", headers=salon, json={"statut": "refusee", "reponse": "Coiffeuse malade"})
    du = client.get("/api/admin/versements", headers=ADMIN).json()["a_verser"]
    assert du[0]["beneficiaire"] == "remboursement" and du[0]["montant"] == 4500 and du[0]["numero"] == "+2250505050505"
    assert client.post("/api/admin/versements", headers=ADMIN, json={"beneficiaire": "remboursement", "id": d["id"], "moyen": "orange"}).status_code == 201
    assert client.get("/api/admin/versements", headers=ADMIN).json()["a_verser"] == []


def test_salon_pro_paye_et_sauvegarde_en_ligne(client, monkeypatch):
    CinetPaySimule(monkeypatch)
    salon = inscrire(client, "salon", "0707123456")
    fin_essai = client.get("/api/comptes/moi", headers=salon).json()["pro_fin"]
    carnet = {"app": "carnet-salon", "clients": {"c1": {"name": "Awa"}}, "rdv": {}}
    assert client.put("/api/mon-carnet", headers=salon, json=carnet).status_code == 200
    assert client.get("/api/mon-carnet", headers=salon).json()["carnet"]["clients"]["c1"]["name"] == "Awa"
    pay = client.post("/api/options", headers=salon, json={"objet": "pro", "code": "p3"}).json()
    assert pay["montant"] == 8000
    client.get(f"/api/paiements/{pay['reference']}")
    from app.commerce import ajouter_mois
    assert client.get("/api/comptes/moi", headers=salon).json()["pro_fin"] == ajouter_mois(date.fromisoformat(fin_essai), 3).isoformat()
    assert client.get("/api/admin/revenus", headers=ADMIN).json()["pro_xof"] == 8000
    from app.comptes import Compte
    with db.SessionLocal() as s:
        s.query(Compte).filter(Compte.telephone == "+2250707123456").one().pro_fin = date.today() - timedelta(days=1)
        s.commit()
    assert client.put("/api/mon-carnet", headers=salon, json=carnet).status_code == 402
    assert client.put("/api/mon-carnet", headers=salon, json={"app": "autre"}).status_code in (402, 422)


def test_retour_vers_l_application_seulement_si_autorisee(client, monkeypatch):
    monkeypatch.delenv("CINETPAY_APIKEY", raising=False)
    monkeypatch.setenv("PAIEMENT_DEMO", "1")
    _, b, a = boutique_active(client)
    cliente = inscrire(client, "cliente", "0505050505")
    corps = {"boutique_id": b["id"], "lignes": [{"article_id": a["id"], "qte": 1}]}
    bon = client.post("/api/commandes", headers=cliente, json={**corps, "retour": "https://nexora25fr-ui.github.io/application-androide-et-iphone-pour-les-coeiffeuses/"}).json()["paiement"]
    page = client.post(f"/paiement/demo/{bon['reference']}?ok=1&app=https%3A%2F%2Fnexora25fr-ui.github.io%2Fapplication-androide-et-iphone-pour-les-coeiffeuses%2F").text
    assert "https://nexora25fr-ui.github.io/application-androide-et-iphone-pour-les-coeiffeuses/?paiement=" in page
    faux = client.post("/api/commandes", headers=cliente, json={**corps, "retour": "https://site-pirate.example/"}).json()["paiement"]
    assert "site-pirate" not in faux["url"]
    assert "site-pirate" not in client.post(f"/paiement/demo/{faux['reference']}?ok=1&app=https%3A%2F%2Fsite-pirate.example%2F").text


def test_monnaie_non_encaissable_garde_le_contact_direct(client, monkeypatch):
    CinetPaySimule(monkeypatch)
    h = inscrire(client, "vendeur", "0612345678", pays="FR", ville="Paris")
    b = client.put("/api/ma-boutique", headers=h, json={**FICHE, "pays": "FR", "ville": "Paris", "whatsapp": "+33612345678"}).json()
    a = client.post("/api/ma-boutique/articles", headers=h, json={"nom": "Perruque lace", "categorie": "perruques", "prix": 120}).json()
    client.post(f"/api/admin/boutiques/{b['id']}", headers=ADMIN, json={"statut": "active"})
    vue = client.get("/api/boutiques?pays=FR").json()[0]
    assert vue["whatsapp"] == "+33612345678" and vue["paiement_en_ligne"] is False
    cliente = inscrire(client, "cliente", "0505050505")
    r = client.post("/api/commandes", headers=cliente, json={"boutique_id": b["id"], "lignes": [{"article_id": a["id"], "qte": 1}]})
    assert r.status_code == 422 and "EUR" in r.json()["detail"]
