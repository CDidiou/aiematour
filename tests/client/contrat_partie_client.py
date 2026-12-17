"""Suite de tests de contrat d'un ``PartieClient``, à hériter par chaque adaptateur.

Une classe de test par adaptateur hérite de ``ContratPartieClient`` et fournit
``creer_client()``. La suite n'utilise que l'interface du contrat : elle vaut
donc pour le faux client, l'adaptateur local et l'adaptateur réseau.
"""

from __future__ import annotations

import time

import pytest

from aiematour.client.partie_client import (
    CODE_CONNEXION_INDISPONIBLE,
    EtatConnexion,
    PartieClient,
)
from aiematour.client.vue import VueJeu
from aiematour.commun.actions import ResultatAction
from aiematour.commun.timing import DT

MAX_IMAGES = 400  # bien plus que n'en demande un démarrage
PAUSE_IMAGE = (
    0.005  # laisse respirer un adaptateur à fil (réseau) ; sans effet sur le solo
)
DELAI_MAX = 5.0  # borne de toute attente : un test ne se bloque jamais


class ContratPartieClient:
    def creer_client(self) -> PartieClient:  # à fournir par l'adaptateur testé
        raise NotImplementedError

    @pytest.fixture
    def client(self):
        client = self.creer_client()
        yield client
        client.fermer()
        self.apres_test()

    def apres_test(self) -> None:
        """Libère ce que ``creer_client`` a démarré en plus du client (serveur de test)."""

    @classmethod
    def pret(cls, client: PartieClient) -> VueJeu:
        """Conduit le client jusqu'à ``CONNECTEE`` avec une vue, ou échoue."""
        for _ in range(MAX_IMAGES):
            client.mettre_a_jour(DT)
            vue = client.vue()
            if client.connexion.etat is EtatConnexion.CONNECTEE and vue is not None:
                return vue
            time.sleep(PAUSE_IMAGE)
        pytest.fail(f"jamais prêt : {client.connexion}")

    @staticmethod
    def avancer(client: PartieClient, images: int = 5) -> None:
        for _ in range(images):
            client.mettre_a_jour(DT)
            time.sleep(PAUSE_IMAGE)

    @staticmethod
    def resultats(client: PartieClient, attendus: int) -> list[ResultatAction]:
        """Image après image, jusqu'à avoir ``attendus`` résultats (ou le délai maximal)."""
        obtenus: list[ResultatAction] = []
        fin = time.monotonic() + DELAI_MAX
        while len(obtenus) < attendus and time.monotonic() < fin:
            client.mettre_a_jour(DT)
            obtenus += client.retirer_resultats()
            time.sleep(PAUSE_IMAGE)
        return obtenus

    # -- Forme --------------------------------------------------------------

    def test_respecte_le_protocole(self, client):
        assert isinstance(client, PartieClient)

    def test_devient_connecte_et_fournit_une_vue(self, client):
        vue = self.pret(client)

        assert isinstance(vue, VueJeu)

    def test_la_vue_est_une_lecture_pure(self, client):
        self.pret(client)

        assert client.vue() == client.vue()

    # -- Poses et résultats -------------------------------------------------

    def test_sans_pose_il_n_y_a_aucun_resultat(self, client):
        self.pret(client)
        self.avancer(client)

        assert client.retirer_resultats() == []

    def test_une_pose_donne_un_seul_resultat_livre_une_seule_fois(self, client):
        vue = self.pret(client)
        nom = next(iter(vue.couts))

        client.poser(nom, 100.0, 450.0)
        premiers = self.resultats(client, 1)

        assert len(premiers) == 1
        assert client.retirer_resultats() == []
        self.avancer(client)
        assert client.retirer_resultats() == []

    def test_n_poses_donnent_n_resultats(self, client):
        vue = self.pret(client)
        nom = next(iter(vue.couts))

        for i in range(3):
            client.poser(nom, 100.0 + i, 450.0)
        resultats = self.resultats(client, 3)
        self.avancer(client)

        assert len(resultats) == 3
        assert client.retirer_resultats() == []

    # -- Temps ---------------------------------------------------------------

    @pytest.mark.parametrize("ecoule", [0.0, DT, 0.016, 1.0, 600.0, -1.0])
    def test_mettre_a_jour_accepte_tout_intervalle(self, client, ecoule):
        self.pret(client)

        client.mettre_a_jour(ecoule)  # ne lève pas

        assert client.connexion.etat is EtatConnexion.CONNECTEE

    # -- Fermeture -----------------------------------------------------------

    def test_fermer_termine_la_partie_et_est_idempotent(self, client):
        self.pret(client)

        client.fermer()
        client.fermer()

        assert client.connexion.etat is EtatConnexion.FERMEE

    def test_apres_fermeture_les_lectures_restent_possibles(self, client):
        self.pret(client)
        client.fermer()

        client.mettre_a_jour(DT)
        client.vue()
        assert client.retirer_resultats() == []

    def test_une_pose_apres_fermeture_est_refusee_sans_exception(self, client):
        vue = self.pret(client)
        client.fermer()

        client.poser(next(iter(vue.couts)), 100.0, 450.0)
        client.mettre_a_jour(DT)
        resultats = client.retirer_resultats()

        assert len(resultats) == 1
        assert resultats[0].acceptee is False
        assert resultats[0].code == CODE_CONNEXION_INDISPONIBLE
        assert resultats[0].message
