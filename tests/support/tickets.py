"""Tickets signés par une clé de test, créée à chaque lancement."""

from __future__ import annotations

import secrets
import time
from pathlib import Path
from typing import Any

import jwt
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from aiematour.server.reseau.tickets import VerificateurTickets

KID = "test"
INSTANCE = "maison"
CLE = Ed25519PrivateKey.generate()


def ticket(pseudo: str | None = "Alice", **champs: Any) -> str:
    """Ticket de compte, ou d'invité si ``pseudo`` vaut ``None``.

    ``champs`` remplace des valeurs ; une valeur ``None`` retire le champ.
    """
    maintenant = int(time.time())
    contenu = {
        "iss": "aiematour-joueurs",
        "aud": INSTANCE,
        "sub": secrets.token_hex(16),
        "type": "invite" if pseudo is None else "compte",
        "pseudo": pseudo,
        "iat": maintenant,
        "exp": maintenant + 120,
        "jti": secrets.token_hex(16),
        **champs,
    }
    return jwt.encode(
        {nom: valeur for nom, valeur in contenu.items() if valeur is not None},
        CLE,
        algorithm="EdDSA",
        headers={"kid": KID},
    )


def verificateur(**options: Any) -> VerificateurTickets:
    return VerificateurTickets(INSTANCE, {KID: CLE.public_key()}, **options)


def ecrire_cle_publique(dossier: Path) -> None:
    pem = CLE.public_key().public_bytes(
        serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo
    )
    (dossier / f"{KID}.pem").write_bytes(pem)


def payload_connexion(pseudo: str | None, jeton: str | None = None) -> dict[str, str]:
    """``connexion`` d'arrivée (ticket neuf) ou de reprise (``jeton``)."""
    if jeton is not None:
        return {"jeton_reprise": jeton}
    return {"ticket": ticket(pseudo)}
