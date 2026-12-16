"""Tests du gestionnaire de parties indépendantes."""

import pytest

from aiematour.server.game_manager import (
    AccesRefuse,
    GestionnaireParties,
    PartieInconnue,
)
from aiematour.server.serializer import serialiser_partie


def test_creer_attribue_id_et_token_uniques():
    gm = GestionnaireParties()
    a = gm.creer("normal")
    b = gm.creer("facile")

    assert a.partie_id != b.partie_id
    assert a.owner_token != b.owner_token
    assert a.partie is not b.partie
    assert a.partie.ia is not b.partie.ia
    assert gm.nombre_parties() == 2


def test_parties_ne_partagent_pas_l_etat(poser_et_appliquer):
    gm = GestionnaireParties()
    a = gm.creer("normal")
    b = gm.creer("normal")

    a.partie.energie[a.camp] = 10
    resultat = poser_et_appliquer(gm, a, "Golem", 100, 450)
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
        gm.programmer_poser(session.partie_id, "token-invalide", "Golem", 100, 450)


def test_partie_inconnue():
    gm = GestionnaireParties()
    with pytest.raises(PartieInconnue):
        gm.obtenir("inconnu")


def test_snapshot_v1_utilise_le_seq_fourni_sans_exposer_le_token():
    gm = GestionnaireParties()
    session = gm.creer("normal")

    s1 = gm.snapshot(session.partie_id, session.owner_token, seq=1)
    s2 = gm.snapshot(session.partie_id, session.owner_token, seq=2)

    assert (s1["seq"], s2["seq"]) == (1, 2)
    assert s1["type"] == "snapshot"
    assert s1["partie_id"] == session.partie_id
    assert s1["tick"] == session.tick
    assert s1["payload"]["etat"] == "en_cours"
    assert "owner_token" not in str(s1)
    assert len(s1["payload"]["tours"]) == session.partie.regles.nombre_tours * 2


def test_poser_idempotent_avec_client_action_id(poser_et_appliquer):
    gm = GestionnaireParties()
    session = gm.creer("cheat")  # énergie abondante

    r1 = poser_et_appliquer(gm, session, "Ninja", 120, 450, client_action_id="action-1")
    r2 = poser_et_appliquer(gm, session, "Ninja", 120, 450, client_action_id="action-1")

    assert r1.acceptee is True
    assert r2 is r1 or (r2.acceptee is True and r2.code == r1.code)
    assert len(session.partie.soldats) == 1


def test_avancer_est_suspendu_des_la_deconnexion():
    """Aucun délai de grâce : la simulation s'arrête à l'instant de la
    déconnexion (decisions.md §11.2), sans attendre qu'une temporisation expire.
    """
    gm = GestionnaireParties(horloge=lambda: 0.0)
    session = gm.creer("normal")
    energie_avant = session.partie.energie[session.camp]

    gm.marquer_connecte(session.partie_id, session.owner_token, connecte=False)
    gm.avancer(session.partie_id)  # même instant : l'horloge n'a pas bougé

    assert session.tick == 0
    assert session.partie.energie[session.camp] == energie_avant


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


def test_recommencer_conserve_id_et_token(poser_et_appliquer):
    gm = GestionnaireParties()
    session = gm.creer("facile")
    poser_et_appliquer(gm, session, "Archer", 100, 450)
    assert session.partie.soldats

    nouvelle = gm.recommencer(session.partie_id, session.owner_token)

    assert nouvelle.partie_id == session.partie_id
    assert nouvelle.owner_token == session.owner_token
    assert nouvelle.partie.soldats == []
    assert nouvelle.difficulte == "facile"


def test_serialiser_partie_structure_minimale():
    gm = GestionnaireParties()
    session = gm.creer("normal")
    msg = serialiser_partie(session, seq=3)

    assert msg["type"] == "snapshot"
    assert msg["seq"] == 3
    etat = msg["payload"]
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


def test_meme_client_action_id_en_parallele_ne_pose_qu_un_personnage(
    poser_et_appliquer,
):
    import threading

    gm = GestionnaireParties()
    session = gm.creer("normal")
    session.partie.energie[session.camp] = 100
    barriere = threading.Barrier(8)
    resultats = []

    def envoyer():
        barriere.wait()
        resultats.append(
            poser_et_appliquer(
                gm, session, "Golem", 100, 450, client_action_id="unique"
            )
        )

    threads = [threading.Thread(target=envoyer) for _ in range(8)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    assert len(resultats) == 8
    assert len(session.partie.soldats) == 1


def test_simulation_et_poses_concurrentes_gardent_une_energie_coherente(
    poser_et_appliquer,
):
    """Poses et ticks simultanés : l'énergie ne dépasse jamais le maximum
    et ne devient jamais négative.
    """
    import threading

    gm = GestionnaireParties()
    session = gm.creer("normal")
    max_energie = session.partie.regles.pour(session.camp).energie_max
    arret = threading.Event()
    anomalies = []
    # Une exception levée dans un thread ne fait pas échouer le test : on la
    # collecte pour l'asserter, sinon le test passerait sans rien vérifier.
    erreurs: list[BaseException] = []

    def surveiller(cible):
        def executer():
            try:
                cible()
            except BaseException as exc:  # noqa: BLE001
                erreurs.append(exc)
                arret.set()

        return executer

    def simuler():
        while not arret.is_set():
            gm.avancer(session.partie_id)
            e = session.partie.energie[session.camp]
            if e < 0 or e > max_energie:
                anomalies.append(e)

    def poser():
        for i in range(200):
            poser_et_appliquer(gm, session, "Ninja", 100, 450)
            gm.snapshot(session.partie_id, session.owner_token, seq=i + 1)

    simulateur = threading.Thread(target=surveiller(simuler))
    simulateur.start()
    poseurs = [threading.Thread(target=surveiller(poser)) for _ in range(3)]
    for t in poseurs:
        t.start()
    for t in poseurs:
        t.join()
    arret.set()
    simulateur.join()

    assert erreurs == []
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


def test_programmer_poser_ne_pose_pas_immediatement():
    gm = GestionnaireParties()
    session = gm.creer("cheat")

    gm.programmer_poser(
        session.partie_id,
        session.owner_token,
        "Golem",
        100,
        450,
    )

    assert len(session.partie.soldats) == 0
    assert len(session.file_actions) == 1
    assert session.tick == 0


def test_action_executee_au_debut_du_tick():
    gm = GestionnaireParties()
    session = gm.creer("cheat")

    gm.programmer_poser(
        session.partie_id,
        session.owner_token,
        "Golem",
        100,
        450,
    )

    gm.avancer(session.partie_id)

    assert len(session.partie.soldats) == 1
    assert len(session.file_actions) == 0
    assert session.tick == 1


def test_plusieurs_actions_sont_executees_dans_l_ordre():
    gm = GestionnaireParties()
    session = gm.creer("cheat")
    session.partie.energie[session.camp] = 1000
    for nom, x in [
        ("Golem", 100),
        ("Archer", 150),
        ("Ninja", 200),
    ]:
        gm.programmer_poser(
            session.partie_id,
            session.owner_token,
            nom,
            x,
            450,
        )

    assert len(session.partie.soldats) == 0

    gm.avancer(session.partie_id)

    assert len(session.partie.soldats) == 3
    assert [s.perso.nom for s in session.partie.soldats] == [
        "Golem",
        "Archer",
        "Ninja",
    ]


def test_compteur_tick_independant_par_partie():
    gm = GestionnaireParties()

    a = gm.creer("normal")
    b = gm.creer("normal")

    gm.avancer(a.partie_id)
    gm.avancer(a.partie_id)
    gm.avancer(b.partie_id)

    assert a.tick == 2
    assert b.tick == 1


def test_recommencer_reinitialise_file_et_tick():
    gm = GestionnaireParties()
    session = gm.creer("cheat")

    gm.programmer_poser(
        session.partie_id,
        session.owner_token,
        "Golem",
        100,
        450,
    )

    gm.avancer(session.partie_id)

    gm.programmer_poser(
        session.partie_id,
        session.owner_token,
        "Archer",
        150,
        450,
    )

    gm.recommencer(
        session.partie_id,
        session.owner_token,
    )

    assert session.tick == 0
    assert len(session.file_actions) == 0
    assert len(session.partie.soldats) == 0


def test_action_differee_peut_etre_refusee_a_execution():
    gm = GestionnaireParties()
    session = gm.creer("normal")

    accuse = gm.programmer_poser(
        session.partie_id,
        session.owner_token,
        "Golem",
        -100,
        450,
        client_action_id="pose-invalide",
    )
    assert accuse.en_attente and accuse.applied_tick == 1
    assert accuse.resultat is None  # l'accusé ne préjuge pas de l'issue
    assert session.partie.soldats == []

    gm.avancer(session.partie_id)

    resultat = session.action_connue("pose-invalide")
    assert resultat is not None
    assert resultat.acceptee is False
    assert resultat.code == "position_invalide"
    (pose,) = session.retirer_poses_executees()  # et le client en est informé
    assert pose.client_action_id == "pose-invalide"
    assert pose.resultat == resultat
    assert pose.applied_tick is None
    assert session.partie.soldats == []
    assert session.tick == 1


def test_commande_pause_refusee_hors_mode_triche():
    from aiematour.server.game_manager import PrivilegeRefuse

    gm = GestionnaireParties()
    session = gm.creer("normal")
    with pytest.raises(PrivilegeRefuse):
        gm.definir_pause(session.partie_id, session.owner_token, True)
    assert session.en_pause is False


def test_commande_pause_autorisee_en_mode_triche_et_bloque_tick():
    gm = GestionnaireParties()
    session = gm.creer("cheat")
    gm.definir_pause(session.partie_id, session.owner_token, True)
    gm.avancer(session.partie_id)
    assert session.en_pause is True
    assert session.tick == 0
    gm.definir_pause(session.partie_id, session.owner_token, False)
    gm.avancer(session.partie_id)
    assert session.tick == 1
