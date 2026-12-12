"""Tests de la graine aléatoire : parties reproductibles et isolées."""

import random

import pytest

from aiematour.commun.camp import Camp
from aiematour.server.game_manager import GestionnaireParties
from aiematour.server.moteur.regles import REGLES_NORMAL, Partie
from aiematour.server.serializer import partie_vers_json, session_vers_json


def _jouer(partie, pas=600, camp=Camp.B):
    """Fait avancer la partie et renvoie la trace des soldats apparus pour ce camp."""
    trace = []
    deja_vus = set()
    for _ in range(pas):
        partie.avancer()
        for soldat in partie.soldats:
            if soldat.camp is camp and soldat.id not in deja_vus:
                deja_vus.add(soldat.id)
                trace.append((soldat.id, soldat.perso.nom, soldat.x, soldat.y))
    return trace


def test_meme_graine_meme_partie():
    a = Partie(REGLES_NORMAL, seed=42)
    b = Partie(REGLES_NORMAL, seed=42)

    trace_a = _jouer(a)

    assert trace_a, "le scénario doit faire apparaître des ennemis"
    assert trace_a == _jouer(b)


def test_graines_differentes_parties_differentes():
    traces = {tuple(_jouer(Partie(REGLES_NORMAL, seed=s))) for s in range(5)}

    assert len(traces) > 1


def test_graine_generee_si_absente_et_rejouable():
    originale = Partie(REGLES_NORMAL)

    assert isinstance(originale.seed, int)
    rejouee = Partie(REGLES_NORMAL, seed=originale.seed)
    trace = _jouer(originale)
    assert trace, "le scénario doit faire apparaître des ennemis"
    assert trace == _jouer(rejouee)


def test_graine_zero_est_respectee():
    """0 est une graine valide, pas « absente »."""
    assert Partie(REGLES_NORMAL, seed=0).seed == 0


def test_la_graine_ne_touche_pas_au_random_global():
    random.seed(7)
    etat = random.getstate()

    _jouer(Partie(REGLES_NORMAL, seed=42), pas=200)

    assert random.getstate() == etat


def test_deux_parties_ne_se_perturbent_pas():
    """Entrelacer deux parties ne change pas la suite de chacune."""
    seule = _jouer(Partie(REGLES_NORMAL, seed=1))

    a = Partie(REGLES_NORMAL, seed=1)
    b = Partie(REGLES_NORMAL, seed=2)
    trace_a = []
    vus = set()
    for _ in range(600):
        a.avancer()
        b.avancer()
        for s in a.soldats:
            if s.camp == Camp.B and s.id not in vus:
                vus.add(s.id)
                trace_a.append((s.id, s.perso.nom, s.x, s.y))

    assert trace_a == seule


def test_gestionnaire_transmet_la_graine():
    gm = GestionnaireParties()

    a = gm.creer("normal", seed=99)
    b = gm.creer("normal", seed=99)

    assert a.partie.seed == b.partie.seed == 99
    assert _jouer(a.partie) == _jouer(b.partie)


def test_gestionnaire_sans_graine_tire_une_graine_par_partie():
    gm = GestionnaireParties()

    graines = {gm.creer("normal").partie.seed for _ in range(10)}

    assert len(graines) > 1


def test_recommencer_tire_une_nouvelle_graine_par_defaut():
    gm = GestionnaireParties()
    session = gm.creer("normal", seed=5)

    gm.recommencer(session.partie_id, session.owner_token)

    assert session.partie.seed != 5


def test_recommencer_accepte_une_graine_explicite():
    gm = GestionnaireParties()
    session = gm.creer("normal", seed=5)

    gm.recommencer(session.partie_id, session.owner_token, seed=123)

    assert session.partie.seed == 123


def test_la_graine_n_est_jamais_envoyee_au_client():
    """Connaître la graine permettrait de prévoir les ennemis du bot."""
    gm = GestionnaireParties()
    session = gm.creer("normal", seed=31337)

    assert "31337" not in session_vers_json(session, seq=1)
    kw = {"tick": 0, "seq": 1, "partie_id": session.partie_id}
    assert "seed" not in partie_vers_json(session.partie, **kw)
    assert "graine" not in partie_vers_json(session.partie, **kw)


@pytest.mark.parametrize("difficulte", ["facile", "normal", "difficile"])
def test_graine_fonctionne_pour_chaque_niveau(difficulte):
    gm = GestionnaireParties()

    a = gm.creer(difficulte, seed=3)
    b = gm.creer(difficulte, seed=3)

    assert _jouer(a.partie, pas=300) == _jouer(b.partie, pas=300)
