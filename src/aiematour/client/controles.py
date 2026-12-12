"""Traduction des événements Pygame en actions de jeu."""

from __future__ import annotations

import logging
from collections.abc import Iterable

import pygame

from aiematour.client.affichage import rectangle_carte
from aiematour.client.resolution import Resolution
from aiematour.commun.camp import Camp
from aiematour.commun.personnages import PERSONNAGES
from aiematour.resources.gestionnaire import GestionnaireRessources
from aiematour.server.game_manager import GestionnaireParties, SessionPartie
from aiematour.server.moteur.regles import Partie, Regles, ResultatAction

logger = logging.getLogger(__name__)


def traiter_evenements(
    evenements: Iterable[pygame.event.Event],
    partie: Partie,
    resolution: Resolution,
    choisi: int,
    regles: Regles,
    ecran: pygame.Surface,
    *,
    gestionnaire: GestionnaireParties | None = None,
    session: SessionPartie | None = None,
    ressources: GestionnaireRessources | None = None,
    camp: Camp = Camp.A,
    afficher_portee: bool = True,
    cheat_mode: bool = False,
) -> tuple[bool, Partie, int, ResultatAction | None, bool]:
    """Traite les événements et renvoie l'état et le résultat d'action.

    Retourne ``(continuer, partie, sélection, résultat_action)``. Le résultat
    vaut ``None`` lorsqu'aucune tentative de placement n'a eu lieu. Ce module
    ne dessine rien et ne fait pas progresser la simulation.
    """
    en_cours = True
    resultat_action = None

    def jouer_clic() -> None:
        if ressources is not None and "clic" in ressources.theme.sons:
            try:
                ressources.son("clic").play()
            except (pygame.error, OSError, RuntimeError):
                # Un effet d'interface ne doit jamais interrompre le jeu.
                logger.debug("Lecture du son de clic impossible", exc_info=True)

    for evenement in evenements:
        if evenement.type == pygame.QUIT:
            en_cours = False

        elif evenement.type == pygame.KEYDOWN:
            if evenement.key == pygame.K_ESCAPE:
                en_cours = False

            elif evenement.key == pygame.K_p and (
                evenement.mod & pygame.KMOD_CTRL
            ):  # à placer avant le pygame.K_p simple
                if gestionnaire is not None and session is not None:
                    # rajouter un if mode triche actif (via lecture du .env)
                    if cheat_mode:
                        gestionnaire.definir_pause(
                            session.partie_id, session.owner_token, not session.en_pause
                        )
                    else:
                        logger.info("Désolé tu n'as pas le droit de mettre en pause")

            elif evenement.key == pygame.K_p:
                afficher_portee = not afficher_portee
                jouer_clic()

            elif evenement.key == pygame.K_SPACE and partie.etat == "terminee":
                if gestionnaire is not None and session is not None:
                    session = gestionnaire.recommencer(
                        session.partie_id, session.owner_token
                    )
                    partie = session.partie
                else:
                    partie = Partie(regles=regles)

            elif pygame.K_1 <= evenement.key <= pygame.K_6:
                index = evenement.key - pygame.K_1
                if index < len(PERSONNAGES):
                    choisi = index

        elif evenement.type == pygame.MOUSEBUTTONDOWN and evenement.button == 1:
            position = resolution.souris(evenement.pos)
            if position is None:
                continue

            x, y = position
            for i in range(len(PERSONNAGES)):
                if rectangle_carte(i).collidepoint(position):
                    choisi = i
                    jouer_clic()
                    break
            else:
                # La validité de la position et les règles de placement
                # appartiennent au moteur, pas au contrôleur Pygame.
                if gestionnaire is not None and session is not None:
                    gestionnaire.programmer_poser(
                        session.partie_id,
                        session.owner_token,
                        PERSONNAGES[choisi].nom,
                        x,
                        y,
                    )
                    resultat_action = None  # pas l'id de commande
                    jouer_clic()
                else:
                    resultat_action = partie.poser_avec_resultat(
                        camp, PERSONNAGES[choisi].nom, x, y
                    )
                    jouer_clic()

        elif evenement.type == pygame.VIDEORESIZE:
            resolution.actualiser(ecran)

    return en_cours, partie, choisi, resultat_action, afficher_portee
