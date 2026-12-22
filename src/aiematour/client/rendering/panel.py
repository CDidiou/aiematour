"""Rendu des zones de commande : la barre d'énergie et les cartes.

Chaque fonction reçoit la surface locale de sa zone (``layout.energie`` ou
``layout.cartes``) et dessine dans son repère, origine (0, 0).
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import cast

import pygame

from aiematour.client.layout import HAUTEUR_CARTES, LARGEUR_LOGIQUE
from aiematour.client.view import VueJeu
from aiematour.common.characters import PERSONNAGES
from aiematour.resources.theme import Theme

BLANC = (255, 255, 255)
FOND_PANNEAU = (40, 40, 55)


def _attribut_imbrique(objet: object, chemin: tuple[str, ...]) -> object | None:
    courant = objet
    for nom in chemin:
        if courant is None or not hasattr(courant, nom):
            return None
        courant = getattr(courant, nom)
    return courant


def _rgb(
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


def _texte(
    surface: pygame.Surface,
    police: pygame.font.Font,
    contenu: str,
    x: int,
    y: int,
    theme: Theme | None,
) -> None:
    couleur = _rgb(theme, ("game", "hud", "texte"), ("general", "texte"), defaut=BLANC)
    rendu = police.render(contenu, True, couleur)
    surface.blit(rendu, rendu.get_rect(center=(x, y)))


def _afficher_image(
    surface: pygame.Surface,
    image: pygame.Surface,
    centre: tuple[int, int],
    taille: int,
) -> None:
    echelle = taille / max(image.get_size())
    dimensions = [max(1, round(cote * echelle)) for cote in image.get_size()]
    reduite = pygame.transform.smoothscale(image, dimensions)
    surface.blit(reduite, reduite.get_rect(center=centre))


def rectangle_carte(index: int) -> pygame.Rect:
    """Rectangle d'une carte dans le repère local de la zone des cartes."""
    if not 0 <= index < len(PERSONNAGES):
        raise IndexError(index)
    marge = 3
    largeur_carte = (LARGEUR_LOGIQUE - 2 * marge) // len(PERSONNAGES)
    return pygame.Rect(marge + index * largeur_carte, 0, largeur_carte - 6, 70)


def rectangle_energie() -> pygame.Rect:
    """Rectangle de la barre d'énergie dans le repère local de la zone d'énergie."""
    marge = 10
    return pygame.Rect(marge, 8, LARGEUR_LOGIQUE - 2 * marge, 18)


def _fond(surface: pygame.Surface, theme: Theme | None) -> None:
    surface.fill(
        _rgb(
            theme,
            ("game", "hud", "surface"),
            ("interface", "fond_panneau"),
            defaut=FOND_PANNEAU,
        )
    )


def dessiner_energie(
    surface: pygame.Surface,
    vue: VueJeu,
    police: pygame.font.Font,
    theme: Theme | None = None,
) -> None:
    """Dessine la barre d'énergie dans sa surface locale, origine (0, 0)."""
    _fond(surface, theme)
    zone = rectangle_energie()
    pygame.draw.rect(
        surface,
        _rgb(
            theme,
            ("game", "hud", "energie"),
            ("interface", "barre_energie"),
            defaut=(200, 70, 210),
        ),
        (zone.x, zone.y, zone.width * vue.energie / vue.energie_max, zone.height),
    )
    _texte(
        surface,
        police,
        f"Énergie {int(vue.energie)}/{vue.energie_max:g}",
        surface.get_width() // 2,
        zone.centery,
        theme,
    )


def dessiner_cartes(
    surface: pygame.Surface,
    vue: VueJeu,
    choisi: int,
    images: Mapping[str, pygame.Surface],
    police: pygame.font.Font,
    theme: Theme | None = None,
) -> None:
    """Dessine les cartes et les caractéristiques du personnage choisi.

    La surface est la zone des cartes, origine (0, 0).
    """
    _fond(surface, theme)
    for index, personnage in enumerate(PERSONNAGES):
        carte = rectangle_carte(index)
        pygame.draw.rect(surface, personnage.couleur, carte, border_radius=6)
        if index == choisi:
            pygame.draw.rect(
                surface,
                _rgb(
                    theme,
                    ("game", "selection"),
                    ("interface", "selection"),
                    defaut=(255, 230, 0),
                ),
                carte,
                4,
                border_radius=6,
            )

        cout = vue.couts[personnage.nom]
        if personnage.nom in images:
            _texte(surface, police, personnage.nom, carte.centerx, carte.y + 10, theme)
            _afficher_image(
                surface, images[personnage.nom], (carte.centerx, carte.y + 37), 38
            )
            _texte(
                surface,
                police,
                f"{index + 1} - Coût {cout:g}",
                carte.centerx,
                carte.y + 61,
                theme,
            )
        else:
            _texte(surface, police, personnage.nom, carte.centerx, carte.y + 18, theme)
            _texte(
                surface, police, f"Coût {cout:g}", carte.centerx, carte.y + 40, theme
            )
            _texte(
                surface,
                police,
                f"Touche {index + 1}",
                carte.centerx,
                carte.y + 58,
                theme,
            )

    personnage = PERSONNAGES[choisi]
    _texte(
        surface,
        police,
        f"{personnage.nom} : fort contre {personnage.fort_contre}, "
        f"faible contre {personnage.faible_contre}",
        surface.get_width() // 2,
        HAUTEUR_CARTES - 13,
        theme,
    )


__all__ = [
    "dessiner_cartes",
    "dessiner_energie",
    "rectangle_carte",
    "rectangle_energie",
]
