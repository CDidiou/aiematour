"""Rendu : il ne lit que ``VueJeu`` ; la vue locale suit la partie."""

import os

import pytest

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
pygame = pytest.importorskip("pygame")

from aiematour.client.display import dessiner
from aiematour.client.game import VueLocale
from aiematour.commun.actions import ResultatAction
from aiematour.commun.camp import Camp
from aiematour.commun.terrain import HAUTEUR_PANNEAU, HAUTEUR_TERRAIN, LARGEUR_TERRAIN
from aiematour.server.game_manager import GestionnaireParties


@pytest.fixture
def surface():
    pygame.init()
    pygame.font.init()
    yield pygame.Surface((LARGEUR_TERRAIN, HAUTEUR_TERRAIN + HAUTEUR_PANNEAU))
    pygame.quit()


@pytest.fixture
def polices():
    pygame.font.init()
    return pygame.font.Font(None, 16), pygame.font.Font(None, 36)


def session_en_cours():
    gm = GestionnaireParties()
    session = gm.creer("normal")
    session.partie.energie[Camp.A] = 100
    session.partie.energie[Camp.B] = 100
    for nom, x in (("Golem", 100), ("Archer", 200)):
        assert session.partie.poser_avec_resultat(Camp.A, nom, x, 450).acceptee
    return gm, session


def test_le_rendu_dessine_une_vue_sans_toucher_au_moteur(surface, polices):
    _, session = session_en_cours()
    vue = VueLocale(session).vue()
    surface.fill((0, 0, 0))

    # Aucune image : tous les chemins de repli du rendu sont exercés.
    dessiner(
        surface,
        polices,
        vue,
        0,
        {},
        ResultatAction(False, "energie_insuffisante", "Pas assez d'énergie"),
    )

    couleurs = {
        surface.get_at((x, y))[:3]
        for x in range(0, LARGEUR_TERRAIN, 40)
        for y in range(0, HAUTEUR_TERRAIN, 40)
    }
    assert (
        len(couleurs) > 3
    )  # terrain, rivière, tours, soldats : l'écran n'est pas vide


def test_le_rendu_affiche_les_trois_issues(surface, polices):
    gm, session = session_en_cours()
    for tour in session.partie.tours:
        if tour.camp is Camp.B:
            tour.pv = 0
    gm.avancer(session.partie_id)
    vue = VueLocale(session).vue()

    assert vue.issue == "victoire"
    dessiner(surface, polices, vue, 0, {})  # ne lève pas


def test_la_vue_locale_n_est_recalculee_que_lorsque_la_partie_avance():
    gm, session = session_en_cours()
    locale = VueLocale(session)

    premiere = locale.vue()
    assert locale.vue() is premiere  # même tick : la vue en cache (rendu à 60 fps)

    gm.avancer(session.partie_id)
    suivante = locale.vue()
    assert suivante is not premiere


def test_la_vue_locale_suit_un_redemarrage_de_la_partie():
    gm, session = session_en_cours()
    locale = VueLocale(session)
    assert locale.vue().soldats

    gm.recommencer(session.partie_id, session.owner_token)

    assert (
        locale.vue().soldats == ()
    )  # nouvelle partie, même tick 0 : le cache ne doit pas servir


def test_la_vue_locale_donne_les_couts_et_la_portee_de_la_partie():
    _, session = session_en_cours()

    vue = VueLocale(session).vue()

    assert vue.portee_tour == session.partie.regles.portee_tour
    assert vue.mon_camp is session.camp
    assert set(vue.couts) == {"Golem", "Ninja", "Archer", "Dragon", "Pirate", "Mage"}
