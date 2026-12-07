"""Fixtures partagées pour les tests du moteur."""

from dataclasses import replace

import pytest

from aiematour.commun.temps import FREQUENCE_SIMULATION
from aiematour.server.moteur.regles import Regles


@pytest.fixture
def avancer_secondes():
    """Fait avancer une partie de ``secondes`` de jeu, en pas fixes de 20 Hz.

    Retourne le nombre de pas exécutés.
    """

    def avancer(partie, secondes):
        pas = round(secondes * FREQUENCE_SIMULATION)
        for _ in range(pas):
            partie.avancer()
        return pas

    return avancer


@pytest.fixture
def regles_factory():
    """Construit des règles personnalisées à partir des valeurs par défaut.

    Les paramètres imbriqués se passent sous forme de dictionnaires :
    ``regles_factory(ia={"pause": 5}, camp_a={"pv_tour": 100}, nombre_tours=2)``.
    """

    def factory(*, camp_a=None, camp_b=None, ia=None, **communs):
        base = Regles()
        return replace(
            base,
            camp_a=replace(base.camp_a, **(camp_a or {})),
            camp_b=replace(base.camp_b, **(camp_b or {})),
            ia=replace(base.ia, **(ia or {})),
            **communs,
        )

    return factory


def test_regles_factory_imbrique(regles_factory):
    regles = regles_factory(ia={"pause": 100}, camp_b={"pv_tour": 42}, nombre_tours=2)

    assert regles.ia.pause == 100
    assert regles.ia.nombre_par_vague == 1  # défaut conservé
    assert regles.camp_b.pv_tour == 42
    assert regles.camp_b.degats_tour == 8  # défaut conservé (camp B)
    assert regles.nombre_tours == 2
