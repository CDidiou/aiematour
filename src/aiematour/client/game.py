"""Fenêtre et ressources graphiques de l'application Pygame.

Ce module ouvre la fenêtre selon les préférences, charge les ressources du thème
et referme le tout (``contexte_graphique``). La boucle, les écrans et la
navigation vivent dans ``application``.
"""

import logging
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from typing import cast

import pygame

from aiematour.client.layout import LARGEUR_LOGIQUE, GameLayout
from aiematour.client.view import Issue
from aiematour.common.terrain import LARGEUR_TERRAIN
from aiematour.config.config_models import AppConfig, UserConfig, WindowSettings
from aiematour.resources.adapters.audio_pygame import AdaptateurAudioPygame
from aiematour.resources.adapters.pygame import AdaptateurPygame
from aiematour.resources.manager import GestionnaireRessources

log = logging.getLogger(__name__)

LARGEUR_MIN = 432
HAUTEUR_MIN = 936
HAUTEUR_FENETRE_BASE = GameLayout.creer().hauteur


def creer_fenetre(preferences: WindowSettings | None = None) -> pygame.Surface:
    """Initialise Pygame selon les préférences utilisateur de fenêtre."""
    preferences = preferences or WindowSettings()
    largeur = max(preferences.width, LARGEUR_MIN, LARGEUR_TERRAIN)
    hauteur = max(preferences.height, HAUTEUR_MIN, HAUTEUR_FENETRE_BASE)
    drapeaux = pygame.SHOWN
    if preferences.mode == "fullscreen":
        drapeaux |= pygame.FULLSCREEN
        dimensions = (0, 0)
    else:
        dimensions = (largeur, hauteur)
        if preferences.mode == "borderless":
            drapeaux |= pygame.NOFRAME
        if preferences.resizable and preferences.mode == "windowed":
            drapeaux |= pygame.RESIZABLE
    ecran = pygame.display.set_mode(dimensions, drapeaux)
    pygame.display.set_caption("La Bataille des Tours")
    return ecran


def son_de_fin(issue_precedente: Issue | None, issue: Issue) -> str | None:
    """Nom du son à jouer quand l'issue vient de devenir victoire ou défaite."""
    if issue == issue_precedente:
        return None
    return {"victoire": "victoire", "defaite": "defaite"}.get(issue)


@dataclass(frozen=True, slots=True)
class ContexteGraphique:
    """Ce que toute boucle de jeu reçoit une fois la fenêtre et les ressources prêtes."""

    ecran: pygame.Surface
    surface_jeu: pygame.Surface
    polices: tuple[pygame.font.Font, pygame.font.Font]
    images: dict[str, pygame.Surface]
    ressources: GestionnaireRessources


@contextmanager
def contexte_graphique(
    config: AppConfig, preferences: UserConfig
) -> Iterator[ContexteGraphique]:
    """Ouvre Pygame, la fenêtre et les ressources ; referme tout à la sortie.

    Utilisé par l'application Pygame (``application.main``) : la fermeture est
    la même, même si l'ouverture échoue à mi-chemin.
    """
    ressources = None
    try:
        pygame.init()
        ecran = creer_fenetre(preferences.display.window)
        surface_jeu = pygame.Surface((LARGEUR_LOGIQUE, HAUTEUR_FENETRE_BASE))

        # Les adaptateurs Pygame sont propres à ce processus client.
        adaptateur_graphique = AdaptateurPygame()
        adaptateur_audio = AdaptateurAudioPygame()
        try:
            ressources = GestionnaireRessources(
                config.resources.subdir,
                preferences.display.theme,
                adaptateur_graphique,
                adaptateur_audio,
            )
        except Exception:
            # Le gestionnaire n'est propriétaire des adaptateurs qu'après
            # une construction réussie (notamment si le TOML est invalide).
            adaptateur_audio.fermer()
            adaptateur_graphique.fermer()
            raise
        theme = ressources.theme
        taille_hud = getattr(
            getattr(getattr(theme, "game", None), "hud", None), "taille_police", 16
        )
        # Le gestionnaire renvoie `object` : l'adaptateur Pygame de ce processus
        # produit des `pygame.font.Font` et des `pygame.Surface`.
        polices = cast(
            tuple[pygame.font.Font, pygame.font.Font],
            (
                ressources.police("normale", taille_hud),
                ressources.police("titre", 36),
            ),
        )
        noms_personnages = ("golem", "ninja", "archer", "dragon", "pirate", "mage")
        ressources.precharger("images", (*noms_personnages, "tour"))
        images: dict[str, pygame.Surface] = {
            nom.capitalize(): cast(pygame.Surface, ressources.image(nom))
            for nom in noms_personnages
        }
        if "tour" in ressources.theme.images:
            images["tour"] = cast(pygame.Surface, ressources.image("tour"))
        yield ContexteGraphique(ecran, surface_jeu, polices, images, ressources)
    finally:
        if ressources is not None:
            ressources.fermer()
        log.info("Fermeture de Pygame")
        pygame.display.quit()
        pygame.quit()


def jouer_musique(ressources: GestionnaireRessources, *, active: bool) -> None:
    """Lance ou arrête la musique de jeu ; son absence ne gêne jamais la partie."""
    if "musique_jeu" not in ressources.theme.sons:
        return
    try:
        son = ressources.son("musique_jeu")
        if active:
            son.play(-1)
        else:
            son.stop()
    except Exception:
        log.warning("Musique du jeu indisponible", exc_info=True)
