"""Tests des responsabilités d'orchestration et de contrôle Pygame."""

from types import SimpleNamespace

import pytest

pygame = pytest.importorskip("pygame")

from aiematour.client.controls import traiter_evenements
from aiematour.client.game import selectionner_regles
from aiematour.commun.camp import Camp
from aiematour.server.game_manager import GestionnaireParties
from aiematour.server.moteur.rules import NIVEAUX, REGLES_CHEAT, REGLES_NORMAL, Partie


@pytest.mark.parametrize("difficulte", list(NIVEAUX))
def test_selectionner_regles_retourne_le_profil_demande(difficulte):
    config = SimpleNamespace(game=SimpleNamespace(cheat=False))

    assert selectionner_regles(difficulte, config) is NIVEAUX[difficulte]


def test_selectionner_regles_utilise_normal_si_niveau_inconnu():
    config = SimpleNamespace(game=SimpleNamespace(cheat=False))

    assert selectionner_regles("inconnu", config) is REGLES_NORMAL


def test_selectionner_regles_active_le_mode_triche():
    config = SimpleNamespace(game=SimpleNamespace(cheat=True))

    assert selectionner_regles("facile", config) is REGLES_CHEAT


def test_touche_numerique_change_le_personnage_selectionne():
    partie = Partie(regles=REGLES_NORMAL)
    evenement = pygame.event.Event(pygame.KEYDOWN, key=pygame.K_2)

    en_cours, partie_retour, choisi, resultat_action, _ = traiter_evenements(
        [evenement], partie, None, 0, REGLES_NORMAL, None
    )

    assert en_cours is True
    assert partie_retour is partie
    assert choisi == 1
    assert resultat_action is None


def test_echap_demande_la_fermeture():
    partie = Partie(regles=REGLES_NORMAL)
    evenement = pygame.event.Event(pygame.KEYDOWN, key=pygame.K_ESCAPE)

    en_cours, partie_retour, choisi, resultat_action, _ = traiter_evenements(
        [evenement], partie, None, 0, REGLES_NORMAL, None
    )

    assert en_cours is False
    assert resultat_action is None
    assert partie_retour is partie
    assert choisi == 0
    assert resultat_action is None


def test_quitter_est_transmis_par_le_controleur():
    partie = Partie(regles=REGLES_NORMAL)
    evenement = pygame.event.Event(pygame.QUIT)

    en_cours, _, _, _, _ = traiter_evenements(
        [evenement], partie, None, 0, REGLES_NORMAL, None
    )

    assert en_cours is False


def test_clic_de_placement_remonte_le_resultat_du_moteur():
    partie = Partie(regles=REGLES_NORMAL)
    resolution = SimpleNamespace(souris=lambda position: (100, 450))
    evenement = pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=(100, 450))

    en_cours, partie_retour, _, resultat, _ = traiter_evenements(
        [evenement], partie, resolution, 0, REGLES_NORMAL, None
    )

    assert en_cours is True
    assert partie_retour is partie
    assert resultat is not None
    assert resultat.acceptee is True
    assert resultat.code == "ok"
    assert len(partie.soldats) == 1


def test_espace_recommence_une_partie_terminee():
    partie = Partie(regles=REGLES_NORMAL)
    partie.etat = "terminee"
    partie.vainqueur = Camp.A
    resolution = SimpleNamespace(souris=lambda position: None)
    evenement = pygame.event.Event(pygame.KEYDOWN, key=pygame.K_SPACE)

    _, nouvelle_partie, _, _, _ = traiter_evenements(
        [evenement], partie, resolution, 0, REGLES_NORMAL, None
    )

    assert nouvelle_partie is not partie
    assert nouvelle_partie.etat == "en_cours"


def test_clic_de_placement_remonte_aussi_les_refus():
    partie = Partie(regles=REGLES_NORMAL)
    resolution = SimpleNamespace(souris=lambda position: (100, 300))
    evenement = pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=(100, 300))

    _, _, _, resultat, _ = traiter_evenements(
        [evenement], partie, resolution, 0, REGLES_NORMAL, None
    )

    assert resultat is not None
    assert resultat.acceptee is False
    assert resultat.code == "position_invalide"
    assert resultat.message


@pytest.mark.parametrize("vainqueur", [Camp.A, Camp.B, None])
def test_espace_relance_apres_fin_de_partie(vainqueur):
    partie = Partie(regles=REGLES_NORMAL)
    partie.etat = "terminee"
    partie.vainqueur = vainqueur
    evenement = pygame.event.Event(pygame.KEYDOWN, key=pygame.K_SPACE)

    en_cours, partie_retour, _, resultat_action, _ = traiter_evenements(
        [evenement], partie, None, 0, REGLES_NORMAL, None
    )

    assert en_cours is True
    assert partie_retour is not partie
    assert partie_retour.etat == "en_cours"
    assert partie_retour.vainqueur is None
    assert resultat_action is None


def test_espace_ne_relance_pas_une_partie_en_cours():
    partie = Partie(regles=REGLES_NORMAL)
    evenement = pygame.event.Event(pygame.KEYDOWN, key=pygame.K_SPACE)

    _, partie_retour, _, _, _ = traiter_evenements(
        [evenement], partie, None, 0, REGLES_NORMAL, None
    )

    assert partie_retour is partie


def test_espace_ne_fait_rien_pendant_la_partie():
    partie = Partie(regles=REGLES_NORMAL)
    evenement = pygame.event.Event(pygame.KEYDOWN, key=pygame.K_SPACE)

    en_cours, partie_retour, _, resultat_action, _ = traiter_evenements(
        [evenement], partie, None, 0, REGLES_NORMAL, None
    )

    assert en_cours is True
    assert partie_retour is partie
    assert partie_retour.etat == "en_cours"
    assert resultat_action is None


def _ctrl_p():
    return pygame.event.Event(pygame.KEYDOWN, key=pygame.K_p, mod=pygame.KMOD_CTRL)


def test_ctrl_p_refuse_hors_mode_triche_sans_planter():
    gestionnaire = GestionnaireParties()
    session = gestionnaire.creer("normal")

    traiter_evenements(
        [_ctrl_p()],
        session.partie,
        None,
        0,
        REGLES_NORMAL,
        None,
        gestionnaire=gestionnaire,
        session=session,
    )

    assert session.en_pause is False


def test_ctrl_p_bascule_la_pause_en_mode_triche():
    gestionnaire = GestionnaireParties()
    session = gestionnaire.creer("normal", regles=REGLES_CHEAT)

    for attendu in (True, False):
        traiter_evenements(
            [_ctrl_p()],
            session.partie,
            None,
            0,
            REGLES_CHEAT,
            None,
            gestionnaire=gestionnaire,
            session=session,
        )
        assert session.en_pause is attendu


# ----------------------------------------------------------------------
# Pose : le résultat arrive après le tick (decisions.md §7)
# ----------------------------------------------------------------------


def _session_solo(energie):
    from aiematour.server.game_manager import GestionnaireParties

    gm = GestionnaireParties()
    session = gm.creer("normal")
    session.partie.energie[session.camp] = energie
    return gm, session


def test_un_refus_de_pose_est_remonte_au_client_apres_le_tick():
    from aiematour.client.controls import dernier_resultat_de_pose

    gm, session = _session_solo(energie=0)
    gm.programmer_poser(session.partie_id, session.owner_token, "Golem", 100, 450)

    assert dernier_resultat_de_pose(session) is None  # pas encore jugée
    gm.avancer(session.partie_id)
    resultat = dernier_resultat_de_pose(session)

    assert resultat is not None
    assert resultat.acceptee is False
    assert resultat.code == "energie_insuffisante"
    assert dernier_resultat_de_pose(session) is None  # livré une seule fois


def test_une_pose_acceptee_est_remontee_au_client_apres_le_tick():
    from aiematour.client.controls import dernier_resultat_de_pose

    gm, session = _session_solo(energie=100)
    gm.programmer_poser(session.partie_id, session.owner_token, "Golem", 100, 450)
    gm.avancer(session.partie_id)

    resultat = dernier_resultat_de_pose(session)

    assert resultat is not None and resultat.acceptee is True
    assert len(session.partie.soldats) == 1
