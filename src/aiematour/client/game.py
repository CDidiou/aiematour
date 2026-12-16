"""Point d'entrée de l'application Pygame.

Ce module orchestre configuration, fenêtre, contrôles, simulation et rendu.
Les fonctions de dessin et la traduction des événements vivent dans leurs
modules dédiés.
"""

import argparse
import logging
from collections.abc import Mapping
from typing import cast

import pygame

from aiematour.client.display import dessiner
from aiematour.client.controls import dernier_resultat_de_pose, traiter_evenements
from aiematour.client.resolution import Resolution
from aiematour.commun.timing import AccumulateurDePas
from aiematour.commun.terrain import HAUTEUR_PANNEAU, HAUTEUR_TERRAIN, LARGEUR_TERRAIN
from aiematour.config import app_config, logging_setup
from aiematour.config.config_models import AppConfig
from aiematour.resources.adaptateurs.audio_pygame import AdaptateurAudioPygame
from aiematour.resources.adaptateurs.pygame import AdaptateurPygame
from aiematour.resources.manager import GestionnaireRessources
from aiematour.server.game_manager import GestionnaireParties, SessionPartie
from aiematour.server.moteur.rules import NIVEAUX, REGLES_CHEAT, REGLES_NORMAL, Regles

log = logging.getLogger(__name__)

LARGEUR_MIN = 480
HAUTEUR_MIN = 600
HAUTEUR_FENETRE_BASE = HAUTEUR_TERRAIN + HAUTEUR_PANNEAU


def is_cheat_mode(config: AppConfig) -> bool:
    """Interrupteur de triche du solo local (`game.cheat` ou AIEMATOUR_CHEAT).

    Ne protège rien : l'autorisation réelle est vérifiée par le gestionnaire
    de parties (`session.cheat_mode`), pas par le client.
    """
    return bool(config.game.cheat)


def selectionner_regles(difficulte: str, config: AppConfig) -> Regles:
    """Sélectionne le profil de règles, en tenant compte du mode triche."""
    cheat_actif = is_cheat_mode(config)
    if cheat_actif:
        log.warning("Mode triche activé")
        return REGLES_CHEAT

    log.info("Mode normal activé")
    return NIVEAUX.get(difficulte, REGLES_NORMAL)


def creer_fenetre() -> pygame.Surface:
    """Initialise la fenêtre Pygame aux dimensions logiques de base."""
    largeur = max(LARGEUR_TERRAIN, LARGEUR_MIN)
    hauteur = max(HAUTEUR_FENETRE_BASE, HAUTEUR_MIN)
    ecran = pygame.display.set_mode((largeur, hauteur), pygame.RESIZABLE | pygame.SHOWN)
    pygame.display.set_caption("La Bataille des Tours")
    return ecran


def executer_boucle(
    ecran: pygame.Surface,
    surface_jeu: pygame.Surface,
    polices: tuple[pygame.font.Font, pygame.font.Font],
    images: Mapping[str, pygame.Surface],
    session: SessionPartie,
    regles: Regles,
    gestionnaire: GestionnaireParties,
    ressources: GestionnaireRessources,
)-> None:
    """Exécute la boucle interactive jusqu'à la fermeture de la fenêtre."""
    affichage_resolution = Resolution(LARGEUR_TERRAIN, HAUTEUR_FENETRE_BASE)
    choisi = 0
    afficher_portee = True
    horloge = pygame.time.Clock()
    accumulateur = AccumulateurDePas()  # le moteur avance par pas fixes de 20 Hz

    affichage_resolution.actualiser(ecran)
    resultat_action = None
    partie = session.partie
    dessiner(
        surface_jeu,
        polices,
        partie,
        choisi,
        images,
        resultat_action,
        session.camp,
        ressources.theme,
        afficher_portee=afficher_portee,
    )
    affichage_resolution.afficher(ecran, surface_jeu)
    pygame.display.flip()
    log.info("Début de la partie")

    en_cours = True
    issue_precedente = None     # et non pas: issue_precedente = partie.issue_pour(session.camp)
    while en_cours:
        pas_a_faire = accumulateur.pas_dus(horloge.tick(60) / 1000)
        en_cours, partie, choisi, nouveau_resultat, afficher_portee = (
            traiter_evenements(
                pygame.event.get(),
                session.partie,
                affichage_resolution,
                choisi,
                regles,
                ecran,
                gestionnaire=gestionnaire,
                session=session,
                ressources=ressources,
                afficher_portee=afficher_portee,
            )
        )
        # Un redémarrage remplace l'instance de Partie dans la session.
        partie = session.partie
        if nouveau_resultat is not None:
            resultat_action = nouveau_resultat

        for _ in range(pas_a_faire):
            gestionnaire.avancer(session.partie_id)
        partie = session.partie
        # Les poses sont jugées au tick : on affiche l'issue de la dernière.
        resultat_pose = dernier_resultat_de_pose(session)
        if resultat_pose is not None:
            resultat_action = resultat_pose
        issue = partie.issue_pour(session.camp)
        if issue in ("victoire", "defaite") and issue_precedente is None:
            nom_son = "victoire" if issue == "victoire" else "defaite"
            if nom_son in ressources.theme.sons:
                try:
                    ressources.son(nom_son).play()
                except Exception:
                    log.debug("Effet sonore %s indisponible", nom_son, exc_info=True)
        issue_precedente = issue
        dessiner(
            surface_jeu,
            polices,
            partie,
            choisi,
            images,
            resultat_action,
            session.camp,
            ressources.theme,
            afficher_portee=afficher_portee,
        )
        affichage_resolution.actualiser(ecran)
        affichage_resolution.afficher(ecran, surface_jeu)
        pygame.display.flip()

    log.info("Fin du jeu")


def main(difficulte: str = "normal") -> None:
    """Configure puis lance une partie Pygame."""
    log.info("Difficulté reçue : %s", difficulte)
    config = app_config.load_config()
    logging_setup.configure_logging(config.logging)
    regles = selectionner_regles(difficulte, config)

    gestionnaire = None
    session = None
    ressources = None
    try:
        pygame.init()
        ecran = creer_fenetre()
        surface_jeu = pygame.Surface((LARGEUR_TERRAIN, HAUTEUR_FENETRE_BASE))

        # Les adaptateurs Pygame sont propres à ce processus client.
        adaptateur_graphique = AdaptateurPygame()
        adaptateur_audio = AdaptateurAudioPygame()
        try:
            ressources = GestionnaireRessources(
                config.resources.subdir,
                config.display.theme,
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

        if "musique_jeu" in theme.sons:
            try:
                ressources.son("musique_jeu").play(-1)
            except Exception:
                log.warning("Musique du jeu indisponible", exc_info=True)

        gestionnaire = GestionnaireParties()
        # Le mode triche se déduit du profil de règles : `selectionner_regles`
        # renvoie REGLES_CHEAT si l'interrupteur est actif, et le gestionnaire
        # en fait alors une session de triche.
        session = gestionnaire.creer(difficulte, regles=regles)
        executer_boucle(
            ecran,
            surface_jeu,
            polices,
            images,
            session,
            regles,
            gestionnaire,
            ressources,
        )

    except Exception:
        log.exception("Erreur pendant l'exécution du jeu")
        raise

    finally:
        if gestionnaire is not None and session is not None:
            gestionnaire.detruire(session.partie_id)
        if ressources is not None:
            ressources.fermer()
        log.info("Fermeture de Pygame")
        pygame.display.quit()
        pygame.quit()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--difficulty", choices=NIVEAUX.keys(), default="normal")
    args = parser.parse_args()
    main(difficulte=args.difficulty)
