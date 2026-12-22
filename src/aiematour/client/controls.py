"""Traduction des événements Pygame en commandes envoyées à une partie."""

import logging
from collections.abc import Iterable

import pygame

from aiematour.client.game_client import PartieClient
from aiematour.client.layout import GameLayout, position_locale
from aiematour.client.rendering.champ import position_camp_vers_terrain
from aiematour.client.rendering.panel import rectangle_carte
from aiematour.client.resolution import Resolution
from aiematour.common.camp import Camp
from aiematour.common.characters import PERSONNAGES
from aiematour.resources.manager import GestionnaireRessources

logger = logging.getLogger(__name__)


def traiter_evenements(
    evenements: Iterable[pygame.event.Event],
    client: PartieClient,
    resolution: Resolution,
    choisi: int,
    ecran: pygame.Surface,
    *,
    ressources: GestionnaireRessources | None = None,
    afficher_portee: bool = True,
    mon_camp: Camp = Camp.A,
) -> tuple[bool, int, bool]:
    """Traite les événements et renvoie ``(continuer, sélection, afficher_portee)``.

    Un clic de placement envoie une demande à ``client.poser`` ; le résultat
    (accepté ou refusé) revient plus tard par ``client.retirer_resultats``, que
    lit la boucle. La validité de la position et les règles de placement
    appartiennent au jeu, pas au contrôleur. Ce module ne dessine rien, ne
    connaît ni le moteur ni le serveur et ne fait pas progresser la simulation.

    Les commandes sont la sélection d'un personnage, le placement, l'affichage
    des portées et la sortie. Il n'y a ni pause ni relance : pour rejouer, on
    quitte la partie et on repart du menu.
    """
    en_cours = True

    def jouer_clic() -> None:
        if ressources is not None and "clic" in ressources.theme.sons:
            try:
                ressources.son("clic").play()
            except pygame.error:
                # Un effet d'interface ne doit jamais interrompre le jeu.
                logger.warning("Impossible de jouer le son de clic", exc_info=True)

    for evenement in evenements:
        if evenement.type == pygame.QUIT:
            en_cours = False

        elif evenement.type == pygame.KEYDOWN:
            if evenement.key == pygame.K_ESCAPE:
                en_cours = False

            elif evenement.key == pygame.K_p:
                afficher_portee = not afficher_portee
                jouer_clic()

            elif pygame.K_1 <= evenement.key <= pygame.K_6:
                index = evenement.key - pygame.K_1
                if index < len(PERSONNAGES):
                    choisi = index

        elif evenement.type == pygame.MOUSEBUTTONDOWN and evenement.button == 1:
            position = resolution.souris(evenement.pos)
            if position is None:
                continue

            # Les clics sont convertis séparément dans le repère de chaque zone.
            layout = GameLayout.creer()
            local_cartes = position_locale(layout.cartes, position)
            if local_cartes is not None:
                for i in range(len(PERSONNAGES)):
                    if rectangle_carte(i).collidepoint(local_cartes):
                        choisi = i
                        jouer_clic()
                        break
                continue

            if layout.energie.collidepoint(position):
                continue  # la barre d'énergie n'est pas cliquable

            local_terrain = position_locale(layout.terrain, position)
            if local_terrain is None:
                continue
            x, y = position_camp_vers_terrain(local_terrain, mon_camp)
            client.poser(PERSONNAGES[choisi].nom, x, y)
            jouer_clic()

        elif evenement.type == pygame.VIDEORESIZE:
            resolution.actualiser(ecran)

    return en_cours, choisi, afficher_portee
