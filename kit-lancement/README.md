# Kit de lancement : NEXORA Coiffure

Tout ce qu'il faut pour aller chercher les premiers vendeurs, salons et clientes.

| Fichier | À quoi il sert |
|---|---|
| `affiche-salons.pdf` / `.png` | Affiche A4 pour les salons : à imprimer et laisser au salon, ou à envoyer |
| `affiche-vendeurs.pdf` / `.png` | Affiche A4 pour les vendeurs de mèches et de produits |
| `visuel-whatsapp.png` | Visuel carré 1080 × 1080 pour statut WhatsApp, Facebook, Instagram |
| `qr-telecharger.png` | QR code du lien de téléchargement https://nexora-carnet-salon.onrender.com/telecharger (Android et ordinateur ; iPhone bientôt) |
| `depliant/NEXORA-Coiffure-depliant-A4-imprimeur.pdf` | Dépliant A4 3 volets recto-verso (pli roulé) à remettre à l'imprimeur, avec fond perdu ; fiche technique dans `depliant/LISEZ-MOI-imprimeur.md`, aperçus PNG à côté. Source : `source/depliant/` (`node source/depliant/rendre.cjs` pour le refaire) |
| `video/NEXORA-Coiffure-pub.mp4` | Vidéo publicitaire verticale de 40 s (1080 × 1920, MP4) pour statut WhatsApp, TikTok, Reels, Facebook : agenda, rappels WhatsApp, acompte, mèches, chiffres des vendeurs, puis lien et QR code. Muette (bande son silencieuse) : ajoutez une musique avec CapCut ou InShot si vous voulez |
| `messages-whatsapp.md` | Messages prêts à copier : premier contact, relance, après l'inscription |
| `argumentaire.md` | Chiffres, pitch en 30 secondes, réponses aux objections |
| `recrutement-testeurs.md` | Recruter les 12 testeurs exigés par Google Play (14 jours) : messages de recrutement, lien du test, rappel, remerciement, tableau de suivi |
| `source/` | Fichiers de fabrication (HTML, captures, QR code) |

Le QR code des affiches ouvre **https://nexora-carnet-salon.onrender.com** (vérifié).
Les noms affichés dans les captures d'écran (Awa Koné, « Mèches de Dantokpa »…) sont
des exemples fictifs.

## ⚠️ Avant d'imprimer en quantité

1. **Activer CinetPay** (compte marchand + clés dans Render, voir le README principal).
   Tant que ce n'est pas fait, l'application ne peut pas encaisser : acomptes et
   commandes repassent au contact WhatsApp, et les affiches promettent un paiement
   dans l'application. C'est aussi ce qui déclenche vos commissions.
2. **Pages légales** : l'identité de NEXORA (entreprise individuelle, siège à Tokan,
   Abomey-Calavi, RCCM, IFU, contact WhatsApp) y figure. Les faire relire par un juriste.
3. **Faire un essai complet vous-même** : une commande de 100 F CFA payée par Mobile Money,
   puis un versement au vendeur.

## Plan de lancement conseillé (une ville, 4 semaines)

**Semaine 1 – Les vendeurs d'abord.** Un salon s'inscrit plus volontiers s'il trouve déjà
des mèches dans l'application. Objectif : 15 à 20 boutiques avec photos et prix, au même
marché (à Cotonou : Dantokpa). Aidez-les à remplir le catalogue sur place.

**Semaine 2 – Les salons autour.** Visitez les salons des quartiers proches du marché, avec
l'affiche salons. Installez l'application avec la gérante et publiez sa vitrine ensemble.
Objectif : 30 à 50 salons.

**Semaine 3 – Les clientes, par les salons.** Donnez à chaque salon le message « Clientes »
(`messages-whatsapp.md`, partie 3) pour son statut WhatsApp. Laissez une affiche au salon.

**Semaine 4 – Mesurer et relancer.** Dans l'onglet Administration de l'application :
nombre d'inscrits, commandes, revenus du mois. Relancez ceux qui se sont inscrits sans
rien publier.

## Vos engagements pour que ça marche

- **Verser les vendeurs et les salons rapidement et régulièrement** (par exemple deux fois
  par semaine) depuis l'onglet Administration. La confiance se gagne sur les premiers
  versements : un retard se raconte vite au marché.
- Répondre aux litiges sous 48 h.
- Ne jamais demander leur mot de passe aux utilisateurs.

## Impression

- Affiches : PDF A4 couleur, papier 135 g ou plus, ou plastifiées pour les salons
  (humidité, produits).
- Pour une autre ville ou d'autres textes : modifiez les fichiers de `source/` et
  demandez-moi de régénérer les PDF.

## Refaire la vidéo

Dans `source/video/` : `captures.cjs` lance un serveur local sur une base jetable, crée des données de démonstration (`donnees.py`) et photographie les écrans ; `montage.html` compose chaque image ; `rendre.cjs` fabrique le MP4 (Playwright et ffmpeg nécessaires). Demandez-moi de la refaire après un changement de l'application.
