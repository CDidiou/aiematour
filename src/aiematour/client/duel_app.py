"""Création de la session réseau (solo ou duel) demandée par le menu.

La session (voir ``session_duel``) porte tout le parcours du joueur : une seule
liaison au serveur, donc une seule identité, du salon à la partie et retour.
L'écran qui l'affiche est ``ecran_session.EcranSession``.
"""

from __future__ import annotations

import logging
from typing import Any

from aiematour.client.ecran_session import evenements_de_partie
from aiematour.client.parametres_duel import (
    MODE_CREER,
    MODE_REJOINDRE,
    MODE_SOLO,
    PORT_PAR_DEFAUT,
    ModeDuel,
)
from aiematour.client.session_duel import SessionDuel
from aiematour.client.statistiques_solo import enregistrer_resultat
from aiematour.config.config_models import UserConfig

log = logging.getLogger(__name__)


def creer_session(
    mode: ModeDuel,
    pseudo: str,
    hote: str | None,
    port: int | None,
    difficulte: str,
    preferences: UserConfig,
    salon: str | None = None,
) -> SessionDuel:
    """Session réseau du mode demandé, sur le serveur indiqué."""
    if mode == MODE_SOLO:
        if not hote:
            raise ValueError("Le solo réseau demande l'adresse du serveur.")
        # Le serveur reste l'autorité : le client ne transmet que la difficulté
        # demandée et le serveur refuse lui-même le mode triche s'il est interdit.
        difficulte_serveur = "cheat" if preferences.game.cheat else difficulte
        return SessionDuel.solo(
            pseudo,
            hote,
            port or PORT_PAR_DEFAUT,
            difficulte=difficulte_serveur,
            sur_resultat=_enregistrer_resultat_solo,
        )
    if mode in (MODE_CREER, MODE_REJOINDRE):
        if not hote:
            raise ValueError("Le duel demande l'adresse du serveur.")
        numero = port or PORT_PAR_DEFAUT
        if mode == MODE_CREER:
            return SessionDuel.creer(pseudo, hote, numero)
        return SessionDuel.rejoindre(pseudo, hote, numero, salon)
    raise ValueError(f"Mode de duel inconnu : {mode}")


def _enregistrer_resultat_solo(resultat: dict[str, Any]) -> None:
    """Cumule chaque partie solo terminée (le salon en enchaîne plusieurs)."""
    enregistrer_resultat(resultat)


__all__ = ["creer_session", "evenements_de_partie"]
