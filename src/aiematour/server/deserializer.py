"""Désérialisation des messages entrants client -> serveur V1.0.

Ce module valide exclusivement les enveloppes documentées et adapte les
actions réseau aux commandes attendues par le moteur. Il ne dépend ni de
l'interface d'un client ni du transport WebSocket.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import cast

from pydantic import BaseModel, ValidationError

from aiematour.common.json_types import JSONObject
from aiematour.common.messages import Action as MessageAction
from aiematour.common.messages import (
    EnveloppeClient,
    valider_message,
)
from aiematour.common.messages import MessageInvalide as MessageCommunInvalide
from aiematour.common.protocol import (
    TAILLE_MAX_MESSAGE,
    ErreurProtocole,
    decoder_json,
)

LONGUEUR_MAX_IDENTIFIANT = 64
LONGUEUR_MAX_NOM = 32


class MessageInvalide(ValueError):
    """Message entrant mal formé, avec un code d'erreur stable."""

    def __init__(self, code: str, message: str, champ: str | None = None) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.champ = champ

    def vers_dict(self) -> JSONObject:
        """Retourne un objet d'erreur applicative ; l'enveloppe error est créée ailleurs."""
        resultat: JSONObject = {
            "code": self.code,
            "message": self.message,
        }
        if self.champ is not None:
            resultat["champ"] = self.champ
        return resultat


@dataclass(frozen=True)
class ActionPoser:
    """Commande moteur correspondant à ``action_type=poser_personnage``."""

    personnage: str
    x: float
    y: float
    client_action_id: str
    partie_id: str

    @property
    def action_id(self) -> str:
        return self.client_action_id


Action = ActionPoser


# Valeurs possibles du discriminant ``action_type`` (variantes de l'action).
_VARIANTES_ACTION = frozenset({"poser_personnage"})


def _erreur_depuis_validation(erreur: ValidationError) -> MessageInvalide:
    detail = erreur.errors(include_url=False)[0]
    loc = list(detail.get("loc", ()))
    type_erreur = detail.get("type", "")

    # Selon la version de pydantic, un champ du payload est localisé sous le
    # nom de la variante de l'union discriminée (``payload.poser_personnage.x``)
    # et sous le type testé (``...x.int``). On ramène le chemin à
    # ``payload.<champ>`` : le client ne connaît pas ces détails internes.
    if len(loc) >= 2 and loc[0] == "payload" and loc[1] in _VARIANTES_ACTION:
        del loc[1]
    if len(loc) > 2 and loc[0] == "payload":
        loc = loc[:2]

    if type_erreur == "union_tag_not_found":
        discriminant = detail.get("ctx", {}).get("discriminator", "").strip("'")
        champ = ".".join([*map(str, loc), discriminant]) if discriminant else None
        return MessageInvalide(
            "champ_manquant", f"Champ obligatoire absent : {champ}", champ
        )

    champ = ".".join(str(partie) for partie in loc) if loc else None

    if type_erreur == "missing":
        return MessageInvalide(
            "champ_manquant", f"Champ obligatoire absent : {champ}", champ
        )
    if type_erreur == "extra_forbidden":
        return MessageInvalide("champ_inconnu", f"Champ non reconnu : {champ}", champ)
    if champ in {"payload.x", "payload.y"}:
        nom = champ.removeprefix("payload.")
        return MessageInvalide("champ_invalide", f"{nom} doit être un nombre.", champ)
    if champ == "type":
        return MessageInvalide("champ_invalide", "type doit être une chaîne.", champ)
    if champ == "version_protocole":
        return MessageInvalide(
            "version_incompatible", "Version de protocole incompatible.", champ
        )
    return MessageInvalide(
        "champ_invalide", f"{champ or 'message'} est invalide.", champ
    )


def _erreur_depuis_message_commun(erreur: MessageCommunInvalide) -> MessageInvalide:
    cause = erreur.__cause__
    if isinstance(cause, ValidationError):
        return _erreur_depuis_validation(cause)
    if erreur.type_message is not None:
        return MessageInvalide(
            "type_inconnu", "Type de message inconnu ou interdit dans ce sens.", "type"
        )
    return MessageInvalide("message_invalide", str(erreur))


def message_depuis_dict(donnees: object) -> EnveloppeClient:
    """Valide un message client enveloppé V1.0 ; aucun format historique n'est admis."""
    if not isinstance(donnees, dict):
        raise MessageInvalide("message_invalide", "Le message doit être un objet JSON.")
    type_message = donnees.get("type")
    if "type" not in donnees:
        raise MessageInvalide(
            "champ_manquant", "Champ obligatoire absent : type", "type"
        )
    if not isinstance(type_message, str):
        raise MessageInvalide("champ_invalide", "type doit être une chaîne.", "type")
    if not type_message:
        raise MessageInvalide("type_inconnu", "Type de message inconnu.", "type")
    try:
        # direction="client" : l'enveloppe validée est forcément une EnveloppeClient.
        return cast(
            EnveloppeClient,
            valider_message(cast(JSONObject, donnees), direction="client"),
        )
    except MessageCommunInvalide as erreur:
        raise _erreur_depuis_message_commun(erreur) from erreur
    except ValueError as erreur:
        raise MessageInvalide("message_invalide", str(erreur)) from erreur


def message_depuis_json(texte: str | bytes) -> EnveloppeClient:
    """Décode puis valide une enveloppe client V1.0."""
    try:
        donnees = decoder_json(texte)
    except ErreurProtocole as erreur:
        message = str(erreur)
        if "limite" in message or "dépasse" in message:
            raise MessageInvalide(
                "message_trop_gros", f"Le message dépasse {TAILLE_MAX_MESSAGE} octets."
            ) from erreur
        if "objet JSON" in message or "racine" in message:
            raise MessageInvalide(
                "message_invalide", "Le message doit être un objet JSON."
            ) from erreur
        if not isinstance(texte, (str, bytes)):
            raise MessageInvalide(
                "message_invalide", "Le message doit être du texte JSON."
            ) from erreur
        raise MessageInvalide("json_invalide", "JSON invalide.") from erreur
    return message_depuis_dict(donnees)


def _action_depuis_message(message: BaseModel) -> Action:
    """Convertit une action réseau V1.0 en commande moteur."""
    if not isinstance(message, MessageAction):
        type_message = getattr(message, "type", "inconnu")
        raise MessageInvalide(
            "action_non_supportee",
            f"Le message '{type_message}' ne représente pas une action de jeu.",
            "type",
        )
    payload = message.payload
    if payload.action_type != "poser_personnage":
        raise MessageInvalide(
            "action_non_supportee",
            f"Le type d'action '{payload.action_type}' n'est pas pris en charge.",
            "payload.action_type",
        )
    return ActionPoser(
        personnage=payload.personnage,
        x=payload.x,
        y=payload.y,
        client_action_id=payload.action_id,
        partie_id=message.partie_id,
    )


def action_depuis_dict(donnees: object) -> Action:
    """Valide une enveloppe action V1.0 et la convertit en commande moteur."""
    message = message_depuis_dict(donnees)
    return _action_depuis_message(message)


def action_depuis_json(texte: str | bytes) -> Action:
    """Décode une enveloppe action V1.0 et la convertit en commande moteur."""
    return _action_depuis_message(message_depuis_json(texte))


__all__ = [
    "LONGUEUR_MAX_IDENTIFIANT",
    "LONGUEUR_MAX_NOM",
    "TAILLE_MAX_MESSAGE",
    "Action",
    "ActionPoser",
    "MessageInvalide",
    "action_depuis_dict",
    "action_depuis_json",
    "message_depuis_dict",
    "message_depuis_json",
]
