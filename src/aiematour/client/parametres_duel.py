"""Paramètres de connexion : validation de la saisie du joueur.

Les écrans de saisie du menu collectent pseudo, adresse et port. Ce module, sans
interface, valide la saisie avant l'ouverture de la session.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Literal

PORT_PAR_DEFAUT = 8765
PSEUDO_MAX = 32  # limite du protocole (``Pseudo``)
ModeDuel = Literal["creer", "rejoindre", "solo"]
MODE_CREER: ModeDuel = "creer"
MODE_REJOINDRE: ModeDuel = "rejoindre"
MODE_SOLO: ModeDuel = "solo"
SALON_MAX = 64  # limite du protocole (``Identifiant``)

_SALON = re.compile(r"^[A-Za-z0-9_-]+$")

_HOTE = re.compile(r"^[A-Za-z0-9]([A-Za-z0-9._-]*[A-Za-z0-9])?$")


class ParametresInvalides(ValueError):
    """Une saisie du joueur est inutilisable ; le message lui est destiné."""


def valider_pseudo(texte: str) -> str:
    pseudo = texte.strip()
    if not pseudo or len(pseudo) > PSEUDO_MAX:
        raise ParametresInvalides(
            f"Le pseudo doit contenir de 1 à {PSEUDO_MAX} caractères."
        )
    if any(not c.isprintable() for c in pseudo):
        raise ParametresInvalides("Le pseudo contient un caractère non autorisé.")
    return pseudo


def valider_port(texte: str) -> int:
    """Port TCP saisi, entre 1 et 65535."""
    brut = texte.strip()
    if not brut.isdigit():
        raise ParametresInvalides("Le port doit être un nombre entier.")
    port = int(brut)
    if not 1 <= port <= 65535:
        raise ParametresInvalides("Le port doit être compris entre 1 et 65535.")
    return port


def valider_salon(texte: str) -> str | None:
    """Code de salon saisi (en majuscules), ou ``None`` s'il est vide.

    Un code vide n'est pas une erreur : le joueur choisira dans la liste des
    salons ouverts du serveur.
    """
    code = texte.strip().upper()
    if not code:
        return None
    if len(code) > SALON_MAX or not _SALON.fullmatch(code):
        raise ParametresInvalides(
            "Le code du salon ne contient que des lettres et des chiffres."
        )
    return code


def lire_adresse(hote: str, port: str) -> tuple[str, int]:
    """Adresse et port du serveur saisis par le joueur.

    L'adresse peut être collée avec son port (``192.168.1.20:8765``) et avec un
    préfixe ``ws://`` : le port ainsi donné l'emporte sur le champ du port.
    """
    adresse = hote.strip()
    adresse = re.sub(r"^wss?://", "", adresse, flags=re.IGNORECASE).rstrip("/")
    if not adresse:
        raise ParametresInvalides("Saisissez l'adresse du serveur.")
    if adresse.count(":") > 1:
        raise ParametresInvalides("Les adresses IPv6 ne sont pas prises en charge.")
    if ":" in adresse:
        adresse, _, port = adresse.partition(":")
    if not _HOTE.fullmatch(adresse):
        raise ParametresInvalides(
            "L'adresse est invalide (exemple : 192.168.1.20 ou nom-de-machine)."
        )
    return adresse, valider_port(port)


@dataclass(frozen=True)
class SaisieDuel:
    """Saisie validée, prête à être transmise au processus de jeu."""

    mode: ModeDuel
    pseudo: str
    hote: str
    port: int
    salon: str | None = None  # code du salon à rejoindre (parcours « rejoindre »)


def valider_saisie(
    mode: ModeDuel, pseudo: str, hote: str, port: str, salon: str = ""
) -> SaisieDuel:
    """Valide les champs du formulaire ; lève `ParametresInvalides` (message lisible)."""
    pseudo_valide = valider_pseudo(pseudo)
    adresse, numero = lire_adresse(hote, port)
    code = valider_salon(salon) if mode == MODE_REJOINDRE else None
    return SaisieDuel(mode, pseudo_valide, adresse, numero, code)


__all__ = [
    "MODE_CREER",
    "MODE_REJOINDRE",
    "MODE_SOLO",
    "PORT_PAR_DEFAUT",
    "ModeDuel",
    "ParametresInvalides",
    "SaisieDuel",
    "lire_adresse",
    "valider_port",
    "valider_pseudo",
    "valider_saisie",
    "valider_salon",
]
