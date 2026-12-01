# Carnet du salon

Application pour coiffeuses, sur iPhone, Android et ordinateur : agenda, fiches clients, caisse et tarifs du salon.

## Où l'utiliser

| Version | Lien | Données |
| --- | --- | --- |
| **Claude** | https://claude.ai/artifact/XxBuzxN9jJeCnfSLzTU9m8 | En ligne, synchronisées entre tous les appareils. Réservée à la propriétaire et aux personnes invitées en tant qu'Éditeur. |
| **Site web installable** | https://nexora25fr-ui.github.io/application-androide-et-iphone-pour-les-coeiffeuses/ | Sur l'appareil. Fonctionne sans réseau une fois ouvert. |
| **Application Android** | Fichier `.apk` dans la page [Releases](https://github.com/nexora25fr-ui/application-androide-et-iphone-pour-les-coeiffeuses/releases) | Sur le téléphone. |
| **iPhone** | Le site web, ajouté à l'écran d'accueil (voir plus bas) | Sur le téléphone. |

Dans les versions « sur l'appareil », l'onglet **Tarifs → Sauvegarde** exporte tout le carnet dans un fichier et permet de le restaurer, par exemple pour changer de téléphone.

## Installer sur le téléphone

- **iPhone** : ouvrir le site web dans Safari, toucher Partager puis « Sur l'écran d'accueil ». L'icône du carnet apparaît et l'application s'ouvre en plein écran.
- **Android, site web** : ouvrir le site dans Chrome, menu ⋮ puis « Installer l'application » (ou « Ajouter à l'écran d'accueil »).
- **Android, application** : sur le téléphone, télécharger le fichier `carnet-du-salon-X.Y.Z.apk` depuis la page Releases, l'ouvrir, puis autoriser l'installation depuis cette source quand Android le demande.

## Synchroniser le dossier du PC

Une seule fois : ouvrir le dossier du PC dans l'Explorateur, cliquer dans la barre d'adresse, taper `powershell` puis Entrée, et coller :

```powershell
irm https://raw.githubusercontent.com/nexora25fr-ui/application-androide-et-iphone-pour-les-coeiffeuses/main/outils/synchro-pc.ps1 | iex
```

Le script (`outils/synchro-pc.ps1`) installe Git s'il manque, relie le dossier à ce dépôt, récupère tout le contenu, puis crée une tâche planifiée Windows qui récupère les nouveautés toutes les 5 minutes. Il n'écrase jamais un fichier qui existe déjà dans le dossier.

## Fonctionnalités

- **Agenda** : la journée avec les heures en grand, la barre d'occupation du fauteuil, les créneaux libres (toucher un créneau libre pour y placer un rendez-vous) et une alerte quand deux rendez-vous se chevauchent.
- **Rendez-vous** : choix des prestations avec calcul automatique de la durée et du prix, encaissement en un geste (carte, espèces, chèque, autre), absence marquée, SMS de rappel prêt à copier.
- **Clientèle** : fiche par client avec téléphone, formule couleur (nuances, oxydant, temps de pose), notes et historique des visites. Une allergie notée sur la fiche est signalée partout.
- **Caisse** : chiffre d'affaires du jour, de la semaine ou du mois, panier moyen, montant restant à encaisser, absences, répartition par moyen de paiement et par prestation.
- **Tarifs** : 11 prestations de départ, avec des prix indicatifs à adapter, le nom du salon et ses horaires.
- **Exemples** : un bouton remplit le carnet avec des clients fictifs (numéros réservés à la fiction, en 06 39 98), que l'on peut retirer ensuite.

## Organisation du dépôt

| Chemin | Rôle |
| --- | --- |
| `app/carnet-salon.html` | **Le code de l'application.** C'est le seul fichier à modifier pour changer l'application ; c'est aussi celui publié sur Claude. |
| `scripts/construire.mjs` | Construit `www/index.html` à partir de `app/carnet-salon.html` (polices embarquées, icônes, mode hors ligne). |
| `www/` | Le site web installable : page, manifeste, service worker, icônes, polices. Ouvrir `www/index.html` sur le PC lance l'application. |
| `android/` | Projet Android (Capacitor), à ouvrir avec Android Studio. |
| `ios/` | Projet iPhone (Capacitor), à ouvrir avec Xcode sur un Mac. |
| `assets/` | Icône source (`icone.svg`) et images d'où sont générées les icônes et écrans de lancement. |
| `.github/workflows/` | Constructions automatiques : site web, APK Android, vérification iPhone. |

## Constructions automatiques (GitHub Actions)

À chaque envoi sur `main` :

- **Site web** : `www/` est publié sur GitHub Pages. Une seule fois, il faut l'activer : *Settings → Pages → Source : GitHub Actions*.
- **Android** : l'APK est construit et téléchargeable dans l'onglet *Actions* (rubrique *Artifacts* du dernier passage).
- **iPhone** : l'application est compilée pour le simulateur, pour vérifier que le projet est sain.

Pour publier une nouvelle version : changer `"version"` dans `package.json` (par exemple `1.0.1`) et envoyer sur `main`. La construction Android crée alors la version `v1.0.1` dans la page Releases, avec l'APK joint. Le numéro de version de l'application Android est lu au même endroit.

## Travailler sur le code

Il faut Node.js 22 ou plus récent.

```bash
npm ci              # installe les dépendances
npm run build       # reconstruit www/ après une modification de app/carnet-salon.html
npm run sync        # reconstruit www/ et le copie dans les projets Android et iOS
npm run android     # ouvre le projet dans Android Studio (Android SDK et JDK 21 requis)
npm run ios         # ouvre le projet dans Xcode (Mac uniquement)
npm run icones      # régénère les icônes et écrans de lancement depuis assets/
```

## Publier dans les boutiques

L'identifiant de l'application est `fr.nexora.carnetsalon` (dans `capacitor.config.json`). Il ne peut plus changer une fois l'application publiée : le modifier avant la première publication si besoin, puis lancer `npx cap sync`.

**Google Play**
1. Ouvrir un compte Google Play Console (frais unique de 25 $).
2. Dans Android Studio : *Build → Generate Signed App Bundle*, créer une clé de signature et **la conserver précieusement** (sans elle, plus de mise à jour possible).
3. Envoyer le fichier `.aab` dans la Play Console, remplir la fiche (description, captures, politique de confidentialité) et soumettre.

**App Store (iPhone)**
1. Ouvrir un compte Apple Developer (99 $ par an).
2. Sur un Mac avec Xcode : `npm ci && npm run ios`, choisir l'équipe dans *Signing & Capabilities*.
3. *Product → Archive*, puis envoyer vers App Store Connect ; tester avec TestFlight, puis soumettre.

## Où sont les données

- **Version Claude** : dans la base de données de l'application, en ligne (collections `clients`, `rdv`, `services`, `settings`). Seuls la propriétaire et les Éditeurs peuvent les lire ou les modifier.
- **Site web et applications** : uniquement sur l'appareil (stockage local ; dans l'application native, aussi dans un fichier de l'application). Rien n'est envoyé sur Internet. D'où l'intérêt de la sauvegarde régulière.
- Le dépôt est public : il contient le code, jamais de données de clients.
