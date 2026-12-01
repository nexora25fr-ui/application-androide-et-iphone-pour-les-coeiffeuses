# Carnet du salon

Application pour coiffeuses, sur iPhone et Android : agenda, fiches clients, caisse et tarifs du salon.

**Version en ligne :** https://claude.ai/artifact/XxBuzxN9jJeCnfSLzTU9m8
(réservée à la propriétaire et aux personnes invitées en tant qu'Éditeur ; les données y sont synchronisées entre le téléphone, la tablette et l'ordinateur).

## Fonctionnalités

- **Agenda** : la journée avec les heures en grand, la barre d'occupation du fauteuil, les créneaux libres (toucher un créneau libre pour y placer un rendez-vous) et une alerte quand deux rendez-vous se chevauchent.
- **Rendez-vous** : choix des prestations avec calcul automatique de la durée et du prix, encaissement en un geste (carte, espèces, chèque, autre), absence marquée, SMS de rappel prêt à copier.
- **Clientèle** : fiche par client avec téléphone, formule couleur (nuances, oxydant, temps de pose), notes et historique des visites. Une allergie notée sur la fiche est signalée partout.
- **Caisse** : chiffre d'affaires du jour, de la semaine ou du mois, panier moyen, montant restant à encaisser, absences, répartition par moyen de paiement et par prestation.
- **Tarifs** : 11 prestations de départ, avec des prix indicatifs à adapter. On y règle aussi le nom du salon et ses horaires.
- **Exemples** : un bouton remplit le carnet avec des clients fictifs (numéros réservés à la fiction, en 06 39 98), que l'on peut retirer ensuite.

## Installer sur le téléphone

- **iPhone** : ouvrir le lien dans Safari, toucher Partager puis « Sur l'écran d'accueil ».
- **Android** : ouvrir le lien dans Chrome, toucher le menu ⋮ puis « Ajouter à l'écran d'accueil ».

## Fichiers

| Fichier | Rôle |
| --- | --- |
| `app/carnet-salon.html` | Source de l'application publiée sur Claude. C'est le fichier à modifier. |
| `index.html` | Version autonome, à ouvrir directement dans un navigateur (double-clic sur le PC). Générée, ne pas la modifier à la main. |
| `scripts/construire-index.sh` | Régénère `index.html` à partir de `app/carnet-salon.html`. |

Après une modification de `app/carnet-salon.html` :

```bash
./scripts/construire-index.sh
```

## Où sont les données

- **Version Claude** : dans la base de données de l'application, en ligne (collections `clients`, `rdv`, `services`, `settings`). Seuls la propriétaire et les Éditeurs peuvent les lire ou les modifier ; une personne qui n'a qu'un accès en lecture ne voit aucune fiche.
- **Version autonome (`index.html`)** : uniquement dans le navigateur qui l'ouvre (stockage local). Rien n'est envoyé ailleurs, mais les données ne passent pas d'un appareil à l'autre et disparaissent si l'on efface les données du navigateur.
