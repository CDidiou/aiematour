"""Point d'entrée de l'application Pygame.

Ce module orchestre configuration, fenêtre, contrôles, simulation et rendu.
Les fonctions de dessin et la traduction des événements vivent dans leurs
modules dédiés.
"""

import argparse
import logging

import pygame

from aiematour.client.affichage import dessiner, charger_images
from aiematour.client.controles import traiter_evenements
from aiematour.config import app_config, logging_setup
from aiematour.commun.temps import AccumulateurDePas
from aiematour.commun.terrain import LARGEUR_TERRAIN, HAUTEUR_TERRAIN, HAUTEUR_PANNEAU
from aiematour.server.moteur.regles import REGLES_CHEAT, REGLES_NORMAL, NIVEAUX
from aiematour.server.game_manager import GestionnaireParties, SessionPartie
from aiematour.client.resolution import Resolution

log = logging.getLogger(__name__)

LARGEUR_MIN = 480
HAUTEUR_MIN = 600
HAUTEUR_FENETRE_BASE = HAUTEUR_TERRAIN + HAUTEUR_PANNEAU


def selectionner_regles(difficulte, config):
    """Sélectionne le profil de règles, en tenant compte du mode triche."""
    cheat_actif = (
        config.cheat_keys.cheatkey is not None and config.cheat_keys.cheatkey == "Domi"
    )
    if cheat_actif:
        log.warning("Mode triche activé")
        return REGLES_CHEAT

    log.info("Mode normal activé")
    return NIVEAUX.get(difficulte, REGLES_NORMAL)


def creer_fenetre():
    """Initialise la fenêtre Pygame aux dimensions logiques de base."""
    largeur = max(LARGEUR_TERRAIN, LARGEUR_MIN)
    hauteur = max(HAUTEUR_FENETRE_BASE, HAUTEUR_MIN)
    ecran = pygame.display.set_mode((largeur, hauteur), pygame.RESIZABLE | pygame.SHOWN)
    pygame.display.set_caption("La Bataille des Tours")
    return ecran


def executer_boucle(
    ecran, surface_jeu, polices, images, session: SessionPartie, regles, gestionnaire
):
    """Exécute la boucle interactive jusqu'à la fermeture de la fenêtre."""
    affichage_resolution = Resolution(LARGEUR_TERRAIN, HAUTEUR_FENETRE_BASE)
    choisi = 0
    horloge = pygame.time.Clock()
    accumulateur = AccumulateurDePas()  # le moteur avance par pas fixes de 20 Hz

    affichage_resolution.actualiser(ecran)
    resultat_action = None
    partie = session.partie
    dessiner(
        surface_jeu, polices, partie, choisi, images, resultat_action, session.camp
    )
    affichage_resolution.afficher(ecran, surface_jeu)
    pygame.display.flip()
    log.info("Début de la partie")

    en_cours = True
    while en_cours:
        pas_a_faire = accumulateur.pas_dus(horloge.tick(60) / 1000)
        en_cours, partie, choisi, nouveau_resultat = traiter_evenements(
            pygame.event.get(),
            session.partie,
            affichage_resolution,
            choisi,
            regles,
            ecran,
            gestionnaire=gestionnaire,
            session=session,
        )
        # Un redémarrage remplace l'instance de Partie dans la session.
        partie = session.partie
        if nouveau_resultat is not None:
            resultat_action = nouveau_resultat

        for _ in range(pas_a_faire):
            gestionnaire.avancer(session.partie_id)
        partie = session.partie
        dessiner(
            surface_jeu, polices, partie, choisi, images, resultat_action, session.camp
        )
        affichage_resolution.actualiser(ecran)
        affichage_resolution.afficher(ecran, surface_jeu)
        pygame.display.flip()

    log.info("Fin du jeu")


def main(difficulte="normal"):
    """Configure puis lance une partie Pygame."""
    log.info("Difficulté reçue : %s", difficulte)
    config = app_config.load_config()
    logging_setup.configure_logging(config.logging)
    regles = selectionner_regles(difficulte, config)

    gestionnaire = None
    session = None
    try:
        pygame.init()
        ecran = creer_fenetre()
        surface_jeu = pygame.Surface((LARGEUR_TERRAIN, HAUTEUR_FENETRE_BASE))
        polices = (pygame.font.Font(None, 20), pygame.font.Font(None, 36))
        images = charger_images(config.resource.resource_dir)
        gestionnaire = GestionnaireParties()
        session = gestionnaire.creer(difficulte, regles=regles)
        executer_boucle(
            ecran, surface_jeu, polices, images, session, regles, gestionnaire
        )

    except Exception:
        log.exception("Erreur pendant l'exécution du jeu")
        raise

    finally:
        if gestionnaire is not None and session is not None:
            gestionnaire.detruire(session.partie_id)
        log.info("Fermeture de Pygame")
        pygame.display.quit()
        pygame.quit()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--difficulty", choices=NIVEAUX.keys(), default="normal")
    args = parser.parse_args()
    main(difficulte=args.difficulty)
