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

    en_cours, choisi, resultat_action, _ = traiter_evenements(
        [evenement], partie, None, 0, None
    )

    assert en_cours is True
    assert choisi == 1
    assert resultat_action is None


def test_echap_demande_la_fermeture():
    partie = Partie(regles=REGLES_NORMAL)
    evenement = pygame.event.Event(pygame.KEYDOWN, key=pygame.K_ESCAPE)

    en_cours, choisi, resultat_action, _ = traiter_evenements(
        [evenement], partie, None, 0, None
    )

    assert en_cours is False
    assert choisi == 0
    assert resultat_action is None


def test_quitter_est_transmis_par_le_controleur():
    partie = Partie(regles=REGLES_NORMAL)
    evenement = pygame.event.Event(pygame.QUIT)

    en_cours, _, _, _ = traiter_evenements([evenement], partie, None, 0, None)

    assert en_cours is False


def test_clic_de_placement_remonte_le_resultat_du_moteur():
    partie = Partie(regles=REGLES_NORMAL)
    resolution = SimpleNamespace(souris=lambda position: (100, 450))
    evenement = pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=(100, 450))

    en_cours, _, resultat, _ = traiter_evenements(
        [evenement], partie, resolution, 0, None
    )

    assert en_cours is True
    assert resultat is not None
    assert resultat.acceptee is True
    assert resultat.code == "ok"
    assert len(partie.soldats) == 1


def test_clic_de_placement_remonte_aussi_les_refus():
    partie = Partie(regles=REGLES_NORMAL)
    resolution = SimpleNamespace(souris=lambda position: (100, 300))
    evenement = pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=(100, 300))

    _, _, resultat, _ = traiter_evenements([evenement], partie, resolution, 0, None)

    assert resultat is not None
    assert resultat.acceptee is False
    assert resultat.code == "position_invalide"
    assert resultat.message


def test_la_touche_p_bascule_l_affichage_des_portees():
    partie = Partie(regles=REGLES_NORMAL)
    evenement = pygame.event.Event(pygame.KEYDOWN, key=pygame.K_p, mod=0)

    *_, afficher = traiter_evenements(
        [evenement], partie, None, 0, None, afficher_portee=True
    )

    assert afficher is False


# Pas de pause ni de relance dans le solo : ces touches ne font rien.


@pytest.mark.parametrize("vainqueur", [Camp.A, Camp.B, None])
def test_espace_ne_relance_pas_une_partie_terminee(vainqueur):
    gestionnaire = GestionnaireParties()
    session = gestionnaire.creer("normal")
    session.partie.etat = "terminee"
    session.partie.vainqueur = vainqueur
    partie = session.partie
    evenement = pygame.event.Event(pygame.KEYDOWN, key=pygame.K_SPACE)

    en_cours, choisi, resultat_action, _ = traiter_evenements(
        [evenement], partie, None, 0, None, gestionnaire=gestionnaire, session=session
    )

    assert (en_cours, choisi, resultat_action) == (True, 0, None)
    assert session.partie is partie
    assert partie.etat == "terminee"


@pytest.mark.parametrize("regles", [REGLES_NORMAL, REGLES_CHEAT])
def test_ctrl_p_ne_met_pas_la_partie_en_pause(regles):
    gestionnaire = GestionnaireParties()
    session = gestionnaire.creer("normal", regles=regles)
    evenement = pygame.event.Event(pygame.KEYDOWN, key=pygame.K_p, mod=pygame.KMOD_CTRL)

    traiter_evenements(
        [evenement],
        session.partie,
        None,
        0,
        None,
        gestionnaire=gestionnaire,
        session=session,
    )

    assert session.en_pause is False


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
