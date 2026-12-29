# NEXORA Coiffure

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

**Installation depuis Chrome** : NEXORA Coiffure vit dans `/app/` (l'adresse principale y renvoie) et NEXORA Admin dans `/admin/` : deux espaces séparés, donc deux applications distinctes sur le téléphone. `www/index.html` reste l'application complète pour l'APK et le fichier ouvert sur le PC.

**Application NEXORA Admin : https://nexora-carnet-salon.onrender.com/admin/** : application à part, réservée au propriétaire, avec ses onglets Accueil (revenus, options demandées, mots de passe oubliés, versements, litiges), Comptes (tous les comptes inscrits : rôle, statut, inscription, dernière activité, appareils connectés ; bloquer ou réactiver), Boutiques (validation) et Réglages (commissions, prix, taux). L'application publique n'a plus de lien vers l'administration. : application à part (icône « ADMIN » sur fond sombre), à installer depuis le navigateur, qui s'ouvre directement sur l'administration (page `www/admin/`, fabriquée par `scripts/construire.mjs` à partir de la même appli). Autre accès : https://nexora-carnet-salon.onrender.com/?admin (coller la valeur `NEXORA_ADMIN_TOKEN` du service Render `nexora-carnet-salon`). Aussi en bas de l'onglet Réseau (salon) ou Compte.

**Lien à partager : https://nexora-carnet-salon.onrender.com/telecharger** (page `www/telecharger/`). Elle reconnaît le téléphone : sur Android, bouton de téléchargement de la dernière version (`releases/latest/download/nexora-coiffure.apk`, publié à chaque version sous ce nom fixe en plus du nom avec numéro) ; sur iPhone, ajout à l'écran d'accueil ; sur ordinateur, QR code. Dans l'appli, le bouton « Inviter des amis » (Compte, ou Réseau pour un salon) envoie ce lien.

- **iPhone** : ouvrir le site web dans Safari, toucher Partager puis « Sur l'écran d'accueil ». L'icône du carnet apparaît et l'application s'ouvre en plein écran.
- **Android, site web** : ouvrir le site dans Chrome, menu ⋮ puis « Installer l'application » (ou « Ajouter à l'écran d'accueil »).
- **Android, application** : sur le téléphone, télécharger le fichier `nexora-coiffure-X.Y.Z.apk` depuis la page Releases, l'ouvrir, puis autoriser l'installation depuis cette source quand Android le demande.

## Le réseau

Au premier lancement (site web et applications Android et iPhone), l'application demande qui l'utilise :

| Profil | Ce qu'il fait |
| --- | --- |
| **Salon / coiffeuse** | Le carnet (agenda, clientèle, caisse, tarifs), plus l'onglet **Réseau** : annuaire des fournisseurs, recherche de mèches et de produits (« X-pression 1B »…) avec contact WhatsApp prérempli, vitrine du salon pour les clientes, demandes de rendez-vous à accepter (elles arrivent alors dans l'agenda). |
| **Vendeur de mèches ou de produits** | Fiche de la boutique (quartier, WhatsApp, livraison), catalogue avec photos, couleurs, longueurs et prix, ventes payées dans l'application. Inscription gratuite ; la boutique apparaît dans l'annuaire après validation par l'administration. |
| **Cliente** | Trouver un salon (ville, quartier, coiffure), voir ses prix, demander un rendez-vous et suivre la réponse ; chercher où acheter ses mèches. |

L'administration (validation des boutiques, versements, litiges, commissions, prix, taux de change) s'ouvre depuis *Réseau* (salon) ou *Compte* (vendeur, cliente) → *Administration du réseau*, avec le jeton `NEXORA_ADMIN_TOKEN` du service Render.

Dans la version Claude, le réseau n'apparaît pas : cette version garde ses propres données en ligne.

## Gagner de l'argent avec le réseau

**Inscription gratuite pour tout le monde** (salons, vendeurs, clientes). Le réseau gagne quand ses membres gagnent :

| Source | Qui paie | Par défaut (modifiable dans l'administration) |
| --- | --- | --- |
| Commission sur les ventes de mèches et de produits | le vendeur, retenue automatiquement | 8 % |
| Commission sur les acomptes de réservation | le salon, retenue automatiquement | 8 %, 5 % pour un Salon Pro |
| Salon Pro | le salon | 3 000 F CFA/mois, 8 000 F CFA/3 mois, 30 000 F CFA/an ; 1 mois offert à l'inscription |
| À la une (boutique) | le vendeur | 10 000 F CFA/mois |
| À la une (salon) | le salon | 5 000 F CFA/mois |

### Ventes avec argent protégé
1. L'acheteur (salon, cliente) touche **Commander** sur un article et paie dans l'application (Mobile Money ou carte, par CinetPay).
2. Le paiement est **vérifié auprès de CinetPay** (montant, monnaie) avant d'être accepté. Le vendeur voit alors la commande et le numéro de l'acheteur ; l'acheteur voit le WhatsApp du vendeur. Avant le paiement, ces numéros sont masqués : les ventes ne se font pas en dehors de l'application.
3. Le vendeur marque la commande expédiée (ou prête) ; l'acheteur confirme la réception (d'office 7 jours après l'expédition).
4. L'administration voit **À verser** : le montant net (total moins la commission) et le numéro Mobile Money du vendeur. Après l'envoi, **Versement fait** solde les commandes.
5. Un problème signalé avant la réception bloque le versement : l'administration donne raison au vendeur (il est payé) ou annule la vente (rembourser l'acheteur).

### Acompte de réservation (contre les rendez-vous non honorés)
- Le salon choisit dans sa vitrine : pas d'acompte, 20 %, 30 % (proposé) ou 50 %, pour les prestations à partir de 5 000 F CFA.
- La cliente demande un rendez-vous ; le salon accepte ; la cliente paie l'acompte dans l'application, ce qui confirme le rendez-vous.
- Si la cliente ne vient pas, l'acompte reste au salon. Si le salon annule, la cliente est remboursée (l'administration le voit dans **À verser**).
- L'acompte est versé au salon une fois la date passée, commission déduite.

### Salon Pro
Carnet sauvegardé en ligne automatiquement et récupérable sur un autre téléphone, vitrine affichée en premier avec le badge Pro, jusqu'à 12 photos de coiffures sur la vitrine (3 en version gratuite ; à la fin de Salon Pro, les photos en trop sont masquées, pas effacées), commission sur les acomptes réduite. Payé dans l'application par périodes (pas de prélèvement automatique).

### Monnaies encaissables
CinetPay encaisse en F CFA (XOF, XAF), franc guinéen, franc congolais et dollar. Pour les boutiques et salons d'autres pays (euro, naira…), le contact WhatsApp reste visible et la vente se fait en direct, sans commission, tant qu'un autre service de paiement n'est pas ajouté.

## Pages légales et suppression de compte

- `www/legal/conditions.html` (conditions d'utilisation), `www/legal/vente.html` (conditions de vente et de paiement : commission, argent protégé, acomptes, options) et `www/legal/confidentialite.html` (politique de confidentialité), en ligne sur https://nexora-carnet-salon.onrender.com/legal/conditions.html. Liens dans l'application (accueil, inscription, commande, acompte, Compte, Réseau) et sur Nexora Store.
- Elles décrivent le fonctionnement réel de l'application et les taux par défaut. Éditeur : NEXORA, entreprise individuelle de Christophe G. Kanontin, Tokan, Abomey-Calavi (Bénin), RCCM RB/ABC/25 A 129410, IFU 0202214085796, contact WhatsApp. Elles sont générées par `outils/pages_legales.py` (lancer `python3 outils/pages_legales.py` depuis la racine du dépôt après une modification). À faire relire par un juriste avant le lancement commercial : version imprimable pour le conseil juridique dans `documents/NEXORA-Coiffure-pages-legales.pdf` (page de garde, points soumis à son avis, les trois textes ; refaite par `python3 outils/pdf_pages_legales.py` puis tirage A4).
- **Supprimer mon compte** (Compte, ou Réseau pour un salon), exigé par Google Play : le compte est anonymisé, la boutique et son catalogue effacés, la vitrine retirée, la sauvegarde en ligne supprimée. Refusé tant qu'une commande, une vente ou un acompte est en cours. API : `POST /api/comptes/moi/suppression` (mot de passe requis).

## Kit de lancement commercial

Dossier `kit-lancement/` : affiches A4 pour les salons et pour les vendeurs (PDF et PNG, avec QR code vers l'application), visuel carré pour WhatsApp et Facebook, messages prêts à envoyer, argumentaire avec les réponses aux objections et plan de lancement sur 4 semaines. À lire d'abord : `kit-lancement/README.md` (activer CinetPay avant d'imprimer en quantité).

## Ouvrir le paiement en ligne (CinetPay)

1. Ouvrir un **compte marchand CinetPay** au nom de l'entreprise (pièces demandées par CinetPay).
2. Dans le tableau de bord CinetPay, relever l'**APIKEY** et le **SITE_ID**.
3. Dans Render, service `nexora-carnet-salon` → *Environment* : renseigner `CINETPAY_APIKEY` et `CINETPAY_SITE_ID` (jamais dans GitHub), puis redéployer. Facultatif : `CINETPAY_CANAUX` (`ALL` par défaut, ou `MOBILE_MONEY`).
4. Faire un **premier achat réel de petit montant** (un article à 100 F CFA) et vérifier : la commande passe « Payée », le vendeur la voit, l'administration l'affiche dans les revenus. L'intégration a été écrite d'après l'API CinetPay v2 et testée avec des réponses simulées : ce premier essai réel est indispensable.
5. Avant le lancement : faire valider par CinetPay et par votre comptable le fait d'encaisser pour le compte des vendeurs et des salons puis de leur reverser (règles BCEAO/BEAC).

**Mode démonstration** : `PAIEMENT_DEMO=1` (seulement sans clés CinetPay) permet d'essayer tout le parcours avec de faux paiements, signalés partout « Démonstration ». Rien n'est encaissé, rien n'est compté dans les revenus ni versé. Ne jamais le laisser actif avec de vrais utilisateurs.

## Monnaies et conversions

- Chaque salon, boutique et cliente a la monnaie de son pays (42 pays, `donnees/pays.json`).
- **Franc CFA : parité fixe**, 1 € = 655,957 F CFA, pour l'Afrique de l'Ouest (XOF) comme pour l'Afrique centrale (XAF) : 1 F CFA de l'un vaut 1 F CFA de l'autre. Même chose pour le franc comorien et l'escudo cap-verdien. Ces taux sont exacts et ne changent jamais.
- Les autres monnaies (dollar, naira, cedi, dirham, livre…) sont mises à jour chaque jour par le serveur (open.er-api.com, gratuit). Si cette source ne répond pas : derniers taux connus, sinon taux de référence intégrés (`donnees/taux.json`, approximatifs). L'administration peut corriger un taux.
- Dans l'annuaire, chaque prix est affiché dans la monnaie du vendeur, suivi de sa conversion dans celle de l'acheteur (« 1 500 F CFA ≈ 2,29 € »). Recherche dans **son pays** ou dans **tous les pays** ; les vendeurs peuvent indiquer qu'ils envoient à l'international.
- Les prix des offres sont fixés en F CFA et convertis pour chaque pays, arrondis au-dessus (jamais vendus en dessous du prix en F CFA).

## Mettre le réseau en ligne (Render)

Le serveur (`serveur/`, FastAPI + PostgreSQL) se déploie comme `nexora-store`. Pour encaisser dans l'application, voir aussi « Ouvrir le paiement en ligne ».

1. Dans Render : **New → Blueprint**, choisir ce dépôt (si Render ne le voit pas, lui donner accès au dépôt dans GitHub). Le fichier `render.yaml` crée le service `nexora-carnet-salon`.
2. Quand Render demande `DATABASE_URL`, coller l'adresse de la base **Neon** (projet `nexora-coiffure`, bouton *Connect* → *Copy*), la même que celle de `nexora-store` : toutes les tables du carnet commencent par `carnet_`. L'adresse « pooled » (avec `-pooler`) convient. Ne jamais mettre cette adresse dans un fichier du dépôt.

   > Depuis le 30/12/2026, la base est chez Neon (offre gratuite, sans date d'expiration) : l'ancienne base gratuite Render `nexora-carnet-db` expirait le 31/12/2026. Le déménagement s'est fait avec le flux GitHub « Déménager la base vers Neon » (`outils/demenager_base.sh`), puis « Vérifier les bases (connexions) ».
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
| `GET /api/boutiques`, `GET /api/boutiques/{id}`, `GET /api/articles` | public | Annuaire et recherche (boutiques validées seulement ; WhatsApp masqué quand le paiement en ligne est ouvert) |
| `PUT /api/ma-boutique`, `POST/PUT/DELETE /api/ma-boutique/articles` | vendeur | Fiche et catalogue |
| `GET /api/salons`, `PUT /api/mon-salon` | public / salon | Vitrines des salons |
| `POST /api/salons/{id}/demandes`, `GET /api/mes-demandes` | cliente | Demandes de rendez-vous |
| `GET /api/mon-salon/demandes`, `POST /api/mon-salon/demandes/{id}` | salon | Accepter ou refuser |
| `GET /api/devises`, `GET /api/offres?pays=` | public | Taux de change ; commissions et options dans la monnaie d'un pays |
| `POST /api/commandes`, `GET /api/mes-commandes`, `POST /api/mes-commandes/{id}/recue` | acheteur | Commander et payer, suivre, confirmer la réception |
| `GET /api/ma-boutique/commandes`, `POST …/{id}/expediee` | vendeur | Ventes payées, expédition |
| `POST /api/mes-demandes/{id}/acompte`, `POST /api/options`, `PUT/GET /api/mon-carnet` | cliente / salon / vendeur | Payer un acompte, une option (Pro, à la une) ; sauvegarde en ligne (Pro) |
| `GET /api/paiements/{référence}`, `/api/paiements/notification`, `/paiement/retour` | CinetPay, application | Suivi et confirmation des paiements |
| `GET /api/admin/revenus`, `GET/POST /api/admin/versements`, `POST /api/admin/paiements-manuels` | administration | Revenus du mois, versements et litiges, option payée hors application |
| `/api/admin/…` | administration | Boutiques, modération, chiffres, commissions et prix, taux, texte aux vendeurs |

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
- **Rappels** : chaque jour, une carte « Rappels pour demain » dans l'agenda ; pour chaque cliente, le message est prêt, envoyé par WhatsApp (ou SMS) en un geste, et la cliente est marquée « prévenue ». Sur Android et iPhone, une alerte optionnelle à 18 h la veille (notifications locales, calculées sur le téléphone). Côté cliente : prochain rendez-vous mis en avant, alerte la veille et 2 h avant dans l'application installée, fichier agenda (.ics) dans le navigateur.
- **Comptes** : œil pour afficher le mot de passe ; « Un compte existe déjà » propose « Me connecter avec ce numéro » ; **mot de passe oublié** sans e-mail ni SMS : la demande arrive dans NEXORA Admin, qui vérifie la personne puis envoie par WhatsApp un code à 6 chiffres (24 h, usage unique, 5 essais) ; « Changer mon mot de passe » (Compte, ou Réseau pour un salon), qui déconnecte les autres téléphones.
- **Maquilleuses** : profil « Un salon, une coiffeuse ou une maquilleuse », catégorie de prestations « Maquillage & beauté » avec le bouton « + Prestations maquillage » (prix indicatifs à adapter), case « Je me déplace à domicile » sur la vitrine (affichée aux clientes), catégorie de produits « Maquillage » pour les vendeuses.
- **Galerie du salon** : photos des coiffures réalisées sur la vitrine (réduites à 900 px dans le téléphone avant l'envoi), photo de couverture dans la liste des salons, affichage en grand pour les clientes.
- **Vos chiffres** : pour un vendeur, visites de la boutique, apparitions dans les recherches, commandes, chiffre d'affaires, montant net, meilleures ventes ; pour un salon, visites de la vitrine, demandes et acomptes. Sur 7 jours, 30 jours ou 3 mois, avec les visites jour par jour et des conseils (photos, « À la une »). Les compteurs sont anonymes (`serveur/app/stats.py`, `serveur/app/tableau.py`).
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
