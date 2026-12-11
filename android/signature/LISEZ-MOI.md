# Signature fixe de l'application Android

- `nexora-release.p12.enc` : la clé de signature de NEXORA Coiffure, **chiffrée** (AES-256, openssl, pbkdf2 300 000 itérations).
  Seul le **mot de passe** permet de l'ouvrir : il est rangé dans le secret GitHub `ANDROID_SIGNING_PASSWORD`
  (Settings → Secrets and variables → Actions) et chez le propriétaire. Ne jamais l'écrire dans le dépôt ni dans une conversation.
- `empreinte-sha256.txt` : l'empreinte du certificat ; la fabrication vérifie que chaque APK la porte.
- Clé RSA 4096, alias `nexora`, valable 32 ans. Avec la même clé, chaque nouvelle version s'installe **par-dessus**
  l'ancienne, sans désinstaller ni perdre de données. Elle servira aussi de clé d'envoi pour Google Play.

Si la clé ou son mot de passe sont perdus, les téléphones devront désinstaller l'application une fois de plus :
garder le mot de passe en lieu sûr (papier rangé, gestionnaire de mots de passe).

Déchiffrer à la main (rarement utile) :
`openssl enc -d -aes-256-cbc -pbkdf2 -iter 300000 -in nexora-release.p12.enc -out nexora.p12 -pass pass:MOT_DE_PASSE`
