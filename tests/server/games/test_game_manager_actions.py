"""API de partie utilisée par le transport : programmer_poser, abandonner, reconnecter.

Contrat de la pose (decisions.md §7) : une commande est mise en file, appliquée
au début du prochain tick, et son résultat métier est livré *après* son
exécution (``SessionPartie.retirer_poses_executees``). L'accusé de mise en file
ne vaut pas acceptation. Aucun réseau ici.
"""

import pytest

from aiematour.commun.camp import Camp
from aiematour.server.game_manager import (
    AccesRefuse,
    GestionnaireParties,
    SessionPartie,
)

POSE_A = (100, 450)  # le camp A joue en bas, le camp B en haut
POSE_B = (100, 150)


class Horloge:
    def __init__(self) -> None:
        self.t = 0.0

    def __call__(self) -> float:
        return self.t


@pytest.fixture
def horloge():
    return Horloge()


@pytest.fixture
def gm(horloge):
    return GestionnaireParties(delai_reconnexion_secondes=60.0, horloge=horloge)


@pytest.fixture
def duel(gm):
    session = gm.creer_duel("alice", "bob", seed=1)
    for camp in Camp:
        session.partie.energie[camp] = 100
    return session


def jeton(session: SessionPartie, camp: Camp) -> str:
    return next(p.token for p in session.participants if p.camp is camp)


def poser(gm, session, camp, action_id, nom="Ninja", pos=None):
    """Soumet une pose : renvoie l'accusé du gestionnaire (rien n'est encore appliqué)."""
    x, y = pos or (POSE_A if camp is Camp.A else POSE_B)
    return gm.programmer_poser(
        session.partie_id, jeton(session, camp), nom, x, y, client_action_id=action_id
    )


# ----------------------------------------------------------------------
# programmer_poser : accusé de mise en file
# ----------------------------------------------------------------------


def test_une_pose_est_mise_en_file_sans_etre_appliquee_ni_jugee(gm, duel):
    for _ in range(3):
        gm.avancer(duel.partie_id)

    accuse = poser(gm, duel, Camp.A, "a1")

    assert accuse.en_attente
    assert accuse.resultat is None  # l'accusé ne vaut pas acceptation
    assert accuse.applied_tick == duel.tick + 1
    assert not accuse.rejouee and not accuse.conflit
    assert duel.partie.soldats == []  # rien n'est posé avant le tick
    assert duel.retirer_poses_executees() == []


def test_un_refus_metier_n_est_connu_qu_apres_l_execution(gm, duel):
    duel.partie.energie[Camp.A] = 0

    accuse = poser(gm, duel, Camp.A, "a1")
    assert accuse.en_attente and accuse.resultat is None

    gm.avancer(duel.partie_id)

    (pose,) = duel.retirer_poses_executees()
    assert pose.client_action_id == "a1" and pose.joueur_id == "alice"
    assert not pose.resultat.acceptee
    assert pose.resultat.code == "energie_insuffisante"
    assert pose.applied_tick is None
    assert duel.partie.soldats == []


def test_une_pose_acceptee_est_livree_avec_son_tick_d_application(gm, duel):
    for _ in range(3):
        gm.avancer(duel.partie_id)
    duel.retirer_poses_executees()

    poser(gm, duel, Camp.A, "a1")
    gm.avancer(duel.partie_id)

    (pose,) = duel.retirer_poses_executees()
    assert pose.resultat.acceptee
    assert pose.applied_tick == 4
    assert len(duel.partie.soldats) == 1
    assert duel.retirer_poses_executees() == []  # livrée une seule fois


def test_les_poses_sans_identifiant_sont_aussi_livrees(gm):
    session = gm.creer("normal")
    session.partie.energie[session.camp] = 100
    gm.programmer_poser(session.partie_id, session.owner_token, "Golem", -100, 450)

    gm.avancer(session.partie_id)

    (pose,) = session.retirer_poses_executees()
    assert pose.client_action_id is None
    assert pose.resultat.code == "position_invalide"


def test_les_resultats_suivent_l_ordre_d_arrivee_et_chacun_a_son_joueur(gm, duel):
    poser(gm, duel, Camp.B, "b1", pos=POSE_A)  # zone de A : refusée
    poser(gm, duel, Camp.A, "a1")

    gm.avancer(duel.partie_id)

    poses = duel.retirer_poses_executees()
    assert [(p.joueur_id, p.client_action_id, p.resultat.acceptee) for p in poses] == [
        ("bob", "b1", False),
        ("alice", "a1", True),
    ]


# ----------------------------------------------------------------------
# Idempotence et conflits
# ----------------------------------------------------------------------


def test_repeter_une_action_en_file_ne_la_remet_pas_en_file(gm, duel):
    poser(gm, duel, Camp.A, "a1")

    doublon = poser(gm, duel, Camp.A, "a1")

    assert doublon.en_attente and not doublon.conflit
    assert len(duel.file_actions) == 1
    gm.avancer(duel.partie_id)
    assert len(duel.partie.soldats) == 1


def test_repeter_une_action_executee_renvoie_le_resultat_d_origine_sans_la_rejouer(
    gm, duel
):
    poser(gm, duel, Camp.A, "a1")
    gm.avancer(duel.partie_id)
    (premiere,) = duel.retirer_poses_executees()
    gm.avancer(duel.partie_id)  # le temps passe entre l'action et sa répétition

    seconde = poser(gm, duel, Camp.A, "a1")

    assert seconde.rejouee and not seconde.en_attente
    assert seconde.resultat == premiere.resultat
    assert (
        seconde.applied_tick == premiere.applied_tick
    )  # le tick d'origine, pas le courant
    assert len(duel.partie.soldats) == 1
    assert duel.file_actions == type(duel.file_actions)()  # rien remis en file
    assert duel.retirer_poses_executees() == []


def test_repeter_un_refus_renvoie_le_meme_refus(gm, duel):
    duel.partie.energie[Camp.A] = 0
    poser(gm, duel, Camp.A, "a1")
    gm.avancer(duel.partie_id)
    (premier,) = duel.retirer_poses_executees()
    duel.partie.energie[Camp.A] = (
        100  # même avec l'énergie revenue : le refus d'origine tient
    )

    second = poser(gm, duel, Camp.A, "a1")

    assert second.rejouee and second.resultat == premier.resultat
    assert second.applied_tick is None
    gm.avancer(duel.partie_id)
    assert duel.partie.soldats == []


@pytest.mark.parametrize(
    "variante",
    [
        {"nom": "Golem"},  # autre personnage
        {"pos": (101, 450)},  # autre abscisse
        {"pos": (100, 451)},  # autre ordonnée
    ],
)
def test_reutiliser_un_identifiant_avec_un_autre_contenu_est_un_conflit(
    gm, duel, variante
):
    poser(gm, duel, Camp.A, "a1")
    gm.avancer(duel.partie_id)
    (premiere,) = duel.retirer_poses_executees()

    conflit = poser(gm, duel, Camp.A, "a1", **variante)

    assert conflit.conflit
    assert conflit.resultat == premiere.resultat  # rien d'autre n'a été décidé
    gm.avancer(duel.partie_id)
    assert len(duel.partie.soldats) == 1  # et rien n'a été exécuté


def test_conflit_aussi_pour_une_action_encore_en_file(gm, duel):
    poser(gm, duel, Camp.A, "a1")

    conflit = poser(gm, duel, Camp.A, "a1", nom="Golem")

    assert conflit.conflit and conflit.resultat is None
    assert len(duel.file_actions) == 1


def test_le_meme_identifiant_chez_deux_joueurs_ne_collisionne_pas(gm, duel):
    a = poser(gm, duel, Camp.A, "x")
    b = poser(gm, duel, Camp.B, "x")
    gm.avancer(duel.partie_id)

    assert a.en_attente and b.en_attente
    assert not b.rejouee and not b.conflit
    assert [p.resultat.acceptee for p in duel.retirer_poses_executees()] == [True, True]
    assert len(duel.partie.soldats) == 2


# ----------------------------------------------------------------------
# Suspension
# ----------------------------------------------------------------------


def test_une_pose_pendant_une_suspension_est_refusee_puis_acceptee_apres_la_reprise(
    gm, duel
):
    gm.marquer_connecte(duel.partie_id, jeton(duel, Camp.B), connecte=False)

    suspendue = poser(gm, duel, Camp.A, "a1")
    assert suspendue.resultat is not None
    assert suspendue.resultat.code == "partie_suspendue"
    assert not suspendue.en_attente and suspendue.applied_tick is None
    assert len(duel.file_actions) == 0

    gm.marquer_connecte(duel.partie_id, jeton(duel, Camp.B), connecte=True)
    reprise = poser(
        gm, duel, Camp.A, "a1"
    )  # même identifiant : le refus n'a pas été mémorisé

    assert reprise.en_attente and not reprise.rejouee
    gm.avancer(duel.partie_id)
    assert len(duel.partie.soldats) == 1


def test_programmer_poser_refuse_un_jeton_inconnu(gm, duel):
    with pytest.raises(AccesRefuse):
        gm.programmer_poser(
            duel.partie_id, "inconnu", "Ninja", *POSE_A, client_action_id="a1"
        )


def test_la_memoire_des_empreintes_suit_l_oubli_des_resultats(gm, duel):
    from aiematour.server.moteur.rules import ResultatAction

    ok = ResultatAction(True, "ok", "")
    for i in range(5):
        duel.memoriser_action(
            f"id{i}", ok, limite=2, joueur_id="alice", meta=(("Ninja", 1.0, 2.0), i)
        )

    assert len(duel._actions_vues) == 2
    assert (
        len(duel._actions_meta) == 2
    )  # les empreintes des actions oubliées partent avec elles


def test_recommencer_efface_empreintes_file_et_resultats_livres(gm):
    session = gm.creer("normal")
    session.partie.energie[Camp.A] = 100
    gm.programmer_poser(
        session.partie_id, session.owner_token, "Ninja", *POSE_A, client_action_id="a1"
    )
    gm.avancer(session.partie_id)
    gm.programmer_poser(
        session.partie_id, session.owner_token, "Ninja", *POSE_A, client_action_id="a2"
    )

    gm.recommencer(session.partie_id, session.owner_token)

    assert session._actions_meta == {}
    assert session._actions_en_attente == {}
    assert session.retirer_poses_executees() == []
    session.partie.energie[Camp.A] = 100
    nouvelle = gm.programmer_poser(
        session.partie_id, session.owner_token, "Ninja", *POSE_A, client_action_id="a1"
    )
    assert (
        nouvelle.en_attente and not nouvelle.rejouee
    )  # l'identifiant est de nouveau libre


# ----------------------------------------------------------------------
# abandonner
# ----------------------------------------------------------------------


def test_abandonner_en_duel_donne_la_victoire_a_l_adversaire(gm, duel):
    gm.abandonner(duel.partie_id, jeton(duel, Camp.A))

    assert duel.partie.etat == "terminee"
    assert duel.partie.vainqueur is Camp.B
    assert duel.raison_fin == "abandon"


def test_abandonner_en_solo_donne_la_victoire_a_l_ia(gm):
    session = gm.creer("normal")

    gm.abandonner(session.partie_id, session.owner_token)

    assert session.partie.vainqueur is Camp.B
    assert session.raison_fin == "abandon"


def test_abandonner_est_idempotent_et_ne_change_pas_une_issue_deja_acquise(gm, duel):
    gm.abandonner(duel.partie_id, jeton(duel, Camp.A))

    gm.abandonner(
        duel.partie_id, jeton(duel, Camp.B)
    )  # l'autre « abandonne » après coup

    assert duel.partie.vainqueur is Camp.B  # inchangé


def test_abandonner_ne_touche_pas_une_partie_terminee_naturellement(gm, duel):
    duel.partie.etat = "terminee"
    duel.partie.vainqueur = Camp.A

    gm.abandonner(duel.partie_id, jeton(duel, Camp.A))

    assert duel.partie.vainqueur is Camp.A
    assert duel.raison_fin is None


def test_abandonner_refuse_un_jeton_inconnu(gm, duel):
    with pytest.raises(AccesRefuse):
        gm.abandonner(duel.partie_id, "inconnu")
    assert duel.partie.etat == "en_cours"


def test_abandonner_est_possible_pendant_une_suspension(gm, duel):
    gm.marquer_connecte(duel.partie_id, jeton(duel, Camp.B), connecte=False)

    gm.abandonner(duel.partie_id, jeton(duel, Camp.A))

    assert duel.partie.vainqueur is Camp.B


# ----------------------------------------------------------------------
# reconnecter
# ----------------------------------------------------------------------


def test_reconnecter_marque_le_joueur_present_et_renvoie_son_snapshot(gm, duel):
    gm.marquer_connecte(duel.partie_id, jeton(duel, Camp.B), connecte=False)
    assert not gm.doit_avancer(duel)

    snapshot = gm.reconnecter(duel.partie_id, jeton(duel, Camp.B), seq=7)

    assert gm.doit_avancer(duel)  # la simulation peut reprendre
    assert snapshot["type"] == "snapshot"
    assert snapshot["seq"] == 7
    assert snapshot["payload"]["mon_camp"] == "B"  # le point de vue de ce joueur
    assert snapshot["tick"] == duel.tick


def test_reconnecter_ne_laisse_pas_la_simulation_avancer_avant_le_snapshot(gm, duel):
    """Le snapshot est figé à l'instant de la reprise : aucun pas entre les deux."""
    gm.marquer_connecte(duel.partie_id, jeton(duel, Camp.B), connecte=False)
    for _ in range(3):
        gm.avancer(duel.partie_id)  # suspendue : le tick ne bouge pas
    assert duel.tick == 0

    snapshot = gm.reconnecter(duel.partie_id, jeton(duel, Camp.B), seq=1)

    assert snapshot["tick"] == 0
    gm.avancer(duel.partie_id)
    assert duel.tick == 1  # la reprise a bien eu lieu


def test_une_reprise_tardive_applique_d_abord_l_abandon(gm, duel, horloge):
    gm.marquer_connecte(duel.partie_id, jeton(duel, Camp.B), connecte=False)
    horloge.t = 60.0

    snapshot = gm.reconnecter(duel.partie_id, jeton(duel, Camp.B), seq=1)

    assert snapshot["payload"]["etat"] == "defaite"  # B a abandonné
    assert snapshot["payload"]["raison_fin"] == "abandon"
    assert not gm.doit_avancer(duel)


def test_reconnecter_ne_prolonge_pas_la_fenetre_de_l_autre_joueur(gm, duel, horloge):
    gm.marquer_connecte(
        duel.partie_id, jeton(duel, Camp.A), connecte=False
    )  # A part à t=0
    horloge.t = 30.0
    gm.marquer_connecte(
        duel.partie_id, jeton(duel, Camp.B), connecte=False
    )  # B part à t=30
    gm.reconnecter(duel.partie_id, jeton(duel, Camp.B), seq=1)  # B revient

    horloge.t = 60.0
    gm.avancer(duel.partie_id)

    assert duel.partie.vainqueur is Camp.B  # A, parti depuis 60 s, a perdu


def test_reconnecter_refuse_un_jeton_inconnu(gm, duel):
    with pytest.raises(AccesRefuse):
        gm.reconnecter(duel.partie_id, "inconnu", seq=1)
