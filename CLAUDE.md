# Consignes de travail (NEXORA Coiffure)

- Répondre en français, simplement : le propriétaire est commerçant, chaque choix vise à gagner de l'argent (zone franc CFA, Afrique, international).
- Enchaîner les étapes sans attendre d'accord, sauf pour ce qui coûte de l'argent, publie des informations personnelles ou ne peut pas être annulé.
- Chaque modification est enregistrée et envoyée sur `main` (GitHub) ; le PC (`C:\NEXORA COIFFURES`) se synchronise tout seul depuis GitHub.

## Page de démonstration sur claude.ai : une seule version à la fois

- La page de démonstration publiée depuis `app/carnet-salon.html` est : https://claude.ai/artifact/XHfuh1Q7vgH4tCtf2Avuzp
- Pour la mettre à jour, publier sur **ce même lien** (paramètre `url` de l'outil Artifact, après l'avoir lu si la conversation ne l'a pas encore publié) : la nouvelle version remplace l'ancienne.
- Ne jamais laisser deux pages « NEXORA Coiffure » : si une nouvelle page est créée (nouveau lien), supprimer aussitôt l'ancienne et noter ici le nouveau lien.

## Applications publiées

- Clientes, salons, vendeurs : https://nexora-carnet-salon.onrender.com, qui renvoie vers `/app/` (lien à partager : `/telecharger` ; Android direct : `/android`). Ne jamais remettre l'application installable à la racine : son périmètre engloberait `/admin/` et Chrome confondrait les deux applications.
- Administration (propriétaire seulement) : **NEXORA Admin**, https://nexora-carnet-salon.onrender.com/admin/ (clé `NEXORA_ADMIN_TOKEN` du service Render `nexora-carnet-salon` ; ne jamais l'écrire ni la demander dans une conversation).
- Base de données (partagée par nexora-carnet-salon et nexora-store) : **Neon**, projet `nexora-coiffure` (AWS US West 2, offre gratuite sans expiration), depuis le 30/12/2026. L'adresse est seulement dans `DATABASE_URL` des deux services Render : ne jamais l'écrire ni la demander dans une conversation.
