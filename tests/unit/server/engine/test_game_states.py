"""Tests des états de partie : en_cours, victoire, défaite.

Couvre notamment :
- les trois états possibles ;
- les PV à zéro (sans plancher de protection) ;
- les destructions simultanées (priorité à la victoire) ;
- l'arrêt de la simulation et de l'IA une fois la partie terminée.
"""

import pytest

from aiematour.common.camp import Camp
from aiematour.server.engine.rules import Partie, Tour


class IAControlee:
    """IA factice qui enregistre les appels sans rien produire."""

    def __init__(self):
        self.appels = []

    def decider(self, dt, energie, cout_de):
        self.appels.append(dt)
        return []


def _tours_camp(partie, camp):
    assert isinstance(camp, Camp), f"camp invalide : {camp!r}"
    tours = [tour for tour in partie.tours if tour.camp is camp]
    assert tours, "aucune tour : le test serait vide"
    return tours


def _detruire_tours(tours):
    for tour in tours:
        tour.pv = 0


def test_etat_initial_est_en_cours(regles_factory):
    partie = Partie(regles_factory())
    assert partie.etat == "en_cours"
    assert partie.vainqueur is None


def test_victoire_lorsque_toutes_les_tours_ennemies_sont_detruites(regles_factory):
    partie = Partie(regles_factory())
    _detruire_tours(_tours_camp(partie, Camp.B))

    etat = partie.actualiser_etat()

    assert etat == "terminee"
    assert partie.etat == "terminee"
    assert partie.vainqueur is Camp.A
    assert partie.issue_pour(Camp.A) == "victoire"
    assert partie.issue_pour(Camp.B) == "defaite"
    assert all(not tour.vivant for tour in _tours_camp(partie, Camp.B))


def test_defaite_lorsque_toutes_les_tours_du_camp_a_sont_detruites(regles_factory):
    partie = Partie(regles_factory())
    _detruire_tours(_tours_camp(partie, Camp.A))

    etat = partie.actualiser_etat()

    assert etat == "terminee"
    assert partie.etat == "terminee"
    assert partie.vainqueur is Camp.B
    assert partie.issue_pour(Camp.A) == "defaite"
    assert partie.issue_pour(Camp.B) == "victoire"
    assert all(not tour.vivant for tour in _tours_camp(partie, Camp.A))


def test_destruction_simultanee_donne_une_egalite(regles_factory):
    """Si les deux camps perdent leurs dernières tours dans le même cycle,
    la partie est une égalité : aucun vainqueur.
    """
    partie = Partie(regles_factory())
    _detruire_tours(partie.tours)

    etat = partie.actualiser_etat()

    assert etat == "terminee"
    assert partie.etat == "terminee"
    assert partie.vainqueur is None
    assert partie.issue_pour(Camp.A) == "egalite"
    assert partie.issue_pour(Camp.B) == "egalite"


@pytest.mark.parametrize("camp, y", [(Camp.A, 500), (Camp.B, 100)])
def test_tour_peut_atteindre_zero_pv_sans_plancher(regles_factory, camp, y):
    """Aucune protection à 15 % : les tours des deux camps peuvent être détruites."""
    regles = regles_factory(camp_a={"pv_tour": 900}, camp_b={"pv_tour": 900})
    pv = regles.pour(camp).pv_tour
    tour = Tour(100, y, camp, pv, regles)

    tour.blesser(pv)

    assert tour.pv == 0
    assert tour.vivant is False


def test_blesser_ne_descend_pas_sous_zero(regles_factory):
    regles = regles_factory(camp_a={"pv_tour": 100})
    tour = Tour(100, 500, Camp.A, regles.pour(Camp.A).pv_tour, regles)

    tour.blesser(250)

    assert tour.pv == 0
    assert tour.vivant is False


def test_etat_terminal_est_definitif(regles_factory):
    """Une fois la partie terminée, actualiser_etat ne change plus l'état."""
    partie = Partie(regles_factory())
    _detruire_tours(_tours_camp(partie, Camp.B))
    partie.actualiser_etat()
    assert partie.etat == "terminee"
    assert partie.vainqueur is Camp.A

    # Inverser artificiellement la situation : B retrouve ses tours, A perd les
    # siennes. Recalculée, la partie serait gagnée par B ; elle doit rester
    # figée sur le résultat obtenu.
    for tour in _tours_camp(partie, Camp.B):
        tour.pv = tour.pv_max
    _detruire_tours(_tours_camp(partie, Camp.A))

    assert partie.actualiser_etat() == "terminee"
    assert partie.etat == "terminee"
    assert partie.vainqueur is Camp.A


@pytest.mark.parametrize("vainqueur", [Camp.A, Camp.B, None])
def test_avancer_ne_progresse_plus_une_fois_terminee(regles_factory, vainqueur):
    partie = Partie(regles_factory())
    ia = IAControlee()
    partie.ia = {Camp.B: ia}
    energie_avant = dict(partie.energie)

    partie.etat = "terminee"
    partie.vainqueur = vainqueur
    partie.avancer()

    assert ia.appels == []
    assert partie.energie == energie_avant  # aucun camp ne régénère
    assert partie.etat == "terminee"
    assert partie.vainqueur is vainqueur


@pytest.mark.parametrize("vainqueur", [Camp.A, Camp.B, None])
@pytest.mark.parametrize("camp, y", [(Camp.A, 450), (Camp.B, 150)])
def test_placement_refuse_apres_la_fin_de_partie(regles_factory, vainqueur, camp, y):
    partie = Partie(regles_factory())
    partie.etat = "terminee"
    partie.vainqueur = vainqueur

    resultat = partie.poser_avec_resultat(camp, "Golem", 100, y)

    assert resultat.acceptee is False
    assert resultat.code == "partie_terminee"
    assert partie.soldats == []


def test_une_tour_vivante_maintient_en_cours(regles_factory):
    partie = Partie(regles_factory())
    tours_b = _tours_camp(partie, Camp.B)
    assert len(tours_b) > 1  # sinon rien à épargner : le test serait trivial
    # Détruire les tours latérales : la centrale suffit à tenir.
    _detruire_tours([t for t in tours_b if not t.centrale])

    assert partie.actualiser_etat() == "en_cours"
    assert partie.etat == "en_cours"
    assert partie.vainqueur is None
    assert partie.issue_pour(Camp.A) == "en_cours"
