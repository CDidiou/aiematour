from __future__ import annotations

import logging

import pygame

logger = logging.getLogger(__name__)


class Resolution:
    """Gère le passage entre l'espace logique et la fenêtre."""

    def __init__(self, LARGEUR_TERRAIN: int, HAUTEUR_FENETRE_BASE: int) -> None:
        self.LARGEUR_TERRAIN = LARGEUR_TERRAIN
        self.HAUTEUR_FENETRE_BASE = HAUTEUR_FENETRE_BASE

        self.zone = pygame.Rect(0, 0, LARGEUR_TERRAIN, HAUTEUR_FENETRE_BASE)
        self.echelle = 1.0

        self.taille_fenetre: tuple[int, int] | None = None
        self.surface_redimensionnee: pygame.Surface | None = None

    def actualiser(self, ecran: pygame.Surface) -> None:
        largeur, hauteur = ecran.get_size()

        if self.taille_fenetre == (largeur, hauteur):
            return

        self.taille_fenetre = (largeur, hauteur)

        self.echelle = min(
            largeur / self.LARGEUR_TERRAIN,
            hauteur / self.HAUTEUR_FENETRE_BASE,
        )

        largeur_jeu = round(self.LARGEUR_TERRAIN * self.echelle)
        hauteur_jeu = round(self.HAUTEUR_FENETRE_BASE * self.echelle)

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
        if not self.zone.collidepoint(position):
            return None

        x, y = position

        return (
            round((x - self.zone.x) / self.echelle),
            round((y - self.zone.y) / self.echelle),
        )
