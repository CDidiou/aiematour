"""Point d'entrée de l'application Pygame.

Ce module orchestre configuration, fenêtre, contrôles, simulation et rendu.
Les fonctions de dessin et la traduction des événements vivent dans leurs
modules dédiés.
"""

import argparse
import logging
from collections.abc import Iterator, Mapping
from contextlib import contextmanager
from dataclasses import dataclass
from typing import cast

import pygame

from aiematour.client.controls import traiter_evenements
from aiematour.client.display import dessiner
from aiematour.client.game_client import PartieClient
from aiematour.client.local_game import PartieLocale
from aiematour.client.resolution import Resolution
from aiematour.client.view import Issue
from aiematour.common.actions import ResultatAction
from aiematour.common.terrain import HAUTEUR_PANNEAU, HAUTEUR_TERRAIN, LARGEUR_TERRAIN
from aiematour.config import app_config, logging_setup
from aiematour.config.config_models import AppConfig, UserConfig, WindowSettings
from aiematour.resources.adapters.audio_pygame import AdaptateurAudioPygame
from aiematour.resources.adapters.pygame import AdaptateurPygame
from aiematour.resources.manager import GestionnaireRessources
from aiematour.server.engine.rules import NIVEAUX, REGLES_CHEAT, REGLES_NORMAL, Regles

log = logging.getLogger(__name__)

LARGEUR_MIN = 480
HAUTEUR_MIN = 600
HAUTEUR_FENETRE_BASE = HAUTEUR_TERRAIN + HAUTEUR_PANNEAU


def is_cheat_mode(config: UserConfig) -> bool:
    """Interrupteur de triche du solo local (`game.cheat` ou AIEMATOUR_CHEAT).

    Ne protège rien : l'autorisation réelle est vérifiée par le gestionnaire
    de parties (`session.cheat_mode`), pas par le client.
    """
    return bool(config.game.cheat)


def selectionner_regles(difficulte: str, config: UserConfig) -> Regles:
    """Sélectionne le profil de règles, en tenant compte du mode triche."""
    cheat_actif = is_cheat_mode(config)
    if cheat_actif:
        log.warning("Mode triche activé")
        return REGLES_CHEAT

    log.info("Mode normal activé")
    return NIVEAUX.get(difficulte, REGLES_NORMAL)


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


def executer_boucle(
    ecran: pygame.Surface,
    surface_jeu: pygame.Surface,
    polices: tuple[pygame.font.Font, pygame.font.Font],
    images: Mapping[str, pygame.Surface],
    client: PartieClient,
    ressources: GestionnaireRessources,
) -> None:
    """Exécute la boucle interactive jusqu'à la fermeture de la fenêtre.

    La boucle ne connaît qu'un ``PartieClient`` : à chaque image elle traite les
    événements, fait vivre la partie, lit les résultats et la vue, puis dessine.
    Elle n'attend jamais la partie : sans vue disponible, elle ne redessine pas
    mais continue de traiter les événements. La fermeture du client revient à
    l'appelant.
    """
    affichage_resolution = Resolution(LARGEUR_TERRAIN, HAUTEUR_FENETRE_BASE)
    choisi = 0
    afficher_portee = True
    horloge = pygame.time.Clock()
    affichage_resolution.actualiser(ecran)
    resultat_action: ResultatAction | None = None
    issue_precedente: Issue | None = None
    log.info("Début de la partie")

    en_cours = True
    while en_cours:
        ecoule = horloge.tick(60) / 1000
        en_cours, choisi, afficher_portee = traiter_evenements(
            pygame.event.get(),
            client,
            affichage_resolution,
            choisi,
            ecran,
            ressources=ressources,
            afficher_portee=afficher_portee,
        )
        client.mettre_a_jour(ecoule)
        # Les poses sont jugées au tick : on affiche l'issue de la dernière.
        resultats = client.retirer_resultats()
        if resultats:
            resultat_action = resultats[-1]
        vue = client.vue()
        if vue is not None:
            nom_son = son_de_fin(issue_precedente, vue.issue)
            if nom_son is not None and nom_son in ressources.theme.sons:
                try:
                    ressources.son(nom_son).play()
                except Exception:
                    log.debug("Effet sonore %s indisponible", nom_son, exc_info=True)
            issue_precedente = vue.issue
            dessiner(
                surface_jeu,
                polices,
                vue,
                choisi,
                images,
                resultat_action,
                ressources.theme,
                afficher_portee=afficher_portee,
            )
        affichage_resolution.actualiser(ecran)
        affichage_resolution.afficher(ecran, surface_jeu)
        pygame.display.flip()

    log.info("Fin du jeu")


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

    Partagé par le solo local (``main``) et l'application Pygame (``application.main``) : la
    fermeture est la même, même si l'ouverture échoue à mi-chemin.
    """
    ressources = None
    try:
        pygame.init()
        ecran = creer_fenetre(preferences.display.window)
        surface_jeu = pygame.Surface((LARGEUR_TERRAIN, HAUTEUR_FENETRE_BASE))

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


def main(difficulte: str = "normal") -> None:
    """Configure puis lance une partie Pygame."""
    log.info("Difficulté reçue : %s", difficulte)
    config = app_config.load_config()
    preferences = app_config.load_user_config()
    logging_setup.configure_logging(config.logging)
    regles = selectionner_regles(difficulte, preferences)

    try:
        with contexte_graphique(config, preferences) as graphique:
            jouer_musique(graphique.ressources, active=True)
            # Le mode triche se déduit du profil de règles : `selectionner_regles`
            # renvoie REGLES_CHEAT si l'interrupteur est actif, et la partie locale
            # en fait alors une session de triche.
            client = PartieLocale(difficulte, regles)
            try:
                executer_boucle(
                    graphique.ecran,
                    graphique.surface_jeu,
                    graphique.polices,
                    graphique.images,
                    client,
                    graphique.ressources,
                )
            finally:
                client.fermer()
    except Exception:
        log.exception("Erreur pendant l'exécution du jeu")
        raise


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--difficulty", choices=NIVEAUX.keys(), default="normal")
    args = parser.parse_args()
    main(difficulte=args.difficulty)
