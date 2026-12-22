from __future__ import annotations

import logging
import math

import pygame

from aiematour.client.layout import GameLayout

logger = logging.getLogger(__name__)


class Resolution:
    """Gère le passage entre l'espace logique et la fenêtre."""

    def __init__(self, largeur_logique: int, hauteur_logique: int) -> None:
        self.LARGEUR_LOGIQUE = largeur_logique
        self.HAUTEUR_LOGIQUE = hauteur_logique
        # Anciens noms, encore lus par certains écrans.
        self.LARGEUR_TERRAIN = largeur_logique
        self.HAUTEUR_FENETRE_BASE = hauteur_logique

        self.zone = pygame.Rect(0, 0, largeur_logique, hauteur_logique)
        self.echelle = 1.0

        self.taille_fenetre: tuple[int, int] | None = None
        self.surface_redimensionnee: pygame.Surface | None = None

    @classmethod
    def depuis_layout(cls, layout: GameLayout) -> Resolution:
        """Résolution de l'écran logique décrit par ``layout``."""
        return cls(layout.largeur, layout.hauteur)

    def actualiser(self, ecran: pygame.Surface) -> None:
        largeur, hauteur = ecran.get_size()

        if self.taille_fenetre == (largeur, hauteur):
            return

        self.taille_fenetre = (largeur, hauteur)

        self.echelle = min(
            largeur / self.LARGEUR_LOGIQUE,
            hauteur / self.HAUTEUR_LOGIQUE,
        )

        largeur_jeu = round(self.LARGEUR_LOGIQUE * self.echelle)
        hauteur_jeu = round(self.HAUTEUR_LOGIQUE * self.echelle)

        self.zone = pygame.Rect(
            (largeur - largeur_jeu) // 2,
            (hauteur - hauteur_jeu) // 2,
            largeur_jeu,
            hauteur_jeu,
        )

    def afficher(self, ecran: pygame.Surface, surface_jeu: pygame.Surface) -> None:
        ecran.fill((20, 20, 20))

        self.surface_redimensionnee = pygame.transform.smoothscale(
            surface_jeu,
            self.zone.size,
        )

        ecran.blit(self.surface_redimensionnee, self.zone.topleft)

    def souris(self, position: tuple[int, int]) -> tuple[int, int] | None:
        """Position dans l'écran logique, ou ``None`` hors de la zone de jeu.

        L'arrondi se fait vers le bas et le résultat est borné : il ne désigne
        jamais un pixel situé juste en dehors de l'écran logique.
        """
        if not self.zone.collidepoint(position):
            return None

        x, y = position

        return (
            min(math.floor((x - self.zone.x) / self.echelle), self.LARGEUR_LOGIQUE - 1),
            min(math.floor((y - self.zone.y) / self.echelle), self.HAUTEUR_LOGIQUE - 1),
        )
