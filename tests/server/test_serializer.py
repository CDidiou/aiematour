"""Tests de la sérialisation du moteur vers des structures JSON."""

import json

import pytest

from aiematour.commun.camp import Camp
from aiematour.server.game_manager import GestionnaireParties
from aiematour.server.moteur.regles import Partie, REGLES_NORMAL
from aiematour.server.serializer import (
    partie_vers_dict,
    partie_vers_json,
    serialiser_partie,
    session_vers_json,
)


@pytest.fixture
def partie():
    p = Partie(REGLES_NORMAL)
    p.energie[Camp.A] = p.energie[Camp.B] = 100
    return p


def test_etat_initial_contient_les_tours_avec_leur_id(partie):
    donnees = partie_vers_dict(partie)

    assert donnees["type"] == "etat_partie"
    assert [t["id"] for t in donnees["tours"]] == [t.id for t in partie.tours]
    assert len({t["id"] for t in donnees["tours"]}) == len(partie.tours)


def test_snapshot_expose_l_energie_du_camp_demande():
    partie = Partie(REGLES_NORMAL)
    partie.energie[Camp.A] = 3
    partie.energie[Camp.B] = 7

    donnees_a = partie_vers_dict(partie, pour_camp=Camp.A)
    donnees_b = partie_vers_dict(partie, pour_camp=Camp.B)

    assert donnees_a["energie"] == 3
    assert donnees_a["mon_camp"] == "A"
    assert donnees_b["energie"] == 7
    assert donnees_b["mon_camp"] == "B"


def test_snapshot_ne_contient_qu_une_energie():
    partie = Partie(REGLES_NORMAL)
    partie.energie[Camp.A] = 3
    partie.energie[Camp.B] = 7

    donnees = partie_vers_dict(partie, pour_camp=Camp.A)

    cles_energie = [cle for cle in donnees if cle.startswith("energie")]
    assert sorted(cles_energie) == ["energie", "energie_max"]
    assert donnees["energie"] == 3


def test_owner_token_jamais_serialise():
    gm = GestionnaireParties()
    session = gm.creer("normal")

    texte = session_vers_json(session)

    assert session.owner_token not in texte
    assert "owner_token" not in serialiser_partie(session)


def test_refuse_un_objet_qui_n_est_pas_une_partie():
    with pytest.raises(TypeError):
        partie_vers_dict(object())


@pytest.mark.parametrize("seq", [-1, True, 1.5, "2"])
def test_seq_invalide_refuse(partie, seq):
    with pytest.raises(ValueError):
        partie_vers_dict(partie, seq=seq)


@pytest.mark.parametrize("valeur", [float("nan"), float("inf")])
def test_valeurs_non_finies_refusees(partie, valeur):
    partie.energie[Camp.A] = valeur

    with pytest.raises(ValueError):
        partie_vers_dict(partie)
