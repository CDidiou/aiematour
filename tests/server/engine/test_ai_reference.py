"""Non-régression : les décisions de l'IA, à graine fixe, pour chaque niveau.

La trace donne, pour chaque soldat posé par l'IA du camp B pendant 60 s de jeu
(1 200 pas de 20 Hz, graine 42) : le numéro du pas, l'identifiant, le
personnage et la position d'apparition. Les déplacements et les combats sont
neutralisés : on mesure ce que l'IA décide, et non ce qui arrive ensuite aux
soldats. La trace ne dépend donc ni de la vitesse des personnages ni de
l'équilibrage des combats.

La séquence de personnages et les abscisses ont été relevées avec l'ancienne IA
gratuite, avant qu'elle passe par la validation de l'énergie : elles sont
inchangées. Un changement volontaire de l'algorithme de l'IA ou de ses
paramètres doit mettre à jour ces valeurs, en connaissance de cause.
"""

from itertools import pairwise

import pytest

from aiematour.commun.camp import Camp
from aiematour.commun.temps import DT
from aiematour.server.moteur.regles import NIVEAUX, Partie

PAS, GRAINE = 1200, 42

# (pas, id, personnage, x, y) de chaque soldat posé par l'IA du camp B.
REFERENCE = {
    "decouverte": [
        (180, 0, "Mage", 117, 180),
        (360, 1, "Golem", 200, 180),
        (540, 2, "Ninja", 174, 180),
        (720, 3, "Ninja", 112, 180),
        (900, 4, "Mage", 339, 180),
        (1080, 5, "Golem", 362, 180),
    ],
    "facile": [
        (180, 0, "Mage", 117, 180),
        (360, 1, "Golem", 200, 180),
        (540, 2, "Ninja", 174, 180),
        (720, 3, "Ninja", 112, 180),
        (900, 4, "Mage", 339, 180),
        (1080, 5, "Golem", 362, 180),
    ],
    "normal": [
        (140, 0, "Mage", 117, 180),
        (280, 1, "Golem", 200, 180),
        (420, 2, "Ninja", 174, 180),
        (560, 3, "Ninja", 112, 180),
        (700, 4, "Mage", 339, 180),
        (840, 5, "Golem", 362, 180),
        (980, 6, "Dragon", 76, 180),
        (1120, 7, "Golem", 107, 180),
    ],
    "difficile": [
        (180, 0, "Mage", 117, 180),
        (360, 1, "Golem", 200, 180),
        (540, 2, "Ninja", 174, 180),
        (720, 3, "Ninja", 112, 180),
        (900, 4, "Mage", 339, 180),
        (1080, 5, "Golem", 362, 180),
    ],
    "expert": [
        (180, 0, "Mage", 117, 180),
        (360, 1, "Golem", 200, 180),
        (540, 2, "Ninja", 174, 180),
        (720, 3, "Ninja", 112, 180),
        (900, 4, "Mage", 339, 180),
        (1080, 5, "Golem", 362, 180),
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


@pytest.mark.parametrize("niveau", list(NIVEAUX))
def test_les_vagues_arrivent_a_intervalle_regulier(niveau):
    """Chaque vague tombe exactement `pause` secondes après la précédente."""
    pause = NIVEAUX[niveau].ia.pause
    pas = [t[0] for t in REFERENCE[niveau]]

    assert pas[0] * DT == pytest.approx(pause)
    assert [b - a for a, b in pairwise(pas)] == [round(pause / DT)] * (len(pas) - 1)
