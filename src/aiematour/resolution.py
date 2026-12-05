import logging
import pygame

logger = logging.getLogger(__name__)


class Resolution:
    """Gère le passage entre l'espace logique et la fenêtre."""

    def __init__(self, largeur_base, hauteur_base):
        self.largeur_base = largeur_base
        self.hauteur_base = hauteur_base

        self.zone = pygame.Rect(0, 0, largeur_base, hauteur_base)
        self.echelle = 1.0

        self.taille_fenetre = None
        self.surface_redimensionnee = None

    def actualiser(self, ecran):
        largeur, hauteur = ecran.get_size()

        if self.taille_fenetre == (largeur, hauteur):
            return

        self.taille_fenetre = (largeur, hauteur)

        self.echelle = min(
            largeur / self.largeur_base,
            hauteur / self.hauteur_base,
        )

        largeur_jeu = round(self.largeur_base * self.echelle)
        hauteur_jeu = round(self.hauteur_base * self.echelle)

        self.zone = pygame.Rect(
            (largeur - largeur_jeu) // 2,
            (hauteur - hauteur_jeu) // 2,
            largeur_jeu,
            hauteur_jeu,
        )

    def afficher(self, ecran, surface_jeu):
        ecran.fill((20, 20, 20))

        self.surface_redimensionnee = pygame.transform.smoothscale(
            surface_jeu,
            self.zone.size,
        )

        ecran.blit(self.surface_redimensionnee, self.zone.topleft)

    def souris(self, position):
        if not self.zone.collidepoint(position):
            return None

        x, y = position

        return (
            round((x - self.zone.x) / self.echelle),
            round((y - self.zone.y) / self.echelle),
        )
