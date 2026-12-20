"""Application Pygame : une fenêtre, une boucle, des écrans qui s'enchaînent.

Le menu, la saisie des coordonnées du serveur et la session (salon, partie) sont
des écrans d'un même processus et d'une même fenêtre. La boucle ne fait que
déléguer à l'écran courant ; une transition (``aller_a``, ``retour_accueil``,
``quitter``) est appliquée entre deux images, jamais au milieu d'une.

Un écran suit ce cycle : ``entrer``, puis à chaque image ``traiter_evenements``,
``mettre_a_jour`` et ``dessiner``, enfin ``quitter``. Il ne connaît du reste de
l'application que ce que celle-ci lui expose (ressources, résolution, navigation).
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from typing import Protocol

import pygame

from aiematour.client.ecran_session import EcranSession
from aiematour.client.game import (
    HAUTEUR_FENETRE_BASE,
    ContexteGraphique,
    contexte_graphique,
)
from aiematour.client.resolution import Resolution
from aiematour.client.session_duel import SessionDuel
from aiematour.common.terrain import LARGEUR_TERRAIN
from aiematour.config import app_config, logging_setup
from aiematour.config.config_models import AppConfig, UserConfig

log = logging.getLogger(__name__)

IMAGES_PAR_SECONDE = 60


class Ecran(Protocol):
    """Contrat d'un écran de l'application."""

    def entrer(self) -> None: ...

    def traiter_evenements(self, evenements: list[pygame.event.Event]) -> None: ...

    def mettre_a_jour(self, ecoule: float) -> None: ...

    def dessiner(self, surface: pygame.Surface) -> None: ...

    def quitter(self) -> None: ...


FabriqueAccueil = Callable[["Application"], Ecran]


class Application:
    """Fenêtre, services partagés et navigation entre écrans."""

    def __init__(
        self,
        graphique: ContexteGraphique,
        config: AppConfig,
        preferences: UserConfig,
        fabrique_accueil: FabriqueAccueil,
    ) -> None:
        self.config = config
        self.preferences = preferences
        self.ecran_fenetre = graphique.ecran
        self.surface_jeu = graphique.surface_jeu
        self.polices = graphique.polices
        self.images = graphique.images
        self.ressources = graphique.ressources
        self.resolution = Resolution(LARGEUR_TERRAIN, HAUTEUR_FENETRE_BASE)
        self._fabrique_accueil = fabrique_accueil
        self._courant: Ecran | None = None
        self._suivant: Ecran | None = None
        self._en_cours = True

    # -- Navigation -----------------------------------------------------------------

    @property
    def ecran_courant(self) -> Ecran | None:
        return self._courant

    @property
    def en_cours(self) -> bool:
        return self._en_cours

    def aller_a(self, ecran: Ecran) -> None:
        """Demande l'affichage de ``ecran`` à la prochaine image."""
        self._suivant = ecran

    def retour_accueil(self) -> None:
        self.recharger_preferences()
        self.aller_a(self._fabrique_accueil(self))

    def ouvrir_session(self, session: SessionDuel) -> None:
        """Affiche le salon et la partie d'une session réseau."""
        self.aller_a(
            EcranSession(
                session,
                ecran_fenetre=self.ecran_fenetre,
                polices=self.polices,
                images=self.images,
                ressources=self.ressources,
                resolution=self.resolution,
                retour_menu=self.retour_accueil,
                fermer_application=self.quitter,
            )
        )

    def quitter(self) -> None:
        self._en_cours = False

    def recharger_preferences(self) -> None:
        try:
            self.preferences = app_config.load_user_config()
        except Exception:
            log.warning("Préférences illisibles ; valeurs précédentes", exc_info=True)

    # -- Boucle ---------------------------------------------------------------------

    def _appliquer_transition(self) -> None:
        suivant, self._suivant = self._suivant, None
        if suivant is None:
            return
        if self._courant is not None:
            self._courant.quitter()
        self._courant = suivant
        suivant.entrer()

    def une_image(self, ecoule: float, evenements: list[pygame.event.Event]) -> None:
        """Fait vivre l'écran courant d'une image (sans horloge ni affichage)."""
        self._appliquer_transition()
        ecran = self._courant
        if ecran is None:
            return
        if any(e.type == pygame.VIDEORESIZE for e in evenements):
            self.resolution.actualiser(self.ecran_fenetre)
        ecran.traiter_evenements(evenements)
        if self._suivant is not None or not self._en_cours:
            return  # l'écran a demandé une transition : on ne le redessine pas
        ecran.mettre_a_jour(ecoule)
        ecran.dessiner(self.surface_jeu)

    def executer(self) -> None:
        """Boucle principale, jusqu'à ``quitter`` ; l'écran courant est refermé."""
        horloge = pygame.time.Clock()
        self.resolution.actualiser(self.ecran_fenetre)
        self.aller_a(self._fabrique_accueil(self))
        try:
            while self._en_cours:
                ecoule = horloge.tick(IMAGES_PAR_SECONDE) / 1000
                self.une_image(ecoule, pygame.event.get())
                self.resolution.actualiser(self.ecran_fenetre)
                self.resolution.afficher(self.ecran_fenetre, self.surface_jeu)
                pygame.display.flip()
        finally:
            if self._courant is not None:
                self._courant.quitter()
                self._courant = None


def main() -> None:
    """Ouvre la fenêtre et lance le menu Pygame."""
    from aiematour.client.ecrans_menu import EcranAccueil

    config = app_config.load_config()
    preferences = app_config.load_user_config()
    logging_setup.configure_logging(config.logging)
    log.info("Ouverture de l'application")
    try:
        with contexte_graphique(config, preferences) as graphique:
            Application(graphique, config, preferences, EcranAccueil).executer()
    except Exception:
        log.exception("Erreur dans l'application")
        raise


__all__ = ["Application", "Ecran", "main"]
