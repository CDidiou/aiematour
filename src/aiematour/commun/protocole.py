"""Codec JSON du protocole réseau AieMaTour V1.0.

Le codec est indépendant de Pygame, du moteur et du transport réseau.
Il contrôle la taille, la syntaxe JSON et délègue la validation de
l'enveloppe et des payloads aux modèles de ``commun.messages``.

Règles (docs/serveur/decisions_server_v2.0.md) :

- V1.0 exclusivement : aucun message historique (sans ``version_protocole`` /
  ``payload``) n'est accepté ;
- la direction (``"client"`` ou ``"serveur"``) est obligatoire pour encoder
  et pour décoder, afin que le ``seq`` et les types autorisés soient
  toujours contrôlés ;
- aucune validation métier ici.
"""

from __future__ import annotations

import json
from typing import Any, Literal

from aiematour.commun.messages import (
    VERSION_PROTOCOLE,
    MessageInvalide,
    valider_message,
)

TAILLE_MAX_MESSAGE = 4096

Direction = Literal["client", "serveur"]


class ErreurProtocole(ValueError):
    """Erreur de décodage, d'encodage ou de validation d'un message réseau."""


def _refuser_constante_json(nom: str) -> Any:
    raise ErreurProtocole(f"Constante JSON non autorisée : {nom}")


def _verifier_direction(direction: Any) -> None:
    if direction not in ("client", "serveur"):
        raise ValueError("direction doit valoir 'client' ou 'serveur'.")


def _valider(message: Any, direction: Direction) -> dict[str, Any]:
    """Valide l'enveloppe V1.0 et le payload ; retourne le dictionnaire d'origine."""
    if not isinstance(message, dict):
        raise ErreurProtocole("Un message doit être un objet JSON.")
    try:
        valider_message(message, direction=direction)
    except MessageInvalide as erreur:
        raise ErreurProtocole(str(erreur)) from erreur
    return message


def decoder_json(texte: str | bytes) -> dict[str, Any]:
    """Décode du JSON brut : taille, syntaxe, constantes interdites, racine objet.

    Niveau 1 uniquement. Le résultat n'est PAS validé comme message V1.0 :
    l'appelant doit ensuite le valider avec ``commun.messages`` (c'est le rôle
    du désérialiseur serveur, qui traduit les erreurs en codes stables).
    Tout autre appelant doit utiliser ``decoder_message``.
    """
    if not isinstance(texte, (str, bytes)):
        raise ErreurProtocole("Le message reçu doit être du texte JSON.")

    try:
        taille = len(texte.encode("utf-8")) if isinstance(texte, str) else len(texte)
    except UnicodeEncodeError as erreur:
        raise ErreurProtocole("Le message n'est pas un texte UTF-8 valide.") from erreur
    if taille > TAILLE_MAX_MESSAGE:
        raise ErreurProtocole(
            f"Le message dépasse la limite de {TAILLE_MAX_MESSAGE} octets."
        )

    try:
        donnees = json.loads(texte, parse_constant=_refuser_constante_json)
    except ErreurProtocole:
        raise
    except (
        UnicodeDecodeError,
        json.JSONDecodeError,
        ValueError,
        RecursionError,
    ) as erreur:
        raise ErreurProtocole("Le message reçu n'est pas un JSON valide.") from erreur

    if not isinstance(donnees, dict):
        raise ErreurProtocole("Un message doit être un objet JSON.")
    return donnees


def decoder_message(texte: str | bytes, *, direction: Direction) -> dict[str, Any]:
    """Décode et valide un message V1.0 reçu dans le sens ``direction``."""
    _verifier_direction(direction)
    return _valider(decoder_json(texte), direction)


def encoder_message(message: dict[str, Any], *, direction: Direction) -> str:
    """Valide puis encode un message V1.0 en JSON compact, UTF-8, de taille bornée."""
    _verifier_direction(direction)
    donnees = _valider(message, direction)
    try:
        texte = json.dumps(
            donnees,
            ensure_ascii=False,
            allow_nan=False,
            separators=(",", ":"),
        )
    except (TypeError, ValueError, RecursionError) as erreur:
        raise ErreurProtocole("Le message ne peut pas être encodé en JSON.") from erreur

    try:
        taille = len(texte.encode("utf-8"))
    except UnicodeEncodeError as erreur:
        raise ErreurProtocole("Le message n'est pas un texte UTF-8 valide.") from erreur
    if taille > TAILLE_MAX_MESSAGE:
        raise ErreurProtocole(
            f"Le message dépasse la limite de {TAILLE_MAX_MESSAGE} octets."
        )
    return texte


__all__ = [
    "TAILLE_MAX_MESSAGE",
    "VERSION_PROTOCOLE",
    "Direction",
    "ErreurProtocole",
    "decoder_json",
    "decoder_message",
    "encoder_message",
]
