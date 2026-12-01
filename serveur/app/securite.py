"""Primitives de sécurité, sans dépendance externe (bibliothèque standard Python).

- Hachage des mots de passe avec `scrypt` (fonction de dérivation lente, résistante
  au matériel dédié), sel aléatoire par utilisateur, vérification en temps constant.
- Jetons de session opaques : on ne stocke que l'empreinte SHA-256 du jeton, jamais
  le jeton lui-même (comme pour un mot de passe).

Aucune de ces valeurs n'est journalisée.
"""
import hashlib
import hmac
import secrets

# Paramètres scrypt (coût CPU/mémoire). n doit être une puissance de 2.
_SCRYPT_N = 16384
_SCRYPT_R = 8
_SCRYPT_P = 1
_DKLEN = 32


def hash_password(password: str) -> str:
    """Retourne une empreinte autoportante : scrypt$n$r$p$sel_hex$empreinte_hex."""
    salt = secrets.token_bytes(16)
    dk = hashlib.scrypt(
        password.encode("utf-8"), salt=salt, n=_SCRYPT_N, r=_SCRYPT_R, p=_SCRYPT_P, dklen=_DKLEN
    )
    return "scrypt$%d$%d$%d$%s$%s" % (_SCRYPT_N, _SCRYPT_R, _SCRYPT_P, salt.hex(), dk.hex())


def verify_password(password: str, stored: str) -> bool:
    """Vérifie un mot de passe contre une empreinte produite par `hash_password`."""
    try:
        algo, n, r, p, salt_hex, hash_hex = stored.split("$")
        if algo != "scrypt":
            return False
        expected = bytes.fromhex(hash_hex)
        dk = hashlib.scrypt(
            password.encode("utf-8"),
            salt=bytes.fromhex(salt_hex),
            n=int(n),
            r=int(r),
            p=int(p),
            dklen=len(expected),
        )
        return hmac.compare_digest(dk, expected)
    except (ValueError, TypeError):
        return False


def new_session_token() -> str:
    """Jeton de session aléatoire (à donner une seule fois au client)."""
    return secrets.token_urlsafe(32)


def token_fingerprint(token: str) -> str:
    """Empreinte SHA-256 d'un jeton : c'est la seule forme stockée en base."""
    return hashlib.sha256(token.encode("utf-8")).hexdigest()
