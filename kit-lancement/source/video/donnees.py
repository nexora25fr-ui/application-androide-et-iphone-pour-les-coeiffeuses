"""Données de démonstration pour la vidéo (base SQLite jetable) : ventes et visites du vendeur,
acompte payé de la cliente. Usage : python donnees.py <fichier.db> <boutique_id> <salon_id> <demande_id> <acheteur_id>..."""
import json
import random
import sys
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "serveur"))
from app import db  # noqa: E402

db.configurer("sqlite:///" + sys.argv[1])
from app.commandes import Commande  # noqa: E402
from app.salons import Demande  # noqa: E402
from app.stats import Vue  # noqa: E402

boutique, salon, demande = map(int, sys.argv[2:5])
acheteurs = [int(x) for x in sys.argv[5:]]
random.seed(7)
maintenant = datetime.now(timezone.utc)
ARTICLES = [("Mèches X-pression 1B, 48 pouces", 1500), ("Mèches bouclées crochet, couleur 27", 2500),
            ("Ultra Braid 1B", 1200), ("Crème défrisante", 3500), ("Huile de soin coco", 2000)]
with db.SessionLocal() as s:
    for k in range(30):  # visites : la boutique se fait connaître au fil du mois
        jour = date.today() - timedelta(days=29 - k)
        s.add(Vue(cible="boutique", cible_id=boutique, jour=jour, visites=3 + k // 2 + random.randint(0, 6),
                  apparitions=12 + k * 2 + random.randint(0, 15)))
        s.add(Vue(cible="salon", cible_id=salon, jour=jour, visites=2 + k // 3 + random.randint(0, 4), apparitions=8 + k + random.randint(0, 9)))
    for n in range(16):
        lignes = []
        for nom, prix in random.sample(ARTICLES, random.randint(1, 2)):
            lignes.append({"article_id": 0, "nom": nom, "couleur": "", "longueur": "", "prix": prix, "qte": random.choice([2, 3, 4, 6])})
        total = Decimal(sum(l["prix"] * l["qte"] for l in lignes))
        commission = (total * Decimal("0.08")).quantize(Decimal("0.01"))
        payee = maintenant - timedelta(days=random.randint(0, 27), hours=random.randint(0, 10))
        s.add(Commande(reference=f"NC-DEMO-{n:03d}", acheteur_id=random.choice(acheteurs), boutique_id=boutique, lignes=json.dumps(lignes),
                       total=total, devise="XOF", commission_pct=Decimal(8), commission=commission, net_vendeur=total - commission,
                       mode="retrait", statut="versee" if n > 3 else "recue", demo=False, cree_le=payee, payee_le=payee, recue_le=payee))
    d = s.get(Demande, demande)
    d.statut, d.prix, d.devise, d.acompte, d.acompte_paye = "acceptee", Decimal(15000), "XOF", Decimal(4500), True
    d.acompte_paye_le, d.acompte_commission = maintenant, Decimal(225)
    s.commit()
print("données de démonstration ajoutées")
