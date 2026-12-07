"""Tests du gestionnaire de parties indépendantes."""

import pytest

from aiematour.server.game_manager import (
    AccesRefuse,
    GestionnaireParties,
    PartieInconnue,
    serialiser_partie,
)


def test_creer_attribue_id_et_token_uniques():
    gm = GestionnaireParties()
    a = gm.creer("normal")
    b = gm.creer("facile")

    assert a.partie_id != b.partie_id
    assert a.owner_token != b.owner_token
    assert a.partie is not b.partie
    assert a.partie.ia is not b.partie.ia
    assert gm.nombre_parties() == 2


def test_parties_ne_partagent_pas_l_etat():
    gm = GestionnaireParties()
    a = gm.creer("normal")
    b = gm.creer("normal")

    a.partie.energie[a.camp] = 10
    resultat = gm.poser(a.partie_id, a.owner_token, "Golem", 100, 450)
    assert resultat.acceptee is True

    assert b.partie.energie[b.camp] == b.partie.regles.pour(b.camp).energie_initiale
    assert b.partie.soldats == []
    assert len(a.partie.soldats) == 1


def test_acces_refuse_avec_mauvais_token():
    gm = GestionnaireParties()
    session = gm.creer()

    with pytest.raises(AccesRefuse):
        gm.autoriser(session.partie_id, "token-invalide")

    with pytest.raises(AccesRefuse):
        gm.poser(session.partie_id, "token-invalide", "Golem", 100, 450)


def test_partie_inconnue():
    gm = GestionnaireParties()
    with pytest.raises(PartieInconnue):
        gm.obtenir("inconnu")


def test_snapshot_incremente_seq_sans_exposer_le_token():
    gm = GestionnaireParties()
    session = gm.creer("normal")

    s1 = gm.snapshot(session.partie_id, session.owner_token)
    s2 = gm.snapshot(session.partie_id, session.owner_token)

    assert s1["seq"] == 1
    assert s2["seq"] == 2
    assert s1["partie_id"] == session.partie_id
    assert s1["etat"] == "en_cours"
    assert "owner_token" not in s1
    assert "tours" in s1 and len(s1["tours"]) == session.partie.regles.nombre_tours * 2


def test_poser_idempotent_avec_client_action_id():
    gm = GestionnaireParties()
    session = gm.creer("cheat")  # énergie abondante

    r1 = gm.poser(
        session.partie_id,
        session.owner_token,
        "Ninja",
        120,
        450,
        client_action_id="action-1",
    )
    r2 = gm.poser(
        session.partie_id,
        session.owner_token,
        "Ninja",
        120,
        450,
        client_action_id="action-1",
    )

    assert r1.acceptee is True
    assert r2 is r1 or (r2.acceptee is True and r2.code == r1.code)
    assert len(session.partie.soldats) == 1


def test_avancer_ne_progresse_pas_apres_pause_sans_connexion():
    temps = [0.0]

    def horloge():
        return temps[0]

    gm = GestionnaireParties(
        pause_sans_connexion_secondes=5.0,
        horloge=horloge,
    )
    session = gm.creer("normal")
    energie_avant = session.partie.energie

    gm.marquer_connecte(session.partie_id, session.owner_token, connecte=False)
    temps[0] = 10.0  # au-delà de la pause
    gm.avancer(session.partie_id)

    assert session.partie.energie == energie_avant


def test_avancer_continue_si_connecte():
    gm = GestionnaireParties()
    session = gm.creer("normal")
    energie_avant = session.partie.energie[session.camp]

    gm.avancer(session.partie_id)

    assert session.partie.energie[session.camp] > energie_avant


def test_purger_abandonnees():
    temps = [0.0]

    def horloge():
        return temps[0]

    gm = GestionnaireParties(ttl_abandon_secondes=30.0, horloge=horloge)
    session = gm.creer()
    assert gm.nombre_parties() == 1

    temps[0] = 60.0
    supprimees = gm.purger_abandonnees()

    assert supprimees == 1
    assert gm.nombre_parties() == 0
    with pytest.raises(PartieInconnue):
        gm.obtenir(session.partie_id)


def test_recommencer_conserve_id_et_token():
    gm = GestionnaireParties()
    session = gm.creer("facile")
    gm.poser(session.partie_id, session.owner_token, "Archer", 100, 450)
    assert session.partie.soldats

    nouvelle = gm.recommencer(session.partie_id, session.owner_token)

    assert nouvelle.partie_id == session.partie_id
    assert nouvelle.owner_token == session.owner_token
    assert nouvelle.partie.soldats == []
    assert nouvelle.seq == 0
    assert nouvelle.difficulte == "facile"


def test_serialiser_partie_structure_minimale():
    gm = GestionnaireParties()
    session = gm.creer("normal")
    etat = serialiser_partie(session, seq=3)

    assert etat["type"] == "etat_partie"
    assert etat["seq"] == 3
    assert etat["etat"] in ("en_cours", "victoire", "defaite")
    assert isinstance(etat["energie"], (int, float))
    assert all("id" in t and "camp" in t for t in etat["tours"])
    assert etat["soldats"] == []


# ----------------------------------------------------------------------
# Verrou par session
# ----------------------------------------------------------------------


def test_chaque_session_possede_son_propre_verrou():
    gm = GestionnaireParties()
    a = gm.creer("normal")
    b = gm.creer("normal")

    assert a.verrou is not b.verrou


def test_avancer_d_une_partie_ne_bloque_pas_les_autres():
    """Le verrou est par session : tenir celui de A n'empêche pas d'avancer B."""
    import threading

    gm = GestionnaireParties()
    a = gm.creer("normal")
    b = gm.creer("normal")
    energie_b = b.partie.energie[b.camp]
    fini = threading.Event()

    def avancer_b():
        gm.avancer(b.partie_id)
        fini.set()

    with a.verrou:
        thread = threading.Thread(target=avancer_b)
        thread.start()
        assert fini.wait(timeout=2.0), "avancer(B) ne doit pas attendre le verrou de A"
        thread.join()

    assert b.partie.energie[b.camp] > energie_b


def test_avancer_attend_la_fin_d_une_operation_en_cours_sur_la_meme_partie():
    import threading

    gm = GestionnaireParties()
    session = gm.creer("normal")
    energie = session.partie.energie[session.camp]
    fini = threading.Event()

    def avancer():
        gm.avancer(session.partie_id)
        fini.set()

    with session.verrou:
        thread = threading.Thread(target=avancer)
        thread.start()
        assert not fini.wait(timeout=0.2), (
            "avancer doit attendre le verrou de la session"
        )
        assert session.partie.energie[session.camp] == energie

    assert fini.wait(timeout=2.0)
    thread.join()
    assert session.partie.energie[session.camp] > energie


def test_meme_client_action_id_en_parallele_ne_pose_qu_un_personnage():
    import threading

    gm = GestionnaireParties()
    session = gm.creer("normal")
    session.partie.energie[session.camp] = 100
    barriere = threading.Barrier(8)
    resultats = []

    def envoyer():
        barriere.wait()
        resultats.append(
            gm.poser(
                session.partie_id,
                session.owner_token,
                "Golem",
                100,
                450,
                client_action_id="unique",
            )
        )

    threads = [threading.Thread(target=envoyer) for _ in range(8)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    assert len(resultats) == 8
    assert len(session.partie.soldats) == 1


def test_simulation_et_poses_concurrentes_gardent_une_energie_coherente():
    """Poses et ticks simultanés : l'énergie ne dépasse jamais le maximum
    et ne devient jamais négative.
    """
    import threading

    gm = GestionnaireParties()
    session = gm.creer("normal")
    max_energie = session.partie.regles.pour(session.camp).energie_max
    arret = threading.Event()
    anomalies = []

    def simuler():
        while not arret.is_set():
            gm.avancer(session.partie_id)
            e = session.partie.energie[session.camp]
            if e < 0 or e > max_energie:
                anomalies.append(e)

    def poser():
        for i in range(200):
            gm.poser(session.partie_id, session.owner_token, "Ninja", 100, 450)
            gm.snapshot(session.partie_id, session.owner_token)

    simulateur = threading.Thread(target=simuler)
    simulateur.start()
    poseurs = [threading.Thread(target=poser) for _ in range(3)]
    for t in poseurs:
        t.start()
    for t in poseurs:
        t.join()
    arret.set()
    simulateur.join()

    assert anomalies == []


def test_recommencer_prend_le_verrou_de_la_session():
    import threading

    gm = GestionnaireParties()
    session = gm.creer("normal")
    ancienne = session.partie
    fini = threading.Event()

    def recommencer():
        gm.recommencer(session.partie_id, session.owner_token)
        fini.set()

    with session.verrou:
        thread = threading.Thread(target=recommencer)
        thread.start()
        assert not fini.wait(timeout=0.2)
        assert session.partie is ancienne

    assert fini.wait(timeout=2.0)
    thread.join()
    assert session.partie is not ancienne
