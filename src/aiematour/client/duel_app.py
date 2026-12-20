"""Processus de jeu d'une session réseau : fenêtre, boucle et écrans.

Lancé par le menu (``--mode heberger|rejoindre``). Ce processus porte tout le
parcours du joueur (voir ``session_duel``) : une seule liaison au serveur, donc
une seule identité, du salon à la partie et retour. Quand il s'arrête, la
session se ferme et, côté hébergeur, le serveur local avec elle.
"""

from __future__ import annotations

import logging
from collections.abc import Iterable, Mapping
from typing import Any

import pygame

from aiematour.client.controls import traiter_evenements
from aiematour.client.display import dessiner
from aiematour.client.ecrans_duel import (
    AIDE_SORTIE_DUEL,
    Bouton,
    dessiner_session,
    dessiner_surcouche_partie,
    traiter_evenements_session,
)
from aiematour.client.game import (
    HAUTEUR_FENETRE_BASE,
    contexte_graphique,
    jouer_musique,
    son_de_fin,
)
from aiematour.client.parametres_duel import (
    MODE_HEBERGER,
    MODE_REJOINDRE,
    MODE_SOLO,
    PORT_PAR_DEFAUT,
    ModeDuel,
)
from aiematour.client.resolution import Resolution
from aiematour.client.session_duel import Phase, SessionDuel
from aiematour.client.statistiques_solo import enregistrer_resultat
from aiematour.client.view import Issue
from aiematour.common.actions import ResultatAction
from aiematour.common.terrain import LARGEUR_TERRAIN
from aiematour.config import app_config, logging_setup
from aiematour.resources.manager import GestionnaireRessources

log = logging.getLogger(__name__)


def evenements_de_partie(
    evenements: Iterable[pygame.event.Event],
    session: SessionDuel,
    confirmation: bool,
) -> tuple[list[pygame.event.Event], bool]:
    """Réserve Échap et Entrée à la sortie de partie ; rend le reste au terrain.

    Échap sur une partie finie revient au salon ; sur une partie en cours il
    demande confirmation (abandonner, c'est perdre). Pendant la confirmation,
    seule la fermeture de la fenêtre atteint encore le terrain.
    """
    restants: list[pygame.event.Event] = []
    for evenement in evenements:
        if session.phase is not Phase.PARTIE:
            break  # on vient de quitter la partie : le reste n'est plus pour elle
        touche = evenement.key if evenement.type == pygame.KEYDOWN else None
        if touche == pygame.K_ESCAPE:
            if session.partie_terminee:
                session.quitter_partie()
            else:
                confirmation = not confirmation
        elif touche in (pygame.K_RETURN, pygame.K_KP_ENTER) and confirmation:
            session.quitter_partie()
            confirmation = False
        elif not confirmation or evenement.type == pygame.QUIT:
            restants.append(evenement)
    return restants, confirmation


def executer_duel(
    ecran: pygame.Surface,
    surface_jeu: pygame.Surface,
    polices: tuple[pygame.font.Font, pygame.font.Font],
    images: Mapping[str, pygame.Surface],
    session: SessionDuel,
    ressources: GestionnaireRessources,
) -> None:
    """Boucle de la fenêtre : écran de session ou terrain selon ``session.phase``.

    Ne bloque jamais sur le réseau : la session avance à chaque image. La boucle
    s'arrête sur fermeture de la fenêtre ou « retour au menu » ; la fermeture de
    la session revient à l'appelant.
    """
    resolution = Resolution(LARGEUR_TERRAIN, HAUTEUR_FENETRE_BASE)
    resolution.actualiser(ecran)
    horloge = pygame.time.Clock()
    boutons: list[Bouton] = []
    choisi, afficher_portee, confirmation = 0, True, False
    resultat_action: ResultatAction | None = None
    issue_precedente: Issue | None = None
    musique = False
    log.info("Début de la session %s", "solo" if session.mode_solo else "duel")

    en_cours = True
    while en_cours:
        ecoule = horloge.tick(60) / 1000
        evenements = pygame.event.get()
        partie = session.partie if session.phase is Phase.PARTIE else None
        if partie is not None:
            restants, confirmation = evenements_de_partie(
                evenements, session, confirmation
            )
            vue_evenements = partie.vue() if session.partie is not None else None
            if session.partie is not None and vue_evenements is not None:
                en_cours, choisi, afficher_portee = traiter_evenements(
                    restants,
                    session.partie,
                    resolution,
                    choisi,
                    ecran,
                    ressources=ressources,
                    afficher_portee=afficher_portee,
                    mon_camp=vue_evenements.mon_camp,
                )
        else:
            confirmation = False
            en_cours = traiter_evenements_session(
                evenements, session, resolution, boutons
            )

        session.mettre_a_jour(ecoule)

        partie = session.partie if session.phase is Phase.PARTIE else None
        if (partie is not None) != musique:
            musique = partie is not None
            jouer_musique(ressources, active=musique)
        vue = partie.vue() if partie is not None else None
        if partie is not None and vue is not None:
            resultats = partie.retirer_resultats()
            if resultats:
                resultat_action = resultats[-1]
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
                aide_sortie=AIDE_SORTIE_DUEL,
            )
            dessiner_surcouche_partie(
                surface_jeu,
                polices,
                session,
                confirmation_abandon=confirmation,
                theme=ressources.theme,
            )
        else:
            resultat_action, issue_precedente = None, None
            souris = resolution.souris(pygame.mouse.get_pos())
            boutons = dessiner_session(
                surface_jeu, polices, session, ressources.theme, souris
            )
        resolution.actualiser(ecran)
        resolution.afficher(ecran, surface_jeu)
        pygame.display.flip()

    log.info("Fin de la session %s", "solo" if session.mode_solo else "duel")


def _enregistrer_resultat_solo(resultat: dict[str, Any]) -> None:
    """Cumule chaque partie solo terminée (le salon en enchaîne plusieurs)."""
    enregistrer_resultat(resultat)


def main_duel(
    mode: ModeDuel,
    pseudo: str,
    hote: str | None = None,
    port: int | None = None,
    difficulte: str = "normal",
) -> None:
    """Ouvre la fenêtre et mène une session réseau jusqu'à sa fin."""
    config = app_config.load_config()
    preferences = app_config.load_user_config()
    logging_setup.configure_logging(config.logging)

    if mode == MODE_SOLO:
        if not hote:
            raise ValueError("Le solo réseau demande l'adresse du serveur.")
        # Le serveur reste l'autorité : le client ne transmet que la difficulté
        # demandée et le serveur refuse lui-même le mode triche s'il est interdit.
        difficulte_serveur = "cheat" if preferences.game.cheat else difficulte
        session = SessionDuel.solo(
            pseudo,
            hote,
            port or 8766,
            difficulte=difficulte_serveur,
            sur_resultat=_enregistrer_resultat_solo,
        )
    elif mode == MODE_HEBERGER:
        session = SessionDuel.heberger(
            pseudo, PORT_PAR_DEFAUT if port is None else port
        )
    elif mode == MODE_REJOINDRE:
        if not hote:
            raise ValueError("Rejoindre demande l'adresse de l'hôte.")
        session = SessionDuel.rejoindre(pseudo, hote, port or PORT_PAR_DEFAUT)
    else:
        raise ValueError(f"Mode de duel inconnu : {mode}")

    try:
        with contexte_graphique(config, preferences) as graphique:
            executer_duel(
                graphique.ecran,
                graphique.surface_jeu,
                graphique.polices,
                graphique.images,
                session,
                graphique.ressources,
            )
    except Exception:
        log.exception("Erreur pendant le duel")
        raise
    finally:
        session.fermer()  # hôte historique : arrête aussi son serveur local


__all__ = ["evenements_de_partie", "executer_duel", "main_duel"]
