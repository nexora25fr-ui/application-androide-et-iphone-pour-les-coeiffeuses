"""CinetPay simulé : mêmes réponses que l'API v2 (création 201, vérification ACCEPTED/REFUSED)."""
from app import paiements


class CinetPaySimule:
    def __init__(self, monkeypatch, statut="ACCEPTED", montant_paye=None):
        monkeypatch.setenv("CINETPAY_APIKEY", "cle-test")
        monkeypatch.setenv("CINETPAY_SITE_ID", "123456")
        monkeypatch.delenv("PAIEMENT_DEMO", raising=False)
        self.statut, self.montant_paye, self.creations = statut, montant_paye, {}
        monkeypatch.setattr(paiements, "_post_json", self.repondre)
        paiements._DERNIERE_VERIF.clear()

    def repondre(self, url, corps):
        if url.endswith("/check"):
            c = self.creations[corps["transaction_id"]]
            return {"code": "00", "message": "SUCCES", "data": {"status": self.statut, "currency": c["currency"],
                    "amount": str(self.montant_paye if self.montant_paye is not None else c["amount"])}}
        self.creations[corps["transaction_id"]] = corps
        return {"code": "201", "message": "CREATED",
                "data": {"payment_token": "tok", "payment_url": "https://checkout.cinetpay.com/payment/" + corps["transaction_id"]}}
