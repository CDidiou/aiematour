"""Orchestration du rendu des zones de l'écran de partie."""

from __future__ import annotations

from collections.abc import Mapping, Sequence

import pygame

from aiematour.client.effets import Effet
from aiematour.client.layout import GameLayout
from aiematour.client.rendering.champ import (
    couleur_theme,
    dessiner_champ,
    texte,
)
from aiematour.client.rendering.emoji import RenduEmoji
from aiematour.client.rendering.identity import dessiner_identite
from aiematour.client.rendering.panel import (
    dessiner_cartes,
    dessiner_energie,
    rectangle_carte,
)
from aiematour.client.view import VueJeu
from aiematour.common.actions import ResultatAction
from aiematour.resources.theme import Theme


def dessiner(
    surface_jeu: pygame.Surface,
    polices: tuple[pygame.font.Font, pygame.font.Font],
    vue: VueJeu,
    choisi: int,
    images: Mapping[str, pygame.Surface],
    resultat_action: ResultatAction | None = None,
    theme: Theme | None = None,
    afficher_portee: bool = True,
    aide_sortie: str = "Échap : retour au menu",
    nom_joueur: str = "Joueur",
    nom_adversaire: str = "Adversaire",
    effets: Sequence[Effet] = (),
    rendu_emoji: RenduEmoji | None = None,
) -> None:
    """Coordonne le dessin ; chaque rendu travaille dans son repère local."""
    layout = GameLayout.creer()
    identite_haute = surface_jeu.subsurface(layout.identite_haute)
    terrain = surface_jeu.subsurface(layout.terrain)
    energie = surface_jeu.subsurface(layout.energie)
    cartes = surface_jeu.subsurface(layout.cartes)
    identite_basse = surface_jeu.subsurface(layout.identite_basse)

    dessiner_identite(identite_haute, nom_adversaire, "Adversaire", polices[0], theme)
    dessiner_champ(
        terrain,
        vue,
        polices,
        images,
        theme,
        afficher_portee,
        resultat_action,
        aide_sortie,
        effets,
        rendu_emoji,
    )
    dessiner_energie(energie, vue, polices[0], theme)
    dessiner_cartes(cartes, vue, choisi, images, polices[0], theme)
    dessiner_identite(
        identite_basse,
        nom_joueur,
        "Joueur",
        polices[0],
        theme,
        afficher_reactions=True,
        rendu_emoji=rendu_emoji,
    )


__all__ = ["couleur_theme", "dessiner", "rectangle_carte", "texte"]
