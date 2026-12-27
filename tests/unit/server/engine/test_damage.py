"""Dégâts selon les forces et faiblesses, et pose aux coordonnées invalides."""

import pytest

from aiematour.common.camp import Camp
from aiematour.common.characters import PAR_NOM
from aiematour.server.engine.rules import Partie, Soldat


@pytest.mark.parametrize("relation", ["fort_contre", "faible_contre", None])
def test_les_degats_dependent_de_la_cible(relation):
    partie = Partie(seed=1)
    regles = partie.regles
    attaquant = PAR_NOM["Ninja"]
    nom_cible = getattr(attaquant, relation) if relation else attaquant.nom
    facteur = {
        "fort_contre": regles.multiplicateur_force,
        "faible_contre": regles.multiplicateur_faiblesse,
        None: 1,
    }[relation]
    soldat = Soldat(attaquant, 100, 300, Camp.A, regles)
    cible = Soldat(PAR_NOM[nom_cible], 100, 300, Camp.B, regles)
    partie.soldats = [soldat, cible]
    cible.recharge = 10  # seule l'attaque observée compte
    pv = cible.pv

    partie.avancer()

    assert pv - cible.pv == pytest.approx(soldat.attaque * facteur)


def test_des_coordonnees_non_numeriques_sont_refusees():
    resultat = Partie(seed=1).poser_avec_resultat(Camp.A, "Ninja", "gauche", None)

    assert (resultat.acceptee, resultat.code) == (False, "position_invalide")
