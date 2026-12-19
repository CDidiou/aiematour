"""Contrat ``PartieClient`` : types du contrat et suite de contrat du faux client.

Les adaptateurs local et réseau ajouteront chacun une classe qui hérite de
``ContratPartieClient`` (voir ``contrat_partie_client.py``).
"""

import dataclasses

import pytest
from tests.support.client.fake_game import PartieClientFactice, vue_minimale
from tests.support.client.game_client_contract import ContratPartieClient

from aiematour.client.game_client import (
    CODE_CONNEXION_INDISPONIBLE,
    EtatConnexion,
    PartieClient,
    StatutConnexion,
    refus_connexion_indisponible,
)
from aiematour.common.timing import DT


class TestContratDuFauxClient(ContratPartieClient):
    def creer_client(self):
        return PartieClientFactice()


def test_le_faux_client_ne_fournit_ni_vue_ni_connexion_avant_la_premiere_mise_a_jour():
    client = PartieClientFactice()

    assert client.vue() is None
    assert client.connexion.etat is EtatConnexion.CONNEXION


def test_le_faux_client_juge_les_poses_au_tick_suivant_et_pas_a_l_envoi():
    client = PartieClientFactice()
    client.mettre_a_jour(DT)

    client.poser("Golem", 100.0, 450.0)
    assert client.retirer_resultats() == []  # pas encore jugée
    client.mettre_a_jour(DT)
    (resultat,) = client.retirer_resultats()

    assert resultat.acceptee is True and resultat.code == "ok"


@pytest.mark.parametrize(
    ("energie", "nom", "code"),
    [(0.0, "Golem", "energie_insuffisante"), (100.0, "Inconnu", "personnage_inconnu")],
)
def test_le_faux_client_remonte_les_refus_metier(energie, nom, code):
    client = PartieClientFactice(vue_minimale(energie=energie))
    client.mettre_a_jour(DT)

    client.poser(nom, 100.0, 450.0)
    client.mettre_a_jour(DT)
    (resultat,) = client.retirer_resultats()

    assert resultat.acceptee is False and resultat.code == code


def test_un_objet_incomplet_n_est_pas_un_partie_client():
    class Incomplet:
        def vue(self):
            return None

    assert not isinstance(Incomplet(), PartieClient)


def test_le_statut_de_connexion_est_immuable():
    statut = StatutConnexion(EtatConnexion.RECONNEXION, "serveur injoignable")

    with pytest.raises(dataclasses.FrozenInstanceError):
        statut.message = "autre"  # type: ignore[misc]
    assert StatutConnexion(EtatConnexion.CONNECTEE).message is None


@pytest.mark.parametrize(
    ("statut", "attendu"),
    [
        (StatutConnexion(EtatConnexion.RECONNEXION), "reconnexion"),
        (StatutConnexion(EtatConnexion.FERMEE, "serveur arrêté"), "serveur arrêté"),
    ],
)
def test_le_refus_de_connexion_indisponible_est_explicite(statut, attendu):
    refus = refus_connexion_indisponible(statut)

    assert refus.acceptee is False
    assert refus.code == CODE_CONNEXION_INDISPONIBLE
    assert attendu in refus.message
