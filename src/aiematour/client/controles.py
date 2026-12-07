"""Traduction des événements Pygame en actions de jeu."""

import pygame

from aiematour.commun.camp import Camp
from aiematour.commun.personnages import PERSONNAGES
from aiematour.server.moteur.regles import Partie
from aiematour.client.affichage import rectangle_carte


def traiter_evenements(
    evenements,
    partie,
    resolution,
    choisi,
    regles,
    ecran,
    *,
    gestionnaire=None,
    session=None,
    camp=Camp.A,
):
    """Traite les événements et renvoie l'état et le résultat d'action.

    Retourne ``(continuer, partie, sélection, résultat_action)``. Le résultat
    vaut ``None`` lorsqu'aucune tentative de placement n'a eu lieu. Ce module
    ne dessine rien et ne fait pas progresser la simulation.
    """
    en_cours = True
    resultat_action = None

    for evenement in evenements:
        if evenement.type == pygame.QUIT:
            en_cours = False

        elif evenement.type == pygame.KEYDOWN:
            if evenement.key == pygame.K_ESCAPE:
                en_cours = False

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
                    break
            else:
                # La validité de la position et les règles de placement
                # appartiennent au moteur, pas au contrôleur Pygame.
                if gestionnaire is not None and session is not None:
                    resultat_action = gestionnaire.poser(
                        session.partie_id,
                        session.owner_token,
                        PERSONNAGES[choisi].nom,
                        x,
                        y,
                    )
                else:
                    resultat_action = partie.poser_avec_resultat(
                        camp, PERSONNAGES[choisi].nom, x, y
                    )

        elif evenement.type == pygame.VIDEORESIZE:
            resolution.actualiser(ecran)

    return en_cours, partie, choisi, resultat_action
