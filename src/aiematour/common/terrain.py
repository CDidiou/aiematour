"""Dimensions du terrain, dans le repère absolu du jeu.

Partagées par le moteur (règles, placement) et le client (affichage).
Ces valeurs ne dépendent ni du niveau ni de l'interface.
"""

from __future__ import annotations

import math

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

LARGEUR_TERRAIN = 432
HAUTEUR_TERRAIN = 576

MILIEU = HAUTEUR_TERRAIN // 2
CENTRE_X = LARGEUR_TERRAIN // 2

# La rivière est une bande horizontale qui coupe le terrain en son milieu. Seuls
# les ponts et le vol permettent de la franchir, et rien ne se pose dans l'eau.
DEMI_LARGEUR_RIVIERE = 8
RIVIERE_Y_MIN = MILIEU - DEMI_LARGEUR_RIVIERE
RIVIERE_Y_MAX = MILIEU + DEMI_LARGEUR_RIVIERE

_FRACTIONS_X = (0.1875, 0.5, 0.8125)
_FRACTIONS_Y_CAMP_B = (0.1833, 0.0917, 0.1833)


# Un pont par côté, dans l'alignement des tours latérales.
PONTS_X = (LARGEUR_TERRAIN * _FRACTIONS_X[0], LARGEUR_TERRAIN * _FRACTIONS_X[2])
LARGEUR_PONT = 60
# Les soldats restent à cette distance des bords du tablier.
MARGE_PONT = 8


def rive(y: float) -> int:
    """-1 : rive du camp B ; 1 : rive du camp A ; 0 : à hauteur de la rivière."""
    if y < RIVIERE_Y_MIN:
        return -1
    return 1 if y > RIVIERE_Y_MAX else 0


def sur_un_pont(x: float) -> bool:
    return any(abs(x - centre) <= LARGEUR_PONT / 2 for centre in PONTS_X)


def eau_entre(ax: float, ay: float, bx: float, by: float) -> bool:
    """Vrai si la ligne droite de A à B passe d'une rive à l'autre hors d'un pont."""
    if rive(ay) * rive(by) != -1:
        return False
    return not sur_un_pont(ax + (bx - ax) * (MILIEU - ay) / (by - ay))


def chemin_a_pied(
    x: float, y: float, cx: float, cy: float
) -> tuple[tuple[float, float], ...]:
    """Points à rejoindre, dans l'ordre, pour marcher de (x, y) à (cx, cy)."""
    depart, arrivee = rive(y), rive(cy)
    if depart == 0:
        # Sur un pont : on continue tout droit jusqu'à la rive voulue.
        if arrivee == 0 and abs(cx - x) <= LARGEUR_PONT / 2:
            return ((cx, cy),)
        cote = arrivee or (-1 if cy < y else 1)
        sortie = RIVIERE_Y_MIN - 1 if cote < 0 else RIVIERE_Y_MAX + 1
        return ((x, sortie), (cx, cy))
    if depart == arrivee:
        return ((cx, cy),)

    bord = RIVIERE_Y_MIN if depart < 0 else RIVIERE_Y_MAX
    autre = RIVIERE_Y_MAX + 1 if depart < 0 else RIVIERE_Y_MIN - 1
    if arrivee == 0:
        if not sur_un_pont(cx):
            return ((cx, bord),)  # un volant au-dessus de l'eau : jusqu'à la berge
        autre = cy

    # Là où la ligne droite couperait la rivière, ramené sur chaque pont.
    droit = cx if cy == y else x + (cx - x) * (MILIEU - y) / (cy - y)
    demi = LARGEUR_PONT / 2 - MARGE_PONT
    parcours = []
    for centre in PONTS_X:
        passage = min(max(droit, centre - demi), centre + demi)
        parcours.append(((passage, bord), (passage, autre), (cx, cy)))
    return min(parcours, key=lambda p: longueur((x, y), p))


def longueur(
    depart: tuple[float, float], points: tuple[tuple[float, float], ...]
) -> float:
    total = 0.0
    for point in points:
        total += math.dist(depart, point)
        depart = point
    return total


def zone_de_pose(camp: Camp) -> tuple[float, float]:
    """Bornes en y (exclues) de la zone où ce camp peut poser un soldat."""
    if camp is Camp.A:
        return (RIVIERE_Y_MAX, HAUTEUR_TERRAIN)
    return (0, RIVIERE_Y_MIN)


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
