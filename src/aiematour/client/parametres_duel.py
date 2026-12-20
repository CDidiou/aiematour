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
ModeDuel = Literal["heberger", "rejoindre", "solo"]
MODE_HEBERGER: ModeDuel = "heberger"
MODE_REJOINDRE: ModeDuel = "rejoindre"
MODE_SOLO: ModeDuel = "solo"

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


def valider_port(texte: str, *, automatique_autorise: bool = False) -> int:
    """Port TCP saisi. ``0`` (hébergement seulement) : le système en choisit un."""
    brut = texte.strip()
    if not brut.isdigit():
        raise ParametresInvalides("Le port doit être un nombre entier.")
    port = int(brut)
    if port == 0 and automatique_autorise:
        return 0
    if not 1 <= port <= 65535:
        raise ParametresInvalides("Le port doit être compris entre 1 et 65535.")
    return port


def lire_adresse(hote: str, port: str) -> tuple[str, int]:
    """Adresse et port saisis par l'invité.

    L'adresse peut être collée avec son port (``192.168.1.20:8765``) et avec un
    préfixe ``ws://`` : le port ainsi donné l'emporte sur le champ du port.
    """
    adresse = hote.strip()
    adresse = re.sub(r"^wss?://", "", adresse, flags=re.IGNORECASE).rstrip("/")
    if not adresse:
        raise ParametresInvalides("Saisissez l'adresse de l'ordinateur hôte.")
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
    hote: str | None
    port: int


def valider_saisie(mode: ModeDuel, pseudo: str, hote: str, port: str) -> SaisieDuel:
    """Valide les champs du formulaire ; lève `ParametresInvalides` (message lisible)."""
    pseudo_valide = valider_pseudo(pseudo)
    if mode in (MODE_REJOINDRE, MODE_SOLO):
        adresse, numero = lire_adresse(hote, port)
        return SaisieDuel(mode, pseudo_valide, adresse, numero)
    return SaisieDuel(
        mode,
        pseudo_valide,
        None,
        valider_port(port, automatique_autorise=True),
    )


__all__ = [
    "MODE_HEBERGER",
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
]
