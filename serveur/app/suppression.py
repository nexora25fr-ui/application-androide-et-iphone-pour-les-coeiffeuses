"""Suppression de compte demandée par son titulaire (exigée par Google Play et promise par la
politique de confidentialité).

Le compte est anonymisé plutôt qu'effacé ligne à ligne : les commandes, acomptes et paiements
passés restent pour la comptabilité (durée légale), mais ne portent plus ni nom ni téléphone.
La boutique est fermée et son catalogue effacé ; la vitrine du salon est retirée et ses photos
effacées ; la sauvegarde
en ligne du carnet est effacée. Refusée tant que de l'argent est en jeu (commande en cours,
somme à verser), pour ne léser personne.
"""
import secrets

from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.boutiques import Article, Boutique
from app.commandes import Commande, Sauvegarde
from app.comptes import Compte, SessionCompte
from app.salons import Demande, PhotoSalon, Salon
from app.securite import hash_password


def _compte(db: Session, requete) -> int:
    return db.scalar(select(func.count()).select_from(requete.subquery()))


def blocage(db: Session, compte: Compte) -> str | None:
    b = db.scalar(select(Boutique).where(Boutique.compte_id == compte.id))
    if b and _compte(db, select(Commande.id).where(Commande.boutique_id == b.id, Commande.demo.is_(False),
                                                    Commande.statut.in_(("payee", "expediee", "litige", "recue")))):
        return "Des ventes sont en cours ou attendent leur versement : attendez qu'elles soient terminées."
    if _compte(db, select(Commande.id).where(Commande.acheteur_id == compte.id, Commande.demo.is_(False),
                                             Commande.statut.in_(("payee", "expediee", "litige")))):
        return "Vous avez des commandes en cours : confirmez leur réception (ou signalez un problème) d'abord."
    s = db.scalar(select(Salon).where(Salon.compte_id == compte.id))
    if s and _compte(db, select(Demande.id).where(Demande.salon_id == s.id, Demande.acompte_paye.is_(True),
                                                  Demande.acompte_verse.is_(False))):
        return "Des acomptes de vos clientes ne sont pas encore réglés : attendez leur versement."
    return None


def supprimer_compte(db: Session, compte: Compte) -> None:
    raison = blocage(db, compte)
    if raison:
        raise HTTPException(409, raison)
    for s in db.scalars(select(SessionCompte).where(SessionCompte.compte_id == compte.id)):
        db.delete(s)
    for s in db.scalars(select(Sauvegarde).where(Sauvegarde.compte_id == compte.id)):
        db.delete(s)
    b = db.scalar(select(Boutique).where(Boutique.compte_id == compte.id))
    if b:
        for a in db.scalars(select(Article).where(Article.boutique_id == b.id)):
            db.delete(a)
        b.statut, b.nom, b.description, b.whatsapp, b.adresse = "suspendue", "Boutique fermée", "", "", ""
        b.paiement_numero = b.paiement_moyen = None
    s = db.scalar(select(Salon).where(Salon.compte_id == compte.id))
    if s:
        for p in db.scalars(select(PhotoSalon).where(PhotoSalon.salon_id == s.id)):
            db.delete(p)
        s.visible, s.nom, s.description, s.whatsapp, s.adresse = False, "Salon fermé", "", "", ""
        s.paiement_numero = s.paiement_moyen = None
    compte.nom, compte.telephone, compte.ville, compte.quartier = "Compte supprimé", f"supprime-{compte.id}", "", ""
    compte.mot_de_passe, compte.statut, compte.pro_fin = hash_password(secrets.token_urlsafe(24)), "supprime", None
    db.commit()
