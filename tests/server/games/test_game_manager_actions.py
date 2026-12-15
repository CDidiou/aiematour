"""API de partie utilisée par le transport : poser_action, abandonner, reconnecter.

Ces trois opérations donnent à la couche réseau ce qu'il lui faut sans qu'elle
touche aux objets du moteur : la réponse d'une action (tick d'application,
rejeu fidèle, identifiant réutilisé), l'abandon volontaire, et la reprise d'un
joueur avec un snapshot pris dans la même section critique. Aucun réseau ici.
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
    x, y = pos or (POSE_A if camp is Camp.A else POSE_B)
    return gm.poser_action(
        session.partie_id, jeton(session, camp), nom, x, y, client_action_id=action_id
    )


# ----------------------------------------------------------------------
# poser_action
# ----------------------------------------------------------------------


def test_une_pose_acceptee_annonce_le_tick_de_son_application(gm, duel):
    for _ in range(3):
        gm.avancer(duel.partie_id)

    reponse = poser(gm, duel, Camp.A, "a1")

    assert reponse.resultat.acceptee
    assert reponse.applied_tick == duel.tick + 1  # prise en compte au prochain pas
    assert not reponse.rejouee and not reponse.conflit
    assert len(duel.partie.soldats) == 1


def test_une_pose_refusee_n_a_pas_de_tick(gm, duel):
    duel.partie.energie[Camp.A] = 0

    reponse = poser(gm, duel, Camp.A, "a1")

    assert not reponse.resultat.acceptee
    assert reponse.applied_tick is None
    assert duel.partie.soldats == []


def test_repeter_une_action_renvoie_le_resultat_d_origine_sans_la_rejouer(gm, duel):
    premiere = poser(gm, duel, Camp.A, "a1")
    gm.avancer(duel.partie_id)  # le temps passe entre l'action et sa répétition

    seconde = poser(gm, duel, Camp.A, "a1")

    assert seconde.rejouee
    assert seconde.resultat == premiere.resultat
    assert seconde.applied_tick == premiere.applied_tick  # le tick d'origine, pas le courant
    assert len(duel.partie.soldats) == 1


def test_repeter_un_refus_renvoie_le_meme_refus(gm, duel):
    duel.partie.energie[Camp.A] = 0
    premier = poser(gm, duel, Camp.A, "a1")
    duel.partie.energie[Camp.A] = 100  # même avec l'énergie revenue : le refus d'origine tient

    second = poser(gm, duel, Camp.A, "a1")

    assert second.rejouee and second.resultat == premier.resultat
    assert second.applied_tick is None
    assert duel.partie.soldats == []


@pytest.mark.parametrize(
    "variante",
    [
        {"nom": "Golem"},  # autre personnage
        {"pos": (101, 450)},  # autre abscisse
        {"pos": (100, 451)},  # autre ordonnée
    ],
)
def test_reutiliser_un_identifiant_avec_un_autre_contenu_est_un_conflit(gm, duel, variante):
    premiere = poser(gm, duel, Camp.A, "a1")

    conflit = poser(gm, duel, Camp.A, "a1", **variante)

    assert conflit.conflit
    assert conflit.resultat == premiere.resultat  # rien d'autre n'a été décidé
    assert len(duel.partie.soldats) == 1  # et rien n'a été exécuté


def test_le_meme_identifiant_chez_deux_joueurs_ne_collisionne_pas(gm, duel):
    a = poser(gm, duel, Camp.A, "x")
    b = poser(gm, duel, Camp.B, "x")

    assert a.resultat.acceptee and b.resultat.acceptee
    assert not b.rejouee and not b.conflit
    assert len(duel.partie.soldats) == 2


def test_une_pose_pendant_une_suspension_est_refusee_puis_acceptee_apres_la_reprise(gm, duel):
    gm.marquer_connecte(duel.partie_id, jeton(duel, Camp.B), connecte=False)

    suspendue = poser(gm, duel, Camp.A, "a1")
    assert suspendue.resultat.code == "partie_suspendue"
    assert suspendue.applied_tick is None

    gm.marquer_connecte(duel.partie_id, jeton(duel, Camp.B), connecte=True)
    reprise = poser(gm, duel, Camp.A, "a1")  # même identifiant : le refus n'a pas été mémorisé

    assert reprise.resultat.acceptee and not reprise.rejouee
    assert len(duel.partie.soldats) == 1


def test_poser_action_refuse_un_jeton_inconnu(gm, duel):
    with pytest.raises(AccesRefuse):
        gm.poser_action(duel.partie_id, "inconnu", "Ninja", *POSE_A, client_action_id="a1")


def test_la_memoire_des_empreintes_suit_l_oubli_des_resultats(gm, duel):
    from aiematour.server.moteur.rules import ResultatAction

    ok = ResultatAction(True, "ok", "")
    for i in range(5):
        duel.memoriser_action(f"id{i}", ok, limite=2, joueur_id="alice", meta=(("Ninja", 1.0, 2.0), i))

    assert len(duel._actions_vues) == 2
    assert len(duel._actions_meta) == 2  # les empreintes des actions oubliées partent avec elles


def test_recommencer_efface_les_empreintes(gm):
    session = gm.creer("normal")
    session.partie.energie[Camp.A] = 100
    gm.poser_action(session.partie_id, session.owner_token, "Ninja", *POSE_A, client_action_id="a1")

    gm.recommencer(session.partie_id, session.owner_token)

    assert session._actions_meta == {}
    nouvelle = gm.poser_action(session.partie_id, session.owner_token, "Ninja", *POSE_A, client_action_id="a1")
    assert not nouvelle.rejouee  # l'identifiant est de nouveau libre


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

    gm.abandonner(duel.partie_id, jeton(duel, Camp.B))  # l'autre « abandonne » après coup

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
    gm.marquer_connecte(duel.partie_id, jeton(duel, Camp.A), connecte=False)  # A part à t=0
    horloge.t = 30.0
    gm.marquer_connecte(duel.partie_id, jeton(duel, Camp.B), connecte=False)  # B part à t=30
    gm.reconnecter(duel.partie_id, jeton(duel, Camp.B), seq=1)  # B revient

    horloge.t = 60.0
    gm.avancer(duel.partie_id)

    assert duel.partie.vainqueur is Camp.B  # A, parti depuis 60 s, a perdu


def test_reconnecter_refuse_un_jeton_inconnu(gm, duel):
    with pytest.raises(AccesRefuse):
        gm.reconnecter(duel.partie_id, "inconnu", seq=1)
