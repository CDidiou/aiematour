"""Disposition de l'interface : la seule source des dimensions et des zones.

L'écran logique mesure ``LARGEUR_LOGIQUE`` pixels de large. Les zones se suivent
verticalement, sans trou ni chevauchement :

1. l'identité de l'adversaire ;
2. le terrain ;
3. la barre d'énergie ;
4. les cartes des personnages (avec les caractéristiques de la carte choisie) ;
5. l'identité du joueur ;
6. une zone de messages de debug, optionnelle.

L'énergie et les cartes sont deux zones distinctes, chacune avec son repère local ;
``panneau_bas`` n'est que leur réunion, pour qui a besoin des deux d'un seul tenant.

Ce module ne connaît ni Pygame (hors ``Rect``), ni la fenêtre réelle : la
transformation entre l'écran réel et l'écran logique est dans ``resolution``.
Le monde du jeu (dimensions du terrain, positions des tours) est dans
``common.terrain``.
"""

from __future__ import annotations

from dataclasses import dataclass

import pygame

from aiematour.common.terrain import HAUTEUR_TERRAIN, LARGEUR_TERRAIN

LARGEUR_LOGIQUE = LARGEUR_TERRAIN
HAUTEUR_ZONE_IDENTITE = 48
HAUTEUR_ENERGIE = 32
HAUTEUR_CARTES = 128
HAUTEUR_PANNEAU = HAUTEUR_ENERGIE + HAUTEUR_CARTES
HAUTEUR_ZONE_DEBUG = 48
HAUTEUR_CONTENU_PARTIE = HAUTEUR_TERRAIN + HAUTEUR_PANNEAU


@dataclass(frozen=True, slots=True)
class GameLayout:
    """Rectangles des zones de l'écran logique, chacun dans le repère de l'écran."""

    identite_haute: pygame.Rect
    terrain: pygame.Rect
    energie: pygame.Rect
    cartes: pygame.Rect
    identite_basse: pygame.Rect
    debug: pygame.Rect | None = None

    @classmethod
    def creer(cls, *, debug: bool = False) -> GameLayout:
        """Construit la disposition ; ``debug`` ajoute la zone de messages en bas."""
        y = 0
        zones: list[pygame.Rect] = []
        for hauteur in (
            HAUTEUR_ZONE_IDENTITE,
            HAUTEUR_TERRAIN,
            HAUTEUR_ENERGIE,
            HAUTEUR_CARTES,
            HAUTEUR_ZONE_IDENTITE,
        ):
            zones.append(pygame.Rect(0, y, LARGEUR_LOGIQUE, hauteur))
            y += hauteur
        zone_debug = (
            pygame.Rect(0, y, LARGEUR_LOGIQUE, HAUTEUR_ZONE_DEBUG) if debug else None
        )
        haute, terrain, energie, cartes, basse = zones
        return cls(haute, terrain, energie, cartes, basse, debug=zone_debug)

    @property
    def zones(self) -> tuple[pygame.Rect, ...]:
        """Toutes les zones présentes, de haut en bas."""
        base = (
            self.identite_haute,
            self.terrain,
            self.energie,
            self.cartes,
            self.identite_basse,
        )
        return base if self.debug is None else (*base, self.debug)

    @property
    def largeur(self) -> int:
        return LARGEUR_LOGIQUE

    @property
    def hauteur(self) -> int:
        """Hauteur de l'écran logique complet, zone de debug comprise."""
        return self.zones[-1].bottom

    @property
    def panneau_bas(self) -> pygame.Rect:
        """Énergie et cartes, d'un seul tenant (chacune a sa propre zone)."""
        return self.energie.union(self.cartes)

    @property
    def contenu_partie(self) -> pygame.Rect:
        """Terrain et panneau de commande, d'un seul tenant."""
        return self.terrain.union(self.panneau_bas)


def position_locale(
    rectangle: pygame.Rect, position: tuple[int, int]
) -> tuple[int, int] | None:
    """Position de ``position`` dans le repère local de ``rectangle``, ou ``None``."""
    if not rectangle.collidepoint(position):
        return None
    return (position[0] - rectangle.x, position[1] - rectangle.y)


__all__ = [
    "HAUTEUR_CARTES",
    "HAUTEUR_CONTENU_PARTIE",
    "HAUTEUR_ENERGIE",
    "HAUTEUR_PANNEAU",
    "HAUTEUR_ZONE_DEBUG",
    "HAUTEUR_ZONE_IDENTITE",
    "LARGEUR_LOGIQUE",
    "GameLayout",
    "position_locale",
]
