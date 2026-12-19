"""Dimensions du terrain, dans le repère absolu du jeu.

Partagées par le moteur (règles, placement) et le client (affichage).
Ces valeurs ne dépendent ni du niveau ni de l'interface.
"""

from __future__ import annotations

from aiematour.common.camp import Camp

# ============================================================
# DIMENSIONS DU JEU
# Ces valeurs définissent le terrain et ne dépendent pas
# du niveau de difficulté.
# ============================================================

# Convention usuelle
# L'origine (0, 0) est en haut à gauche.
# x augmente vers la droite.
# y augmente vers le bas.

LARGEUR_TERRAIN = 480
HAUTEUR_TERRAIN = 600

MILIEU = HAUTEUR_TERRAIN // 2
CENTRE_X = LARGEUR_TERRAIN // 2

HAUTEUR_PANNEAU = 130

_FRACTIONS_X = (0.1875, 0.5, 0.8125)
_FRACTIONS_Y_CAMP_B = (0.1833, 0.0917, 0.1833)


def zone_de_pose(camp: Camp) -> tuple[float, float]:
    """Bornes en y (exclues) de la zone où ce camp peut poser un soldat."""
    return (MILIEU, HAUTEUR_TERRAIN) if camp is Camp.A else (0, MILIEU)


def en_zone_de_pose(camp: Camp, x: float, y: float) -> bool:
    y_min, y_max = zone_de_pose(camp)
    return 0 <= x < LARGEUR_TERRAIN and y_min < y < y_max


def y_depuis_le_fond(camp: Camp, distance: float) -> float:
    """Ordonnée située à `distance` du bord arrière du camp."""
    return distance if camp is Camp.B else HAUTEUR_TERRAIN - distance


def positions_tours(camp: Camp) -> tuple[tuple[float, float], ...]:
    xs = [LARGEUR_TERRAIN * f for f in _FRACTIONS_X]
    ys = [HAUTEUR_TERRAIN * f for f in _FRACTIONS_Y_CAMP_B]
    if camp is Camp.A:
        ys = [HAUTEUR_TERRAIN - y for y in ys]
    return tuple(zip(xs, ys))
