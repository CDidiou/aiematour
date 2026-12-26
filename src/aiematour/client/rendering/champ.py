"""Rendu du terrain dans son repère local (``LARGEUR_TERRAIN`` × ``HAUTEUR_TERRAIN``)."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import replace
from typing import cast

import pygame

from aiematour.client.effets import Effet, Origine
from aiematour.client.rendering.emoji import RenduEmoji
from aiematour.client.view import SoldatVue, TourVue, VueJeu
from aiematour.common.actions import ResultatAction
from aiematour.common.camp import Camp
from aiematour.common.characters import PAR_NOM
from aiematour.common.terrain import (
    CENTRE_X,
    HAUTEUR_TERRAIN,
    LARGEUR_TERRAIN,
    RIVIERE_Y_MAX,
    RIVIERE_Y_MIN,
)
from aiematour.resources.theme import Theme

BLANC, NOIR = (255, 255, 255), (20, 20, 20)
BLEU, ROUGE = (50, 110, 230), (220, 60, 60)
AIDE_SORTIE_SOLO = "Échap : retour au menu"

# Effets d'emoji : hauteur de l'emoji, point de départ et trajet, en pixels du terrain.
HAUTEUR_EMOJI_EFFET = 40
MARGE_EFFET = 36
DISTANCE_EFFET = 150
ECART_COLONNES_EFFET = 64
FIN_PLEINE_OPACITE = 0.6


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
    """Convertit une couleur du thème en RGB, avec repli sur `defaut`."""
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


def _alpha(theme: Theme | None, nom: str, defaut: int) -> int:
    """Récupère une valeur alpha dans `theme.game.effets` (ou `theme.effets`)."""
    if theme is None:
        return defaut
    valeur = _attribut_imbrique(theme, ("game", "effets", nom))
    if valeur is None:
        valeur = _attribut_imbrique(theme, ("effets", nom))
    return int(cast(int, valeur)) if valeur is not None else defaut


couleur_theme = _rgb  # couleur d'un thème avec repli : pour les écrans hors terrain


def couleur_camp(
    camp: Camp, mon_camp: Camp, theme: Theme | None = None
) -> tuple[int, int, int]:
    """Couleur du camp du spectateur et de l'adversaire selon `camp`."""
    est_mon_camp = camp is mon_camp
    camp_effectif = mon_camp if est_mon_camp else camp
    if camp_effectif is Camp.A:
        chemin_principal = ("game", "terrain", "camp_a")
        chemin_secours = ("camps", "bleu")
        defaut = BLEU
    else:
        chemin_principal = ("game", "terrain", "camp_b")
        chemin_secours = ("camps", "rouge")
        defaut = ROUGE
    return _rgb(theme, chemin_principal, chemin_secours, defaut=defaut)


def _dessiner_fin_partie(
    ecran: pygame.Surface,
    polices: tuple[pygame.font.Font, pygame.font.Font],
    titre: str,
    couleur_titre: tuple[int, int, int],
    theme: Theme | None = None,
    aide_sortie: str = AIDE_SORTIE_SOLO,
) -> None:
    """Affiche le panneau central de fin de partie (victoire, défaite ou égalité)."""
    petite, grande = polices

    centre_x = LARGEUR_TERRAIN // 2
    centre_y = HAUTEUR_TERRAIN // 2

    largeur = min(400, LARGEUR_TERRAIN - 40)
    hauteur = 140

    zone = pygame.Rect(
        centre_x - largeur // 2,
        centre_y - hauteur // 2,
        largeur,
        hauteur,
    )

    pygame.draw.rect(
        ecran,
        _rgb(
            theme,
            ("game", "hud", "surface"),
            ("interface", "fond_panneau"),
            defaut=NOIR,
        ),
        zone,
        border_radius=12,
    )

    texte(
        ecran,
        grande,
        titre,
        centre_x,
        centre_y - 25,
        couleur_titre,
        theme=theme,
    )

    texte(
        ecran,
        petite,
        aide_sortie,
        centre_x,
        centre_y + 30,
        theme=theme,
    )


def dessiner_victoire(
    ecran: pygame.Surface,
    polices: tuple[pygame.font.Font, pygame.font.Font],
    theme: Theme | None = None,
    aide_sortie: str = AIDE_SORTIE_SOLO,
) -> None:
    _dessiner_fin_partie(
        ecran,
        polices,
        "VICTOIRE !",
        _rgb(
            theme,
            ("game", "resultats", "victoire"),
            ("resultats", "victoire"),
            defaut=(255, 220, 0),
        ),
        theme,
        aide_sortie,
    )


def dessiner_defaite(
    ecran: pygame.Surface,
    polices: tuple[pygame.font.Font, pygame.font.Font],
    theme: Theme | None = None,
    aide_sortie: str = AIDE_SORTIE_SOLO,
) -> None:
    _dessiner_fin_partie(
        ecran,
        polices,
        "DÉFAITE !",
        _rgb(
            theme,
            ("game", "resultats", "defaite"),
            ("resultats", "defaite"),
            defaut=(220, 80, 80),
        ),
        theme,
        aide_sortie,
    )


def dessiner_egalite(
    ecran: pygame.Surface,
    polices: tuple[pygame.font.Font, pygame.font.Font],
    theme: Theme | None = None,
    aide_sortie: str = AIDE_SORTIE_SOLO,
) -> None:
    _dessiner_fin_partie(
        ecran,
        polices,
        "ÉGALITÉ",
        _rgb(
            theme,
            ("game", "resultats", "egalite"),
            ("resultats", "egalite"),
            defaut=(220, 220, 220),
        ),
        theme,
        aide_sortie,
    )


def dessiner_portee(
    ecran: pygame.Surface,
    x: float,
    y: float,
    rayon: float,
    couleur: tuple[int, int, int],
    theme: Theme | None = None,
) -> None:
    surface = pygame.Surface((rayon * 2, rayon * 2), pygame.SRCALPHA)

    alpha = _alpha(theme, "portee_alpha", 45)
    alpha_contour = _alpha(theme, "contour_portee_alpha", 120)
    pygame.draw.circle(surface, (*couleur, alpha), (rayon, rayon), rayon)
    pygame.draw.circle(surface, (*couleur, alpha_contour), (rayon, rayon), rayon, 2)

    ecran.blit(surface, (int(x - rayon), int(y - rayon)))


def afficher_image(
    ecran: pygame.Surface, image: pygame.Surface, centre: tuple[int, int], taille: int
) -> None:
    """Dessine l'image dans un carré de côté `taille`, sans la déformer."""
    echelle = taille / max(image.get_size())
    dimensions = [max(1, round(c * echelle)) for c in image.get_size()]
    reduite = pygame.transform.smoothscale(image, dimensions)
    ecran.blit(reduite, reduite.get_rect(center=centre))


def _sprite_tour(images: Mapping[str, pygame.Surface]) -> pygame.Surface | None:
    if not images:
        return None
    for cle in ("tour", "Tour"):
        if cle in images:
            return images[cle]
    return None


def texte(
    ecran: pygame.Surface,
    police: pygame.font.Font,
    contenu: str,
    x: int,
    y: int,
    couleur: tuple[int, int, int] | None = None,
    theme: Theme | None = None,
) -> None:
    if couleur is None:
        couleur = _rgb(
            theme, ("game", "hud", "texte"), ("general", "texte"), defaut=BLANC
        )
    image = police.render(contenu, True, couleur)
    ecran.blit(image, image.get_rect(center=(x, y)))


def barre_vie(
    ecran: pygame.Surface,
    objet: TourVue | SoldatVue,
    largeur: int,
    y: float,
    mon_camp: Camp = Camp.A,
    theme: Theme | None = None,
) -> None:
    x = objet.x - largeur / 2

    pygame.draw.rect(ecran, NOIR, (x, y, largeur, 6))

    ratio = 0.0
    if objet.pv_max > 0:
        ratio = max(0, min(1, objet.pv / objet.pv_max))

    couleur = couleur_camp(objet.camp, mon_camp, theme)

    pygame.draw.rect(
        ecran,
        couleur,
        (x, y, largeur * ratio, 6),
    )


def position_terrain_vers_camp(
    position: tuple[int, int], camp: Camp
) -> tuple[int, int]:
    """Convertit un point du terrain monde vers le repère du joueur."""
    x, y = position
    if camp is Camp.B:
        return LARGEUR_TERRAIN - 1 - x, HAUTEUR_TERRAIN - 1 - y
    return x, y


def position_camp_vers_terrain(
    position: tuple[int, int], camp: Camp
) -> tuple[int, int]:
    """Inverse la rotation d'affichage pour retrouver les coordonnées monde."""
    # Une rotation de 180° est sa propre inverse. Les fonctions restent
    # distinctes pour rendre explicite le sens de conversion des clics.
    return position_terrain_vers_camp(position, camp)


def _tourner(vue: VueJeu) -> VueJeu:
    """Vue tournée de 180° : seules les positions changent, pas les dessins."""

    def point(x: float, y: float) -> tuple[float, float]:
        return LARGEUR_TERRAIN - x, HAUTEUR_TERRAIN - y

    return replace(
        vue,
        tours=tuple(
            replace(t, x=LARGEUR_TERRAIN - t.x, y=HAUTEUR_TERRAIN - t.y)
            for t in vue.tours
        ),
        soldats=tuple(
            replace(s, x=LARGEUR_TERRAIN - s.x, y=HAUTEUR_TERRAIN - s.y)
            for s in vue.soldats
        ),
        tirs=tuple(
            replace(t, depart=point(*t.depart), arrivee=point(*t.arrivee))
            for t in vue.tirs
        ),
    )


def position_effet(effet: Effet) -> tuple[int, int]:
    """Centre de l'effet dans le repère local du terrain, selon son âge.

    Mon emoji part du bas du terrain et monte ; celui de l'adversaire part du
    haut et s'éloigne de son bord. Le camp B n'inverse rien : l'écran de chaque
    joueur le montre déjà de son point de vue.
    """
    distance = DISTANCE_EFFET * (1 - (1 - effet.progression) ** 2)  # ralentit
    x = CENTRE_X + (effet.colonne - 1) * ECART_COLONNES_EFFET
    if effet.origine is Origine.MOI:
        return x, round(HAUTEUR_TERRAIN - MARGE_EFFET - distance)
    return x, round(MARGE_EFFET + distance)


def opacite_effet(effet: Effet) -> int:
    """Opacité de l'effet (0 à 255) : pleine d'abord, puis il s'estompe."""
    progression = effet.progression
    if progression <= FIN_PLEINE_OPACITE:
        return 255
    return round(
        255 * (1 - (progression - FIN_PLEINE_OPACITE) / (1 - FIN_PLEINE_OPACITE))
    )


def dessiner_effets(
    surface: pygame.Surface, effets: Sequence[Effet], rendu_emoji: RenduEmoji
) -> None:
    """Dessine les effets d'emoji : une fonction pure de leur âge, sans état."""
    for effet in effets:
        opacite = opacite_effet(effet)
        if opacite <= 0:
            continue
        image = rendu_emoji.surface(effet.emoji, HAUTEUR_EMOJI_EFFET).copy()
        image.set_alpha(opacite)
        surface.blit(image, image.get_rect(center=position_effet(effet)))


def dessiner_champ(
    surface: pygame.Surface,
    vue: VueJeu,
    polices: tuple[pygame.font.Font, pygame.font.Font],
    images: Mapping[str, pygame.Surface],
    theme: Theme | None = None,
    afficher_portee: bool = True,
    resultat_action: ResultatAction | None = None,
    aide_sortie: str = AIDE_SORTIE_SOLO,
    effets: Sequence[Effet] = (),
    rendu_emoji: RenduEmoji | None = None,
) -> None:
    """Dessine terrain et surimpressions dans une surface locale au terrain."""
    if surface.get_size() != (LARGEUR_TERRAIN, HAUTEUR_TERRAIN):
        raise ValueError(
            f"La surface du terrain doit mesurer {(LARGEUR_TERRAIN, HAUTEUR_TERRAIN)}, "
            f"pas {surface.get_size()}"
        )

    petite, grande = polices
    camp = vue.mon_camp
    # Le camp B se voit en bas : on tourne les positions, pas l'image dessinée,
    # pour que les sprites et les barres de vie restent à l'endroit.
    if camp is Camp.B:
        vue = _tourner(vue)
    surface.fill(
        _rgb(
            theme,
            ("game", "terrain", "terrain"),
            ("terrain", "fond"),
            defaut=(90, 160, 80),
        )
    )
    pygame.draw.rect(
        surface,
        _rgb(
            theme,
            ("game", "terrain", "riviere"),
            ("terrain", "riviere"),
            defaut=(70, 150, 210),
        ),
        (0, RIVIERE_Y_MIN, LARGEUR_TERRAIN, RIVIERE_Y_MAX - RIVIERE_Y_MIN),
    )

    sprite_tour = _sprite_tour(images)
    for tour in vue.tours:
        couleur = couleur_camp(tour.camp, camp, theme)
        if not tour.vivant:
            couleur = _rgb(
                theme,
                ("game", "terrain", "neutre"),
                ("camps", "neutre"),
                defaut=(80, 80, 80),
            )
        if tour.vivant and afficher_portee:
            dessiner_portee(surface, tour.x, tour.y, vue.portee_tour, couleur, theme)

        centre_tour = (int(tour.x), int(tour.y))
        rayon = int(tour.rayon)
        if sprite_tour is not None:
            pygame.draw.circle(surface, couleur, centre_tour, rayon + 4, 3)
            afficher_image(surface, sprite_tour, centre_tour, rayon * 2 + 8)
            if not tour.vivant:
                voile = pygame.Surface((rayon * 2 + 8, rayon * 2 + 8), pygame.SRCALPHA)
                voile.fill((*couleur, 120))
                surface.blit(voile, voile.get_rect(center=centre_tour))
        else:
            pygame.draw.rect(
                surface,
                couleur,
                (tour.x - rayon, tour.y - rayon, 2 * rayon, 2 * rayon),
                border_radius=8,
            )
            for dx in (-rayon, -rayon // 3, rayon // 3):
                pygame.draw.rect(
                    surface,
                    couleur,
                    (tour.x + dx, tour.y - rayon - 12, rayon * 2 // 3, 14),
                )
        if tour.vivant:
            barre_vie(surface, tour, rayon * 2, tour.y + rayon + 5, camp, theme)

    for soldat in vue.soldats:
        centre = (int(soldat.x), int(soldat.y))
        if afficher_portee:
            dessiner_portee(
                surface,
                soldat.x,
                soldat.y,
                soldat.portee,
                couleur_camp(soldat.camp, camp, theme),
                theme,
            )
        pygame.draw.circle(
            surface, couleur_camp(soldat.camp, camp, theme), centre, soldat.rayon + 3
        )
        if soldat.nom in images:
            afficher_image(
                surface, images[soldat.nom], centre, int(soldat.rayon * 2 + 4)
            )
            pygame.draw.circle(
                surface,
                couleur_camp(soldat.camp, camp, theme),
                centre,
                soldat.rayon + 4,
                3,
            )
        else:
            pygame.draw.circle(
                surface, PAR_NOM[soldat.nom].couleur, centre, soldat.rayon
            )
            texte(surface, grande, soldat.nom[0], *centre, theme=theme)
        barre_vie(surface, soldat, 34, soldat.y - 28, camp, theme)

    for tir in vue.tirs:
        pygame.draw.line(
            surface, couleur_camp(tir.camp, camp, theme), tir.depart, tir.arrivee, 3
        )

    # Les effets sont déjà dans le repère de l'écran du joueur.
    if effets:
        dessiner_effets(surface, effets, rendu_emoji or RenduEmoji(petite, petite))

    if (
        resultat_action is not None
        and hasattr(resultat_action, "acceptee")
        and hasattr(resultat_action, "message")
    ):
        couleur_resultat = _rgb(
            theme,
            (
                "game",
                "resultats",
                "victoire" if resultat_action.acceptee else "defaite",
            ),
            ("resultats", "victoire" if resultat_action.acceptee else "defaite"),
            defaut=(100, 235, 130) if resultat_action.acceptee else (255, 115, 115),
        )
        texte(
            surface,
            petite,
            resultat_action.message,
            CENTRE_X,
            22,
            couleur_resultat,
            theme,
        )

    if vue.issue == "victoire":
        dessiner_victoire(surface, polices, theme, aide_sortie)
    elif vue.issue == "defaite":
        dessiner_defaite(surface, polices, theme, aide_sortie)
    elif vue.issue == "egalite":
        dessiner_egalite(surface, polices, theme, aide_sortie)


__all__ = [
    "AIDE_SORTIE_SOLO",
    "afficher_image",
    "barre_vie",
    "couleur_camp",
    "couleur_theme",
    "dessiner_champ",
    "dessiner_defaite",
    "dessiner_effets",
    "dessiner_egalite",
    "dessiner_portee",
    "dessiner_victoire",
    "opacite_effet",
    "position_camp_vers_terrain",
    "position_effet",
    "position_terrain_vers_camp",
    "texte",
]
