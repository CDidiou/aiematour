"""Non-régression : les décisions de l'IA, à graine fixe, pour chaque niveau.

La trace donne, pour chaque soldat posé par l'IA du camp B pendant 60 s de jeu
(1 200 pas de 20 Hz, graine 42) : le numéro du pas, l'identifiant, le
personnage et la position d'apparition. Les déplacements et les combats sont
neutralisés : on mesure ce que l'IA décide, et non ce qui arrive ensuite aux
soldats. La trace ne dépend donc ni de la vitesse des personnages ni de
l'équilibrage des combats.

Les niveaux solo utilisent l'IA stratégique : sans soldat adverse, la trace ne
couvre que ses attaques. Ses réactions sont testées dans
``test_ai_strategique.py``. Les niveaux ``cheat`` et ``duel`` gardent l'IA à
vagues. Un changement volontaire de l'algorithme de l'IA ou de ses paramètres
doit mettre à jour ces valeurs, en connaissance de cause.
"""

from itertools import pairwise

import pytest

from aiematour.common.camp import Camp
from aiematour.common.timing import DT
from aiematour.server.engine.rules import NIVEAUX, Partie

PAS, GRAINE = 1200, 42

# (pas, id, personnage, x, y) de chaque soldat posé par l'IA du camp B.
REFERENCE = {
    "decouverte": [
        (166, 0, "Golem", 231.0, 262),
        (216, 1, "Archer", 183.0, 147),
        (482, 2, "Golem", 118.0, 279),
        (551, 3, "Dragon", 64.0, 153),
        (836, 4, "Mage", 224.0, 223),
        (878, 5, "Dragon", 166.0, 188),
        (1191, 6, "Pirate", 166.0, 279),
    ],
    "facile": [
        (145, 0, "Mage", 310.0, 226),
        (199, 1, "Archer", 370.0, 210),
        (335, 2, "Golem", 56.0, 279),
        (381, 3, "Dragon", 55.0, 160),
        (637, 4, "Mage", 316.0, 279),
        (686, 5, "Mage", 385.0, 179),
        (883, 6, "Pirate", 94.0, 279),
        (919, 7, "Archer", 83.0, 178),
        (1107, 8, "Dragon", 230.0, 271),
        (1157, 9, "Mage", 259.0, 204),
    ],
    "normal": [
        (95, 0, "Mage", 328.0, 244),
        (130, 1, "Archer", 358.0, 191),
        (272, 2, "Mage", 212.0, 260),
        (303, 3, "Dragon", 197.0, 158),
        (526, 4, "Pirate", 92.0, 255),
        (544, 5, "Archer", 98.0, 167),
        (694, 6, "Dragon", 79.0, 265),
        (733, 7, "Mage", 100.0, 196),
        (922, 8, "Golem", 205.0, 245),
        (964, 9, "Mage", 208.0, 157),
        (1160, 10, "Dragon", 373.0, 278),
        (1186, 11, "Mage", 363.0, 178),
    ],
    "difficile": [
        (60, 0, "Mage", 337.0, 253),
        (82, 1, "Archer", 352.0, 182),
        (191, 2, "Pirate", 74.0, 257),
        (214, 3, "Dragon", 69.0, 165),
        (366, 4, "Dragon", 358.0, 255),
        (381, 5, "Archer", 360.0, 172),
        (522, 6, "Golem", 85.0, 273),
        (535, 7, "Archer", 71.0, 177),
        (674, 8, "Pirate", 203.0, 259),
        (697, 9, "Mage", 229.0, 185),
        (830, 10, "Mage", 212.0, 260),
        (844, 11, "Archer", 217.0, 178),
        (965, 12, "Golem", 87.0, 276),
        (976, 13, "Mage", 90.0, 183),
        (1134, 14, "Dragon", 70.0, 264),
        (1152, 15, "Archer", 85.0, 173),
    ],
    "expert": [
        (52, 0, "Golem", 210.0, 266),
        (65, 1, "Archer", 214.0, 183),
        (189, 2, "Golem", 87.0, 263),
        (196, 3, "Archer", 75.0, 179),
        (322, 4, "Pirate", 84.0, 266),
        (330, 5, "Archer", 78.0, 177),
        (444, 6, "Dragon", 83.0, 266),
        (453, 7, "Mage", 87.0, 174),
        (586, 8, "Mage", 75.0, 272),
        (593, 9, "Mage", 89.0, 178),
        (721, 10, "Dragon", 359.0, 263),
        (732, 11, "Archer", 359.0, 176),
        (862, 12, "Golem", 210.0, 275),
        (877, 13, "Archer", 212.0, 185),
        (987, 14, "Pirate", 222.0, 276),
        (1000, 15, "Archer", 215.0, 172),
        (1111, 16, "Dragon", 358.0, 267),
        (1118, 17, "Mage", 349.0, 173),
    ],
    "cheat": [
        (180, 0, "Mage", 117, 180),
        (360, 1, "Golem", 200, 180),
        (540, 2, "Ninja", 174, 180),
        (720, 3, "Ninja", 112, 180),
        (900, 4, "Mage", 339, 180),
        (1080, 5, "Golem", 362, 180),
    ],
    "duel": [
        (140, 0, "Mage", 117, 180),
        (280, 1, "Golem", 200, 180),
        (420, 2, "Ninja", 174, 180),
        (560, 3, "Ninja", 112, 180),
        (700, 4, "Mage", 339, 180),
        (840, 5, "Golem", 362, 180),
        (980, 6, "Dragon", 76, 180),
        (1120, 7, "Golem", 107, 180),
    ],
}


def _trace(regles):
    partie = Partie(regles, seed=GRAINE)
    partie._agir = lambda soldat, dt: None  # ni déplacement...
    partie._tirer = lambda tour, dt: None  # ...ni tirs de tours
    vus, trace = set(), []
    for pas in range(1, PAS + 1):
        partie.avancer()
        for s in partie.soldats:
            if s.camp is Camp.B and s.id not in vus:
                vus.add(s.id)
                trace.append((pas, s.id, s.perso.nom, s.x, s.y))
    return trace


@pytest.mark.parametrize("niveau", list(NIVEAUX))
def test_les_decisions_de_l_ia_sont_inchangees(niveau):
    assert _trace(NIVEAUX[niveau]) == REFERENCE[niveau]


def test_la_reference_couvre_tous_les_niveaux():
    assert set(REFERENCE) == set(NIVEAUX)


@pytest.mark.parametrize("niveau", [n for n, r in NIVEAUX.items() if not r.ia.observe])
def test_les_vagues_arrivent_a_intervalle_regulier(niveau):
    """Chaque vague tombe exactement `pause` secondes après la précédente."""
    pause = NIVEAUX[niveau].ia.pause
    pas = [t[0] for t in REFERENCE[niveau]]

    assert pas[0] * DT == pytest.approx(pause)
    assert [b - a for a, b in pairwise(pas)] == [round(pause / DT)] * (len(pas) - 1)
