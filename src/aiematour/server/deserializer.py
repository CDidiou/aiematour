"""Désérialisation des messages entrants (navigateur -> serveur).

Pendant de ``serializer.py`` : ce module est la frontière d'entrée du moteur.
Il transforme un message JSON non fiable en action typée, ou lève
``MessageInvalide``. Il ne dépend ni de Pygame ni d'un framework web.

Périmètre volontairement étroit :

- il valide la **forme** du message (type, champs, types JSON, nombres
  finis, tailles) ;
- il ne valide **pas** les règles du jeu (zone de pose, énergie,
  personnage existant) : elles restent dans ``Partie.valider_placement`` ;
- il ne gère **pas** l'authentification : le ``owner_token`` est rattaché à
  la connexion et vérifié par ``GestionnaireParties.autoriser``.

Le navigateur n'envoie que des intentions ; il ne peut rien imposer d'autre.
"""

from __future__ import annotations

import json
import math
from dataclasses import dataclass
from typing import Any, Dict, Optional, Union

TYPE_POSER_PERSONNAGE = "poser_personnage"

TAILLE_MAX_MESSAGE = 4096  # octets
LONGUEUR_MAX_IDENTIFIANT = 64
LONGUEUR_MAX_NOM = 32


class MessageInvalide(ValueError):
    """Message entrant mal formé.

    ``code`` est stable et destiné aux clients et aux tests ; ``champ``
    désigne le champ fautif quand il y en a un.
    """

    def __init__(self, code: str, message: str, champ: Optional[str] = None):
        super().__init__(message)
        self.code = code
        self.message = message
        self.champ = champ

    def vers_dict(self) -> Dict[str, Any]:
        """Représentation JSON prête à être renvoyée au client."""
        resultat: Dict[str, Any] = {
            "type": "erreur",
            "code": self.code,
            "message": self.message,
        }
        if self.champ is not None:
            resultat["champ"] = self.champ
        return resultat


@dataclass(frozen=True)
class ActionPoser:
    """Intention du joueur : poser un personnage en (x, y).

    ``partie_id`` est facultatif : la connexion est déjà associée à sa
    partie, la couche réseau compare simplement les deux si le client l'envoie.
    """

    personnage: str
    x: int | float
    y: int | float
    client_action_id: Optional[str] = None
    partie_id: Optional[str] = None


Action = Union[ActionPoser]


# ----------------------------------------------------------------------
# Validation des champs
# ----------------------------------------------------------------------


def _refuser_constante(nom: str) -> Any:
    raise MessageInvalide(
        "json_invalide", f"Valeur JSON non autorisée : {nom}"
    )


def _texte(
    donnees: Dict[str, Any], champ: str, longueur_max: int, *, obligatoire: bool
) -> Optional[str]:
    if champ not in donnees:
        if obligatoire:
            raise MessageInvalide(
                "champ_manquant", f"Champ obligatoire absent : {champ}", champ
            )
        return None
    valeur = donnees[champ]
    if not isinstance(valeur, str):
        raise MessageInvalide(
            "champ_invalide", f"{champ} doit être une chaîne.", champ
        )
    if not valeur or len(valeur) > longueur_max:
        raise MessageInvalide(
            "champ_invalide",
            f"{champ} doit contenir entre 1 et {longueur_max} caractères.",
            champ,
        )
    return valeur


def _nombre(donnees: Dict[str, Any], champ: str) -> int | float:
    if champ not in donnees:
        raise MessageInvalide(
            "champ_manquant", f"Champ obligatoire absent : {champ}", champ
        )
    valeur = donnees[champ]
    # bool est un sous-type de int : à refuser explicitement.
    if isinstance(valeur, bool) or not isinstance(valeur, (int, float)):
        raise MessageInvalide(
            "champ_invalide", f"{champ} doit être un nombre.", champ
        )
    if isinstance(valeur, float) and not math.isfinite(valeur):
        raise MessageInvalide(
            "champ_invalide", f"{champ} doit être un nombre fini.", champ
        )
    return valeur


def _refuser_champs_inconnus(donnees: Dict[str, Any], autorises: set[str]) -> None:
    for champ in donnees:
        if champ not in autorises:
            raise MessageInvalide(
                "champ_inconnu", f"Champ non reconnu : {champ}", str(champ)[:LONGUEUR_MAX_NOM]
            )


def _action_poser(donnees: Dict[str, Any]) -> ActionPoser:
    _refuser_champs_inconnus(
        donnees,
        {"type", "personnage", "x", "y", "client_action_id", "partie_id"},
    )
    return ActionPoser(
        personnage=_texte(donnees, "personnage", LONGUEUR_MAX_NOM, obligatoire=True),
        x=_nombre(donnees, "x"),
        y=_nombre(donnees, "y"),
        client_action_id=_texte(
            donnees, "client_action_id", LONGUEUR_MAX_IDENTIFIANT, obligatoire=False
        ),
        partie_id=_texte(
            donnees, "partie_id", LONGUEUR_MAX_IDENTIFIANT, obligatoire=False
        ),
    )


_PARSEURS = {
    TYPE_POSER_PERSONNAGE: _action_poser,
}


# ----------------------------------------------------------------------
# API publique
# ----------------------------------------------------------------------


def action_depuis_dict(donnees: Any) -> Action:
    """Convertit un message déjà décodé (dict) en action typée.

    Lève ``MessageInvalide`` si le message n'est pas un objet, si son type
    est absent ou inconnu, ou si l'un de ses champs est invalide.
    """
    if not isinstance(donnees, dict):
        raise MessageInvalide("message_invalide", "Le message doit être un objet JSON.")

    if "type" not in donnees:
        raise MessageInvalide("champ_manquant", "Champ obligatoire absent : type", "type")
    type_message = donnees["type"]
    if not isinstance(type_message, str):
        raise MessageInvalide("champ_invalide", "type doit être une chaîne.", "type")

    parseur = _PARSEURS.get(type_message)
    if parseur is None:
        raise MessageInvalide("type_inconnu", "Type de message inconnu.", "type")
    return parseur(donnees)


def action_depuis_json(texte: Union[str, bytes]) -> Action:
    """Décode une chaîne JSON puis la convertit en action typée.

    Refuse les messages trop gros, le JSON invalide et les littéraux
    ``NaN`` / ``Infinity``, que ``json.loads`` accepterait par défaut.
    """
    if not isinstance(texte, (str, bytes)):
        raise MessageInvalide("message_invalide", "Le message doit être du texte JSON.")

    taille = len(texte.encode("utf-8")) if isinstance(texte, str) else len(texte)
    if taille > TAILLE_MAX_MESSAGE:
        raise MessageInvalide(
            "message_trop_gros",
            f"Le message dépasse {TAILLE_MAX_MESSAGE} octets.",
        )

    try:
        donnees = json.loads(texte, parse_constant=_refuser_constante)
    except MessageInvalide:
        raise
    except (ValueError, RecursionError) as erreur:
        raise MessageInvalide("json_invalide", "JSON invalide.") from erreur

    return action_depuis_dict(donnees)
