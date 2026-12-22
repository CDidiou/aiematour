"""Rendu des zones d'identité des joueurs et des cases de réaction."""

from __future__ import annotations

from dataclasses import dataclass
from typing import cast

import pygame

from aiematour.client.layout import HAUTEUR_ZONE_IDENTITE
from aiematour.client.rendering.emoji import (
    LIBELLES_REACTIONS,
    RenduEmoji,
    rendre_reaction,
)
from aiematour.common.reactions import REACTIONS
from aiematour.resources.theme import Theme

BLANC = (255, 255, 255)
FOND_IDENTITE = (40, 40, 55)
FOND_CASE_REACTION = (62, 70, 92)
HAUTEUR_EMOJI_CASE = 22
LARGEUR_CASE_REACTION = 36
HAUTEUR_CASE_REACTION = 30


@dataclass(frozen=True, slots=True)
class GeometrieReactions:
    """Deux cases fixes dans le repère local de l'identité basse."""

    largeur: int
    hauteur: int = HAUTEUR_ZONE_IDENTITE

    def case(self, index: int) -> pygame.Rect:
        if index not in (0, 1):
            raise IndexError(index)
        return pygame.Rect(
            self.largeur - (2 - index) * (LARGEUR_CASE_REACTION + 4) - 4,
            (self.hauteur - HAUTEUR_CASE_REACTION) // 2,
            LARGEUR_CASE_REACTION,
            HAUTEUR_CASE_REACTION,
        )

    def index_a(self, position: tuple[int, int]) -> int | None:
        for index in range(2):
            if self.case(index).collidepoint(position):
                return index
        return None


def _attribut_imbrique(objet: object, chemin: tuple[str, ...]) -> object | None:
    courant = objet
    for nom in chemin:
        if courant is None or not hasattr(courant, nom):
            return None
        courant = getattr(courant, nom)
    return courant


def _couleur(
    theme: Theme | None, *chemins: tuple[str, ...], defaut: tuple[int, int, int]
) -> tuple[int, int, int]:
    if theme is None:
        return defaut
    for chemin in chemins:
        valeur = _attribut_imbrique(theme, chemin)
        if valeur is not None:
            if hasattr(valeur, "rgb"):
                return cast(tuple[int, int, int], valeur.rgb)
            if isinstance(valeur, tuple) and len(valeur) == 3:
                return cast(tuple[int, int, int], valeur)
    return defaut


def dessiner_identite(
    surface: pygame.Surface,
    nom: str,
    role: str,
    police: pygame.font.Font,
    theme: Theme | None = None,
    *,
    afficher_reactions: bool = False,
    rendu_emoji: RenduEmoji | None = None,
) -> None:
    """Dessine une identité dans sa surface locale, origine (0, 0)."""
    fond = _couleur(
        theme,
        ("game", "hud", "surface"),
        ("interface", "fond_panneau"),
        defaut=FOND_IDENTITE,
    )
    couleur_texte = _couleur(
        theme, ("game", "hud", "texte"), ("general", "texte"), defaut=BLANC
    )
    surface.fill(fond)
    rendu = police.render(f"{role} : {nom}", True, couleur_texte)
    centre = (surface.get_width() // 2, surface.get_height() // 2)
    surface.blit(rendu, rendu.get_rect(center=centre))

    if afficher_reactions:
        geometrie = GeometrieReactions(surface.get_width(), surface.get_height())
        emoji = rendu_emoji or RenduEmoji(police, police, couleur_texte)
        for index, reaction in enumerate(REACTIONS):
            case = geometrie.case(index)
            pygame.draw.rect(surface, FOND_CASE_REACTION, case, border_radius=5)
            rendu = emoji.surface(reaction, HAUTEUR_EMOJI_CASE)
            surface.blit(rendu, rendu.get_rect(center=case.center))


__all__ = [
    "LIBELLES_REACTIONS",
    "GeometrieReactions",
    "dessiner_identite",
    "rendre_reaction",
]
