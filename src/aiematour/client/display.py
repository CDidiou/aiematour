"""Rendu graphique Pygame : dessin du terrain et de ses éléments."""

from __future__ import annotations

from collections.abc import Mapping
from typing import cast

import pygame

from aiematour.client.view import SoldatVue, TourVue, VueJeu
from aiematour.common.actions import ResultatAction
from aiematour.common.camp import Camp
from aiematour.common.characters import PAR_NOM, PERSONNAGES
from aiematour.common.terrain import (
    CENTRE_X,
    HAUTEUR_PANNEAU,
    HAUTEUR_TERRAIN,
    LARGEUR_TERRAIN,
    MILIEU,
)
from aiematour.resources.theme import Theme

BLANC, NOIR = (255, 255, 255), (20, 20, 20)
BLEU, ROUGE = (50, 110, 230), (220, 60, 60)
AIDE_SORTIE_SOLO = "Échap : retour au menu"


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


def rectangle_carte(index: int) -> pygame.Rect:
    marge = 3
    nombre = len(PERSONNAGES)

    largeur_carte = (LARGEUR_TERRAIN - 2 * marge) // nombre

    return pygame.Rect(
        marge + index * largeur_carte,
        HAUTEUR_TERRAIN + 32,
        largeur_carte - 6,
        70,
    )


def rectangle_energie() -> pygame.Rect:
    marge = 10
    return pygame.Rect(
        marge,
        HAUTEUR_TERRAIN + 8,
        LARGEUR_TERRAIN - 2 * marge,
        18,
    )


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


def dessiner(
    ecran: pygame.Surface,
    polices: tuple[pygame.font.Font, pygame.font.Font],
    vue: VueJeu,
    choisi: int,
    images: Mapping[str, pygame.Surface],
    resultat_action: ResultatAction | None = None,
    theme: Theme | None = None,
    afficher_portee: bool = True,
    aide_sortie: str = AIDE_SORTIE_SOLO,
) -> None:
    """Dessine la partie décrite par ``vue``, du point de vue de ``vue.mon_camp``.

    Le rendu ne lit que la vue : ni le moteur, ni le serveur, ni le transport.
    """
    camp = vue.mon_camp
    petite, grande = polices
    ecran.fill(
        _rgb(
            theme,
            ("game", "terrain", "terrain"),
            ("terrain", "fond"),
            defaut=(90, 160, 80),
        )
    )
    pygame.draw.rect(
        ecran,
        _rgb(
            theme,
            ("game", "terrain", "riviere"),
            ("terrain", "riviere"),
            defaut=(70, 150, 210),
        ),
        (0, MILIEU - 8, LARGEUR_TERRAIN, 16),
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
            dessiner_portee(
                ecran,
                tour.x,
                tour.y,
                vue.portee_tour,
                couleur,
                theme,
            )

        centre_tour = (int(tour.x), int(tour.y))
        rayon = int(tour.rayon)
        if sprite_tour is not None:
            pygame.draw.circle(ecran, couleur, centre_tour, rayon + 4, 3)
            afficher_image(ecran, sprite_tour, centre_tour, rayon * 2 + 8)
            if not tour.vivant:
                voile = pygame.Surface((rayon * 2 + 8, rayon * 2 + 8), pygame.SRCALPHA)
                voile.fill((*couleur, 120))
                ecran.blit(voile, voile.get_rect(center=centre_tour))
        else:
            pygame.draw.rect(
                ecran,
                couleur,
                (tour.x - rayon, tour.y - rayon, 2 * rayon, 2 * rayon),
                border_radius=8,
            )
            # créneaux de secours si aucun sprite de tour n'est chargé
            for dx in (-rayon, -rayon // 3, rayon // 3):
                pygame.draw.rect(
                    ecran,
                    couleur,
                    (tour.x + dx, tour.y - rayon - 12, rayon * 2 // 3, 14),
                )

        if tour.vivant:
            barre_vie(ecran, tour, rayon * 2, tour.y + rayon + 5, camp, theme)

    for s in vue.soldats:
        centre = (int(s.x), int(s.y))
        if afficher_portee:
            dessiner_portee(
                ecran,
                s.x,
                s.y,
                s.portee,
                couleur_camp(s.camp, camp, theme),
                theme,
            )
        pygame.draw.circle(
            ecran, couleur_camp(s.camp, camp, theme), centre, s.rayon + 3
        )
        if s.nom in images:
            # Le cercle coloré indique le camp.
            afficher_image(ecran, images[s.nom], centre, int(s.rayon * 2 + 4))
            pygame.draw.circle(
                ecran, couleur_camp(s.camp, camp, theme), centre, s.rayon + 4, 3
            )
        else:
            pygame.draw.circle(ecran, PAR_NOM[s.nom].couleur, centre, s.rayon)
            texte(ecran, grande, s.nom[0], *centre, theme=theme)
        barre_vie(ecran, s, 34, s.y - 28, camp, theme)

    for tir in vue.tirs:
        couleur = couleur_camp(tir.camp, camp, theme)
        pygame.draw.line(ecran, couleur, tir.depart, tir.arrivee, 3)

    # Panneau du bas : énergie et cartes
    pygame.draw.rect(
        ecran,
        _rgb(
            theme,
            ("game", "hud", "surface"),
            ("interface", "fond_panneau"),
            defaut=(40, 40, 55),
        ),
        (0, HAUTEUR_TERRAIN, LARGEUR_TERRAIN, HAUTEUR_PANNEAU),
    )
    energie_max = vue.energie_max
    zone_energie = rectangle_energie()
    pygame.draw.rect(
        ecran,
        _rgb(
            theme,
            ("game", "hud", "energie"),
            ("interface", "barre_energie"),
            defaut=(200, 70, 210),
        ),
        (
            zone_energie.x,
            zone_energie.y,
            zone_energie.width * vue.energie / energie_max,
            zone_energie.height,
        ),
    )
    texte(
        ecran,
        petite,
        f"Énergie {int(vue.energie)}/{energie_max:g}",
        CENTRE_X,
        HAUTEUR_TERRAIN + 17,
        theme=theme,
    )

    for i, p in enumerate(PERSONNAGES):
        carte = rectangle_carte(i)
        pygame.draw.rect(
            ecran,
            p.couleur,
            carte,
            border_radius=6,
        )

        if i == choisi:
            pygame.draw.rect(
                ecran,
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
        cout = vue.couts[p.nom]
        if p.nom in images:
            texte(ecran, petite, p.nom, carte.centerx, carte.y + 10, theme=theme)
            afficher_image(ecran, images[p.nom], (carte.centerx, carte.y + 37), 38)
            texte(
                ecran,
                petite,
                f"{i + 1} - Coût {cout:g}",
                carte.centerx,
                carte.y + 61,
                theme=theme,
            )
        else:
            texte(ecran, petite, p.nom, carte.centerx, carte.y + 18, theme=theme)
            texte(
                ecran,
                petite,
                f"Coût {cout:g}",
                carte.centerx,
                carte.y + 40,
                theme=theme,
            )
            texte(
                ecran,
                petite,
                f"Touche {i + 1}",
                carte.centerx,
                carte.y + 58,
                theme=theme,
            )

    p = PERSONNAGES[choisi]
    texte(
        ecran,
        petite,
        f"{p.nom} : fort contre {p.fort_contre}, faible contre {p.faible_contre}",
        CENTRE_X,
        HAUTEUR_TERRAIN + 117,
        theme=theme,
    )

    # Le terrain est orienté du point de vue du joueur. Le panneau inférieur
    # (énergie, cartes et commandes) reste toujours dans le même sens.
    if camp is Camp.B:
        zone_terrain = ecran.subsurface(
            (0, 0, LARGEUR_TERRAIN, HAUTEUR_TERRAIN)
        ).copy()
        ecran.blit(pygame.transform.rotate(zone_terrain, 180), (0, 0))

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
            ecran,
            petite,
            resultat_action.message,
            CENTRE_X,
            22,
            couleur_resultat,
            theme=theme,
        )

    issue = vue.issue
    if issue == "victoire":
        dessiner_victoire(ecran, polices, theme, aide_sortie)
    elif issue == "defaite":
        dessiner_defaite(ecran, polices, theme, aide_sortie)
    elif issue == "egalite":
        dessiner_egalite(ecran, polices, theme, aide_sortie)
