"""Écrans du duel (salon, attente, fin) et sortie de partie : sans fenêtre réelle."""

from types import SimpleNamespace

import pytest

pygame = pytest.importorskip("pygame")

from tests.support.client.fake_duel import (
    HOTE,
    INVITE,
    banc_hote,
    banc_invite,
    hote_au_salon,
    invite_au_salon,
    msg_debut,
    msg_fin,
    msg_salon,
    msg_snapshot,
    participant,
)

from aiematour.client.ecran_session import evenements_de_partie
from aiematour.client.ecrans_duel import (
    Action,
    boutons_session,
    dessiner_bandeau,
    dessiner_session,
    dessiner_surcouche_partie,
    traiter_evenements_session,
)
from aiematour.client.session_duel import Phase

DEUX = [participant("Alice", HOTE), participant("Bob", INVITE, camp="B")]
RESOLUTION = SimpleNamespace(souris=lambda position: position)


@pytest.fixture(scope="module", autouse=True)
def _pygame():
    pygame.font.init()
    yield


@pytest.fixture
def ecran():
    return pygame.Surface((600, 900))


@pytest.fixture
def polices():
    return pygame.font.Font(None, 22), pygame.font.Font(None, 34)


def clic(position):
    return pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=position)


def touche(cle):
    return pygame.event.Event(pygame.KEYDOWN, key=cle, mod=0)


def en_partie(banc):
    banc.liaison.recoit(msg_salon(DEUX, statut="en_cours"), msg_debut(), msg_snapshot())
    banc.avancer()
    assert banc.session.phase is Phase.PARTIE
    return banc


def zone(boutons, action):
    return next(b for b in boutons if b.action is action).zone


def test_chaque_phase_se_dessine_et_rend_ses_boutons(ecran, polices):
    banc, _ = hote_au_salon()
    seul = dessiner_session(ecran, polices, banc.session)
    assert [b.action for b in seul] == [Action.PRET, Action.QUITTER_SALON]
    assert not seul[0].actif  # un seul joueur : pas encore prêt

    banc.liaison.recoit(msg_salon(DEUX))
    banc.avancer()
    deux = dessiner_session(ecran, polices, banc.session)
    assert deux[0].actif

    attente = banc_invite()
    assert [b.action for b in dessiner_session(ecran, polices, attente.session)] == [
        Action.ANNULER
    ]

    en_jeu = en_partie(invite_au_salon())
    assert boutons_session(en_jeu.session) == []
    dessiner_session(ecran, polices, en_jeu.session)


def test_l_hote_voit_l_adresse_a_communiquer(ecran, polices):
    banc, _ = hote_au_salon()
    assert banc.session.adresse_partage
    dessiner_session(ecran, polices, banc.session)  # ne lève pas


def test_une_session_fermee_propose_le_retour_au_menu(ecran, polices):
    banc = banc_invite()
    banc.liaison.morte("Connexion impossible")
    banc.avancer(images=3)
    assert banc.session.phase is Phase.FERMEE

    boutons = dessiner_session(ecran, polices, banc.session)

    assert [b.action for b in boutons] == [Action.RETOUR_MENU]
    assert (
        traiter_evenements_session(
            [touche(pygame.K_ESCAPE)], banc.session, RESOLUTION, boutons
        )
        is False
    )


def test_le_bouton_pret_declare_le_joueur_prêt():
    banc, _ = hote_au_salon()
    banc.liaison.recoit(msg_salon(DEUX))
    banc.avancer()
    boutons = boutons_session(banc.session)

    traiter_evenements_session(
        [clic(zone(boutons, Action.PRET).center)], banc.session, RESOLUTION, boutons
    )

    assert "pret" in banc.liaison.types_envoyes()


def test_pret_est_sans_effet_tant_que_l_adversaire_manque():
    banc, _ = hote_au_salon()
    boutons = boutons_session(banc.session)

    traiter_evenements_session(
        [clic(zone(boutons, Action.PRET).center), touche(pygame.K_RETURN)],
        banc.session,
        RESOLUTION,
        boutons,
    )

    assert "pret" not in banc.liaison.types_envoyes()


def test_quitter_le_salon_par_le_bouton_arrete_le_serveur_de_l_hote():
    banc, serveur = hote_au_salon()
    boutons = boutons_session(banc.session)

    traiter_evenements_session(
        [clic(zone(boutons, Action.QUITTER_SALON).center)],
        banc.session,
        RESOLUTION,
        boutons,
    )

    assert serveur.arrets == 1
    assert banc.session.phase is Phase.FERMEE


def test_echap_quitte_le_salon_et_un_clic_hors_bouton_ne_fait_rien():
    banc = invite_au_salon()
    boutons = boutons_session(banc.session)
    traiter_evenements_session([clic((1, 1))], banc.session, RESOLUTION, boutons)
    assert banc.session.phase is Phase.SALON

    traiter_evenements_session(
        [touche(pygame.K_ESCAPE)], banc.session, RESOLUTION, boutons
    )

    assert banc.session.phase is Phase.FERMEE


def test_fermer_la_fenetre_quitte_la_boucle():
    banc = invite_au_salon()
    assert not traiter_evenements_session(
        [pygame.event.Event(pygame.QUIT)], banc.session, RESOLUTION, []
    )


def test_un_clic_hors_fenetre_est_ignore():
    banc = invite_au_salon()
    boutons = boutons_session(banc.session)
    resolution = SimpleNamespace(souris=lambda position: None)

    traiter_evenements_session(
        [clic(zone(boutons, Action.QUITTER_SALON).center)],
        banc.session,
        resolution,
        boutons,
    )

    assert banc.session.phase is Phase.SALON


def test_echap_en_partie_demande_confirmation_puis_entree_abandonne():
    banc = en_partie(invite_au_salon())
    autres = pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=(5, 5))

    restants, confirmation = evenements_de_partie(
        [touche(pygame.K_ESCAPE), autres], banc.session, False
    )
    assert confirmation and restants == []  # le terrain ne reçoit rien
    assert banc.session.phase is Phase.PARTIE

    restants, confirmation = evenements_de_partie(
        [touche(pygame.K_RETURN)], banc.session, confirmation
    )
    assert not confirmation
    assert banc.session.phase is Phase.SALON
    assert "abandonner" in banc.liaison.types_envoyes()


def test_echap_deux_fois_annule_la_confirmation():
    banc = en_partie(invite_au_salon())
    _, confirmation = evenements_de_partie(
        [touche(pygame.K_ESCAPE)], banc.session, False
    )
    _, confirmation = evenements_de_partie(
        [touche(pygame.K_ESCAPE)], banc.session, confirmation
    )
    assert not confirmation
    assert banc.session.phase is Phase.PARTIE


def test_echap_sur_une_partie_finie_revient_au_salon_sans_abandon():
    banc = en_partie(invite_au_salon())
    banc.liaison.recoit(msg_fin(), msg_salon(DEUX))
    banc.avancer()

    evenements_de_partie([touche(pygame.K_ESCAPE)], banc.session, False)

    assert banc.session.phase is Phase.SALON
    assert "abandonner" not in banc.liaison.types_envoyes()


def test_les_evenements_normaux_vont_au_terrain():
    banc = en_partie(invite_au_salon())
    evenement = clic((10, 10))

    restants, confirmation = evenements_de_partie([evenement], banc.session, False)

    assert restants == [evenement] and not confirmation


def test_la_surcouche_se_dessine_dans_tous_les_cas(ecran, polices):
    banc = en_partie(invite_au_salon())
    dessiner_surcouche_partie(ecran, polices, banc.session, confirmation_abandon=True)

    banc.partie.secondes_sans_snapshot = 5.0
    banc.avancer()
    dessiner_surcouche_partie(ecran, polices, banc.session, confirmation_abandon=False)

    banc.liaison.recoit(msg_fin("abandon"), msg_salon(DEUX))
    banc.avancer()
    dessiner_surcouche_partie(ecran, polices, banc.session, confirmation_abandon=False)


def test_le_bandeau_signale_la_reconnexion(ecran, polices):
    banc = en_partie(invite_au_salon())
    banc.liaison.coupee()
    banc.avancer()
    ecran.fill((0, 0, 0))

    dessiner_bandeau(ecran, polices[0], banc.session)

    assert ecran.get_at((300, 5))[:3] != (0, 0, 0)  # une bande colorée en haut


def test_hote_en_demarrage_affiche_l_attente(ecran, polices):
    banc, _ = banc_hote()
    boutons = dessiner_session(ecran, polices, banc.session)
    assert [b.action for b in boutons] == [Action.ANNULER]
