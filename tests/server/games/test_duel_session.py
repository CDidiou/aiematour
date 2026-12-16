"""Session de partie à deux joueurs : camps, jetons, déduplication, présence.

Couvre l'étape « modèle de session à deux participants » : un joueur ne peut
agir que pour son camp, la simulation est suspendue dès qu'un joueur humain est
déconnecté, et un joueur absent plus de 60 s abandonne (decisions.md §5, §7,
§11.1 et §11.2). Aucun réseau ici : l'horloge est injectée.
"""

import pytest

from aiematour.commun.camp import Camp
from aiematour.server.game_manager import (
    AccesRefuse,
    GestionnaireParties,
    ModeIncompatible,
    PrivilegeRefuse,
    SessionPartie,
)
from aiematour.server.moteur.rules import REGLES_CHEAT, Partie

# Zones de pose : le camp A joue en bas (y > 300), le camp B en haut (y < 300).
POSE_A = (100, 450)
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


def deconnecter(gm, session, camp):
    gm.marquer_connecte(session.partie_id, jeton(session, camp), connecte=False)


def reconnecter(gm, session, camp):
    gm.marquer_connecte(session.partie_id, jeton(session, camp), connecte=True)


# ----------------------------------------------------------------------
# Création
# ----------------------------------------------------------------------


def test_creer_duel_deux_participants_camps_et_jetons_distincts(duel):
    a, b = duel.participants

    assert (a.joueur_id, a.camp) == ("alice", Camp.A)
    assert (b.joueur_id, b.camp) == ("bob", Camp.B)
    assert a.token != b.token
    assert duel.mode == "duel"
    assert duel.difficulte == "duel"
    assert duel.cheat_mode is False
    assert duel.proprietaire is a
    assert duel.owner_token == a.token
    assert duel.camp is Camp.A


def test_duel_sans_ia():
    gm = GestionnaireParties()
    session = gm.creer_duel("alice", "bob")

    assert session.partie.ia == {}
    for _ in range(400):  # 20 s de jeu : aucune IA ne pose de soldat
        gm.avancer(session.partie_id)
    assert session.partie.soldats == []


def test_duel_refuse_deux_fois_le_meme_joueur(gm):
    with pytest.raises(ValueError):
        gm.creer_duel("alice", "alice")


def test_duel_refuse_le_mode_triche(gm):
    with pytest.raises(ValueError):
        gm.creer_duel("alice", "bob", regles=REGLES_CHEAT)


def test_solo_garde_un_participant_et_les_acces_historiques(gm):
    session = gm.creer("normal", joueur_id="alice")

    assert session.mode == "solo"
    assert [p.joueur_id for p in session.participants] == ["alice"]
    assert session.camp is Camp.A
    assert session.connecte is True
    assert session.owner_token == session.participants[0].token
    assert set(session.partie.ia) == {Camp.B}


# ----------------------------------------------------------------------
# Un joueur n'agit que pour son camp
# ----------------------------------------------------------------------


def test_chaque_joueur_pose_pour_son_camp(gm, duel, poser_et_appliquer):
    ra = poser_et_appliquer(gm, duel, "Ninja", *POSE_A, token=jeton(duel, Camp.A))
    rb = poser_et_appliquer(gm, duel, "Ninja", *POSE_B, token=jeton(duel, Camp.B))

    assert ra.acceptee and rb.acceptee
    assert sorted(s.camp.value for s in duel.partie.soldats) == ["A", "B"]


def test_un_joueur_ne_peut_pas_poser_dans_la_zone_de_l_autre(
    gm, duel, poser_et_appliquer
):
    # Le jeton de B vise la zone de A : refusé, aucun soldat posé.
    resultat = poser_et_appliquer(gm, duel, "Ninja", *POSE_A, token=jeton(duel, Camp.B))

    assert resultat.acceptee is False
    assert resultat.code == "position_invalide"
    assert duel.partie.soldats == []


def test_jeton_inconnu_refuse(gm, duel):
    with pytest.raises(AccesRefuse):
        gm.programmer_poser(duel.partie_id, "jeton-invalide", "Ninja", *POSE_A)
    with pytest.raises(AccesRefuse):
        gm.marquer_connecte(duel.partie_id, "jeton-invalide", connecte=False)


def test_l_energie_est_debitee_sur_le_camp_de_l_auteur(gm, duel, poser_et_appliquer):
    avant_b = duel.partie.energie[Camp.B]

    poser_et_appliquer(gm, duel, "Golem", *POSE_A, token=jeton(duel, Camp.A))

    assert duel.partie.energie[Camp.A] < 100
    assert duel.partie.energie[Camp.B] == avant_b


def test_les_poses_programmees_sont_appliquees_pour_le_bon_camp(gm, duel):
    gm.programmer_poser(duel.partie_id, jeton(duel, Camp.B), "Ninja", *POSE_B)
    gm.programmer_poser(duel.partie_id, jeton(duel, Camp.A), "Ninja", *POSE_A)

    gm.avancer(duel.partie_id)

    assert [s.camp for s in duel.partie.soldats] == [Camp.B, Camp.A]


def test_pause_reservee_au_proprietaire_et_refusee_en_duel(gm, duel):
    for camp in Camp:
        with pytest.raises(PrivilegeRefuse):
            gm.definir_pause(duel.partie_id, jeton(duel, camp), True)
    assert duel.en_pause is False


def test_recommencer_refuse_en_duel(gm, duel):
    with pytest.raises(ModeIncompatible):
        gm.recommencer(duel.partie_id, jeton(duel, Camp.A))


# ----------------------------------------------------------------------
# Snapshots
# ----------------------------------------------------------------------


def test_chaque_joueur_recoit_son_point_de_vue(gm, duel):
    sa = gm.snapshot(duel.partie_id, jeton(duel, Camp.A), seq=1)
    sb = gm.snapshot(duel.partie_id, jeton(duel, Camp.B), seq=1)

    assert sa["payload"]["mon_camp"] == "A"
    assert sb["payload"]["mon_camp"] == "B"


def test_un_joueur_ne_peut_pas_demander_le_point_de_vue_adverse(gm, duel):
    with pytest.raises(AccesRefuse):
        gm.snapshot(duel.partie_id, jeton(duel, Camp.B), seq=1, pour_camp=Camp.A)


def test_aucun_jeton_dans_les_snapshots(gm, duel):
    for camp in Camp:
        texte = str(gm.snapshot(duel.partie_id, jeton(duel, camp), seq=1))
        assert all(p.token not in texte for p in duel.participants)


# ----------------------------------------------------------------------
# Déduplication par (joueur_id, action_id)
# ----------------------------------------------------------------------


def test_meme_action_id_chez_deux_joueurs_ne_collisionne_pas(
    gm, duel, poser_et_appliquer
):
    ra = poser_et_appliquer(
        gm, duel, "Ninja", *POSE_A, token=jeton(duel, Camp.A), client_action_id="x"
    )
    rb = poser_et_appliquer(
        gm, duel, "Ninja", *POSE_B, token=jeton(duel, Camp.B), client_action_id="x"
    )

    assert ra.acceptee and rb.acceptee
    assert len(duel.partie.soldats) == 2


def test_action_repetee_par_le_meme_joueur_n_est_pas_reexecutee(
    gm, duel, poser_et_appliquer
):
    r1 = poser_et_appliquer(
        gm, duel, "Ninja", *POSE_B, token=jeton(duel, Camp.B), client_action_id="x"
    )
    r2 = poser_et_appliquer(
        gm, duel, "Ninja", *POSE_B, token=jeton(duel, Camp.B), client_action_id="x"
    )

    assert r2 is r1
    assert len(duel.partie.soldats) == 1


def test_meme_action_id_programme_par_deux_joueurs_est_execute_deux_fois(gm, duel):
    gm.programmer_poser(
        duel.partie_id, jeton(duel, Camp.A), "Ninja", *POSE_A, client_action_id="x"
    )
    gm.programmer_poser(
        duel.partie_id, jeton(duel, Camp.B), "Ninja", *POSE_B, client_action_id="x"
    )
    # Un doublon du joueur A n'est pas remis en file.
    gm.programmer_poser(
        duel.partie_id, jeton(duel, Camp.A), "Ninja", *POSE_A, client_action_id="x"
    )

    assert len(duel.file_actions) == 2
    gm.avancer(duel.partie_id)
    assert len(duel.partie.soldats) == 2
    assert duel.action_connue("x", "alice").acceptee
    assert duel.action_connue("x", "bob").acceptee


def test_l_historique_est_borne_par_joueur(duel):
    from aiematour.server.moteur.rules import ResultatAction

    ok = ResultatAction(True, "ok", "ok")
    duel.memoriser_action("de-bob", ok, joueur_id="bob")
    for i in range(200):  # Alice sature sa propre fenêtre
        duel.memoriser_action(f"a{i}", ok, joueur_id="alice")

    assert duel.action_connue("de-bob", "bob") is ok
    assert duel.action_connue("a0", "alice") is None
    assert duel.action_connue("a199", "alice") is ok


# ----------------------------------------------------------------------
# Suspension immédiate
# ----------------------------------------------------------------------


def test_la_deconnexion_d_un_joueur_suspend_toute_la_partie(gm, duel):
    avant = (duel.partie.energie[Camp.A], duel.partie.energie[Camp.B])
    deconnecter(gm, duel, Camp.B)  # Alice reste connectée

    gm.avancer(duel.partie_id)

    assert duel.connecte is False
    assert duel.tick == 0
    assert (duel.partie.energie[Camp.A], duel.partie.energie[Camp.B]) == avant


def test_aucune_pose_n_est_traitee_pendant_la_suspension(gm, duel):
    gm.programmer_poser(
        duel.partie_id, jeton(duel, Camp.A), "Ninja", *POSE_A
    )  # avant la coupure
    deconnecter(gm, duel, Camp.B)

    accuse = gm.programmer_poser(
        duel.partie_id, jeton(duel, Camp.A), "Ninja", *POSE_A, client_action_id="x"
    )
    gm.avancer(duel.partie_id)

    assert accuse.resultat is not None
    assert accuse.resultat.acceptee is False
    assert accuse.resultat.code == "partie_suspendue"
    assert not accuse.en_attente  # refusée à la soumission, pas mise en file
    assert duel.partie.soldats == []
    assert (
        len(duel.file_actions) == 1
    )  # celle d'avant la coupure : en file, non traitée


def test_un_refus_de_suspension_n_est_pas_memorise(gm, duel, poser_et_appliquer):
    deconnecter(gm, duel, Camp.B)
    gm.programmer_poser(
        duel.partie_id, jeton(duel, Camp.A), "Ninja", *POSE_A, client_action_id="x"
    )
    reconnecter(gm, duel, Camp.B)

    resultat = poser_et_appliquer(
        gm, duel, "Ninja", *POSE_A, token=jeton(duel, Camp.A), client_action_id="x"
    )

    assert resultat.acceptee is True
    assert len(duel.partie.soldats) == 1


def test_reprise_avant_60_s_rend_la_partie_au_meme_tick(gm, horloge, duel):
    for _ in range(5):
        gm.avancer(duel.partie_id)
    assert duel.tick == 5
    deconnecter(gm, duel, Camp.B)

    horloge.t = 59.0
    gm.avancer(duel.partie_id)
    assert duel.tick == 5
    assert duel.partie.etat == "en_cours"

    reconnecter(gm, duel, Camp.B)
    gm.avancer(duel.partie_id)

    assert duel.tick == 6  # ni remis à zéro, ni avancé pendant l'absence
    assert duel.raison_fin is None


def test_la_file_programmee_avant_la_suspension_est_traitee_a_la_reprise(gm, duel):
    gm.programmer_poser(duel.partie_id, jeton(duel, Camp.A), "Ninja", *POSE_A)
    deconnecter(gm, duel, Camp.B)
    reconnecter(gm, duel, Camp.B)

    gm.avancer(duel.partie_id)

    assert len(duel.partie.soldats) == 1


# ----------------------------------------------------------------------
# Abandon à 60 s
# ----------------------------------------------------------------------


def test_abandon_exactement_a_60_s(gm, horloge, duel):
    deconnecter(gm, duel, Camp.B)

    horloge.t = 59.99
    gm.avancer(duel.partie_id)
    assert duel.partie.etat == "en_cours"

    horloge.t = 60.0
    gm.avancer(duel.partie_id)

    assert duel.partie.etat == "terminee"
    assert duel.partie.vainqueur is Camp.A
    assert duel.raison_fin == "abandon"


def test_l_abandon_est_visible_dans_les_snapshots(gm, horloge, duel):
    deconnecter(gm, duel, Camp.B)
    horloge.t = 60.0
    gm.avancer(duel.partie_id)

    gagnant = gm.snapshot(duel.partie_id, jeton(duel, Camp.A), seq=1)["payload"]
    perdant = gm.snapshot(duel.partie_id, jeton(duel, Camp.B), seq=1)["payload"]

    assert gagnant["etat"] == "victoire"
    assert perdant["etat"] == "defaite"
    assert gagnant["raison_fin"] == perdant["raison_fin"] == "abandon"


def test_le_proprietaire_peut_aussi_abandonner(gm, horloge, duel):
    deconnecter(gm, duel, Camp.A)
    horloge.t = 61.0
    gm.avancer(duel.partie_id)

    assert duel.partie.vainqueur is Camp.B


def test_repeter_deconnecte_ne_repousse_pas_l_echeance(gm, horloge, duel):
    deconnecter(gm, duel, Camp.B)
    horloge.t = 50.0
    deconnecter(gm, duel, Camp.B)  # ex. un heartbeat mal interprété

    horloge.t = 60.0
    gm.avancer(duel.partie_id)

    assert duel.raison_fin == "abandon"


def test_deux_joueurs_deconnectes_la_partie_reste_suspendue(gm, horloge, duel):
    deconnecter(gm, duel, Camp.A)
    horloge.t = 30.0
    deconnecter(gm, duel, Camp.B)

    horloge.t = 59.0
    gm.avancer(duel.partie_id)
    assert duel.tick == 0
    assert duel.partie.etat == "en_cours"


def test_deux_deconnectes_le_premier_parti_abandonne(gm, horloge, duel):
    deconnecter(gm, duel, Camp.A)
    horloge.t = 30.0
    deconnecter(gm, duel, Camp.B)

    horloge.t = 60.0  # échéance d'Alice ; celle de Bob est à 90 s
    gm.avancer(duel.partie_id)
    assert duel.partie.vainqueur is Camp.B

    horloge.t = 95.0  # l'échéance de Bob ne change plus rien
    gm.avancer(duel.partie_id)
    assert duel.partie.vainqueur is Camp.B


def test_la_fenetre_est_suivie_par_joueur(gm, horloge, duel):
    deconnecter(gm, duel, Camp.A)
    horloge.t = 40.0
    reconnecter(gm, duel, Camp.A)  # Alice revient
    deconnecter(gm, duel, Camp.B)  # puis Bob part : son délai repart de 40 s

    horloge.t = 99.0
    gm.avancer(duel.partie_id)
    assert duel.partie.etat == "en_cours"

    horloge.t = 100.0
    gm.avancer(duel.partie_id)
    assert duel.partie.vainqueur is Camp.A


def test_une_reprise_tardive_ne_ressuscite_pas_la_partie(gm, horloge, duel):
    deconnecter(gm, duel, Camp.B)
    horloge.t = 61.0
    reconnecter(gm, duel, Camp.B)  # avant que la boucle n'ait vérifié

    assert duel.partie.etat == "terminee"
    assert duel.partie.vainqueur is Camp.A
    assert duel.raison_fin == "abandon"


def test_pas_d_abandon_sur_une_partie_deja_terminee(gm, horloge, duel):
    duel.partie.etat = "terminee"
    duel.partie.vainqueur = Camp.B
    deconnecter(gm, duel, Camp.B)

    horloge.t = 120.0
    gm.avancer(duel.partie_id)

    assert duel.partie.vainqueur is Camp.B
    assert duel.raison_fin is None


def test_la_conservation_apres_abandon_court_depuis_l_abandon():
    horloge = Horloge()
    gm = GestionnaireParties(
        ttl_abandon_secondes=300.0,
        delai_reconnexion_secondes=60.0,
        horloge=horloge,
    )
    session = gm.creer_duel("alice", "bob")
    gm.marquer_connecte(session.partie_id, session.participants[1].token, False)
    horloge.t = 60.0
    gm.avancer(session.partie_id)  # abandon à t = 60

    horloge.t = 359.0
    assert gm.purger_abandonnees() == 0
    horloge.t = 360.0
    assert gm.purger_abandonnees() == 1


# ----------------------------------------------------------------------
# Solo : mêmes règles de présence
# ----------------------------------------------------------------------


def test_solo_suspendu_puis_abandonne(horloge):
    gm = GestionnaireParties(delai_reconnexion_secondes=60.0, horloge=horloge)
    session = gm.creer("normal")
    gm.marquer_connecte(session.partie_id, session.owner_token, connecte=False)

    gm.avancer(session.partie_id)
    assert session.tick == 0  # IA et simulation suspendues

    horloge.t = 60.0
    gm.avancer(session.partie_id)
    assert session.partie.etat == "terminee"
    assert session.raison_fin == "abandon"


def test_recommencer_solo_conserve_l_ia_et_remet_la_presence_a_zero(gm):
    session = gm.creer("normal")
    gm.marquer_connecte(session.partie_id, session.owner_token, connecte=False)

    nouvelle = gm.recommencer(session.partie_id, session.owner_token)

    assert set(nouvelle.partie.ia) == {Camp.B}
    assert nouvelle.connecte is True
    assert nouvelle.raison_fin is None


# ----------------------------------------------------------------------
# Moteur : abandon
# ----------------------------------------------------------------------


def test_partie_terminer_par_abandon():
    partie = Partie()
    partie.terminer_par_abandon(Camp.A)

    assert partie.etat == "terminee"
    assert partie.vainqueur is Camp.B
    assert partie.issue_pour(Camp.A) == "defaite"
    assert partie.issue_pour(Camp.B) == "victoire"


def test_partie_terminer_par_abandon_est_sans_effet_si_deja_terminee():
    partie = Partie()
    partie.etat = "terminee"
    partie.vainqueur = Camp.A

    partie.terminer_par_abandon(Camp.A)

    assert partie.vainqueur is Camp.A
