# Carnet du salon

Application pour coiffeuses, sur iPhone, Android et ordinateur : agenda, fiches clients, caisse et tarifs du salon, **et un réseau qui relie les salons, les vendeurs de mèches et de produits, et les clientes**. Montants et moyens de paiement selon le pays (franc CFA, Orange Money, Wave, MTN MoMo… ou euro, carte, chèque).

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

## Le réseau

Au premier lancement (site web et applications Android et iPhone), l'application demande qui l'utilise :

| Profil | Ce qu'il fait |
| --- | --- |
| **Salon / coiffeuse** | Le carnet (agenda, clientèle, caisse, tarifs), plus l'onglet **Réseau** : annuaire des fournisseurs, recherche de mèches et de produits (« X-pression 1B »…) avec contact WhatsApp prérempli, vitrine du salon pour les clientes, demandes de rendez-vous à accepter (elles arrivent alors dans l'agenda). |
| **Vendeur de mèches ou de produits** | Fiche de la boutique (quartier, WhatsApp, livraison), catalogue avec photos, couleurs, longueurs et prix. La boutique n'apparaît dans l'annuaire qu'avec un **abonnement actif**. |
| **Cliente** | Trouver un salon (ville, quartier, coiffure), voir ses prix, demander un rendez-vous et suivre la réponse ; chercher où acheter ses mèches. |

**Abonnement des vendeurs** : le vendeur paie hors de l'application (Mobile Money, virement…), puis l'administration active sa boutique pour 1 mois, 3 mois ou 1 an. Le texte montré aux vendeurs (tarif, numéro où payer) se modifie dans l'administration. L'administration s'ouvre depuis *Réseau* (salon) ou *Compte* (vendeur, cliente) → *Administration du réseau*, avec le jeton `NEXORA_ADMIN_TOKEN` du service Render.

Dans la version Claude, le réseau n'apparaît pas : cette version garde ses propres données en ligne.

## Gagner de l'argent avec le réseau

| Source de revenus | Comment |
| --- | --- |
| **Abonnement des vendeurs** | Sans abonnement actif, une boutique n'apparaît ni dans l'annuaire ni dans les recherches. Offres par défaut : 1 mois 5 000 F CFA, 3 mois 13 500 F CFA (10 % d'économie), 1 an 48 000 F CFA (20 % d'économie), modifiables. |
| **Mise à la une** | 10 000 F CFA par mois par défaut : la boutique passe en tête de l'annuaire et des recherches, avec l'étiquette « À la une ». |

Le parcours de vente :
1. Le vendeur voit les offres dans **sa** monnaie (5 000 F CFA à Abidjan ou Douala, 7,70 € à Paris…) et touche **Payer** : WhatsApp s'ouvre vers le numéro de l'administration avec le message déjà rédigé (offre, boutique, montant).
2. Il paie par Mobile Money, Wave, virement… selon le texte d'abonnement que vous rédigez.
3. Dans l'administration, **Paiement reçu** : offre, montant, moyen et référence de la transaction. L'abonnement (ou la mise à la une) est prolongé à partir de sa fin en cours, et le paiement compte dans les revenus.
4. L'administration affiche les **revenus du mois en F CFA** (abonnements, mise à la une, montants reçus dans d'autres monnaies), mois par mois. **Essai gratuit 1 mois** pour lancer une nouvelle boutique.

Les prix, le numéro WhatsApp de l'administration et le texte d'abonnement se modifient dans l'administration.

## Monnaies et conversions

- Chaque salon, boutique et cliente a la monnaie de son pays (42 pays, `donnees/pays.json`).
- **Franc CFA : parité fixe**, 1 € = 655,957 F CFA, pour l'Afrique de l'Ouest (XOF) comme pour l'Afrique centrale (XAF) : 1 F CFA de l'un vaut 1 F CFA de l'autre. Même chose pour le franc comorien et l'escudo cap-verdien. Ces taux sont exacts et ne changent jamais.
- Les autres monnaies (dollar, naira, cedi, dirham, livre…) sont mises à jour chaque jour par le serveur (open.er-api.com, gratuit). Si cette source ne répond pas : derniers taux connus, sinon taux de référence intégrés (`donnees/taux.json`, approximatifs). L'administration peut corriger un taux.
- Dans l'annuaire, chaque prix est affiché dans la monnaie du vendeur, suivi de sa conversion dans celle de l'acheteur (« 1 500 F CFA ≈ 2,29 € »). Recherche dans **son pays** ou dans **tous les pays** ; les vendeurs peuvent indiquer qu'ils envoient à l'international.
- Les prix des offres sont fixés en F CFA et convertis pour chaque pays, arrondis au-dessus (jamais vendus en dessous du prix en F CFA).

## Mettre le réseau en ligne (Render)

Le serveur (`serveur/`, FastAPI + PostgreSQL) se déploie comme `nexora-store`.

1. Dans Render : **New → Blueprint**, choisir ce dépôt (si Render ne le voit pas, lui donner accès au dépôt dans GitHub). Le fichier `render.yaml` crée le service `nexora-carnet-salon`.
2. Quand Render demande `DATABASE_URL`, coller l'**Internal Database URL** d'une base PostgreSQL Render. Celle de `nexora-store` convient : toutes les tables du carnet commencent par `carnet_`. Ne jamais mettre cette adresse dans GitHub.
3. Après le déploiement, vérifier https://nexora-carnet-salon.onrender.com/health (réponse `{"statut":"ok"}`) puis `/ready` (connexion à la base).
4. Récupérer le jeton d'administration : service → *Environment* → `NEXORA_ADMIN_TOKEN`.
5. Si Render a donné une autre adresse que `nexora-carnet-salon.onrender.com`, la mettre dans `config.json`, puis `npm run build` et envoyer : le site, l'APK et l'iPhone utiliseront la nouvelle adresse.

À savoir sur l'offre gratuite de Render :
- le service s'endort après une quinzaine de minutes sans visite ; le premier appel suivant peut prendre jusqu'à une minute ;
- la base PostgreSQL gratuite a une durée de vie limitée (vérifier la date d'expiration dans le tableau de bord Render). Avant d'y mettre de vrais vendeurs et de vraies clientes, passer la base en offre payante.

### API (résumé)

| Méthode et chemin | Qui | Rôle |
| --- | --- | --- |
| `POST /api/comptes/inscription`, `POST /api/comptes/connexion` | tous | Créer un compte, se connecter (téléphone + mot de passe) |
| `GET /api/boutiques`, `GET /api/boutiques/{id}`, `GET /api/articles` | public | Annuaire et recherche (boutiques à abonnement actif seulement) |
| `PUT /api/ma-boutique`, `POST/PUT/DELETE /api/ma-boutique/articles` | vendeur | Fiche et catalogue |
| `GET /api/salons`, `PUT /api/mon-salon` | public / salon | Vitrines des salons |
| `POST /api/salons/{id}/demandes`, `GET /api/mes-demandes` | cliente | Demandes de rendez-vous |
| `GET /api/mon-salon/demandes`, `POST /api/mon-salon/demandes/{id}` | salon | Accepter ou refuser |
| `GET /api/devises`, `GET /api/abonnements?pays=` | public | Taux de change ; offres dans la monnaie d'un pays |
| `POST /api/admin/boutiques/{id}/paiements`, `GET /api/admin/paiements?mois=` | administration | Enregistrer un paiement (prolonge l'abonnement ou la mise à la une) ; revenus du mois |
| `/api/admin/…` | administration | Boutiques, modération, chiffres, prix des offres, taux, texte d'abonnement |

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
| `.github/workflows/` | Constructions automatiques : site web, APK Android, vérification iPhone, tests du serveur. |
| `serveur/` | Serveur du réseau (FastAPI, PostgreSQL sur Render, SQLite en local) et ses tests (`cd serveur && python -m pytest`). |
| `donnees/pays.json` | Pays, monnaies, indicatifs et moyens de paiement : source unique, lue par le serveur et recopiée dans l'application à chaque `npm run build`. |
| `config.json` | Adresse du serveur du réseau utilisée par le site et les applications. |
| `render.yaml` | Déploiement du serveur sur Render. |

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
- **Site web et applications** : le carnet du salon (agenda, clientèle, caisse) reste sur l'appareil (stockage local ; dans l'application native, aussi dans un fichier de l'application). D'où l'intérêt de la sauvegarde régulière.
- **Réseau** : comptes, boutiques, catalogues, vitrines et demandes de rendez-vous sont sur le serveur Render. Les mots de passe y sont protégés (scrypt) et jamais stockés en clair.
- Le dépôt est public : il contient le code, jamais de données de clients.
