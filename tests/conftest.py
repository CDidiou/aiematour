"""Fixtures partagées pour les tests du moteur."""

from dataclasses import replace

import pytest

from aiematour.common.timing import FREQUENCE_SIMULATION
from aiematour.server.engine.rules import Regles
from tests.support import tickets


@pytest.fixture(autouse=True)
def cle_de_test(monkeypatch, tmp_path_factory):
    """Tout serveur de test accepte les tickets de ``tests.support.tickets``."""
    monkeypatch.setattr(
        "aiematour.server.websocket_server.verificateur_par_defaut",
        tickets.verificateur,
    )
    # Pour les serveurs lancés en sous-processus.
    dossier = tmp_path_factory.mktemp("cles")
    tickets.ecrire_cle_publique(dossier)
    monkeypatch.setenv("AIEMATOUR_PLAYER_KEYS_DIR", str(dossier))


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


@pytest.fixture
def poser_et_appliquer():
    """Soumet une pose puis l'applique tout de suite, sans faire avancer la partie.

    Les tests de règles veulent l'issue métier d'une pose sans simuler un tick.
    Le chemin est celui de production : ``programmer_poser`` (file), puis
    ``appliquer_actions`` (début de tick). Renvoie le ``ResultatAction``.
    """

    def poser(gm, session, nom, x, y, *, token=None, client_action_id=None):
        token = token or session.owner_token
        accuse = gm.programmer_poser(
            session.partie_id, token, nom, x, y, client_action_id=client_action_id
        )
        if not accuse.en_attente:  # rejeu, ou refus de protocole (suspension)
            return accuse.resultat
        with session.verrou:
            gm.appliquer_actions(session)
            poses = session.retirer_poses_executees()
        if client_action_id:
            joueur = next(p.joueur_id for p in session.participants if p.token == token)
            return session.action_connue(client_action_id, joueur)
        return poses[-1].resultat if poses else None

    return poser
