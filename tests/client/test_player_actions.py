"""Tests des validations métier des actions du joueur."""

import pytest

from aiematour.commun.camp import Camp
from aiematour.commun.personnages import PERSONNAGES
from aiematour.commun.terrain import HAUTEUR_TERRAIN, LARGEUR_TERRAIN, MILIEU
from aiematour.server.moteur.regles import REGLES_NORMAL, Partie, ResultatAction


@pytest.fixture
def partie():
    return Partie(regles=REGLES_NORMAL)


def test_placement_valide_est_accepte_sans_modifier_la_partie(partie):
    energie_avant = dict(partie.energie)

    resultat = partie.valider_placement(Camp.A, PERSONNAGES[0].nom, 100, 450)

    assert resultat.acceptee is True
    assert resultat.code == "ok"
    assert resultat.cout == partie.cout_personnage(Camp.A, PERSONNAGES[0])
    assert partie.energie == energie_avant  # aucun camp n'a changé
    assert partie.soldats == []


def test_placement_hors_zone_est_refuse(partie):
    resultat = partie.valider_placement(Camp.A, PERSONNAGES[0].nom, 100, MILIEU)

    assert resultat.acceptee is False
    assert resultat.code == "position_invalide"


@pytest.mark.parametrize(
    "x,y",
    [
        (-1, 450),
        (LARGEUR_TERRAIN, 450),
        (100, 0),
        (100, MILIEU),
        (100, HAUTEUR_TERRAIN),
        (None, 450),
        (100, None),
    ],
)
def test_positions_invalides_sont_refusees(partie, x, y):
    resultat = partie.valider_placement(Camp.A, PERSONNAGES[0].nom, x, y)

    assert resultat.acceptee is False
    assert resultat.code == "position_invalide"


def test_personnage_inconnu_est_refuse(partie):
    resultat = partie.valider_placement(Camp.A, "inconnu", 100, 450)

    assert resultat.acceptee is False
    assert resultat.code == "personnage_inconnu"


def test_energie_insuffisante_est_refusee(partie):
    partie.energie[Camp.A] = 0

    resultat = partie.valider_placement(Camp.A, PERSONNAGES[0].nom, 100, 450)

    assert resultat.acceptee is False
    assert resultat.code == "energie_insuffisante"
    assert partie.energie[Camp.A] == 0
    assert partie.soldats == []


def test_partie_terminee_refuse_tout_placement(partie):
    partie.etat = "terminee"
    partie.vainqueur = Camp.A

    resultat = partie.valider_placement(Camp.A, PERSONNAGES[0].nom, 100, 450)

    assert resultat.acceptee is False
    assert resultat.code == "partie_terminee"


def test_poser_avec_resultat_applique_et_renvoie_le_resultat(partie):
    personnage = PERSONNAGES[0]

    resultat = partie.poser_avec_resultat(Camp.A, personnage.nom, 100, 450)

    assert isinstance(resultat, ResultatAction)
    assert resultat.acceptee is True
    assert resultat.code == "ok"
    assert len(partie.soldats) == 1


def test_poser_avec_resultat_remonte_le_motif_du_refus_sans_mutation(partie):
    energie_initiale = partie.energie

    resultat = partie.poser_avec_resultat(Camp.A, PERSONNAGES[0].nom, 100, MILIEU)

    assert isinstance(resultat, ResultatAction)
    assert resultat.acceptee is False
    assert resultat.code == "position_invalide"
    assert resultat.message == "Le placement est hors de votre zone."
    assert partie.energie[Camp.A] == energie_initiale[Camp.A]
    assert partie.soldats == []
