from aiematour.common.camp import Camp
from aiematour.common.timing import DT
from aiematour.server.engine.rules import REGLES_NORMAL, Partie


def test_identifiants_des_tirs_sont_uniques_et_croissants():
    partie = Partie(REGLES_NORMAL, camps_ia=())

    tir_a = partie._creer_tir((0, 0), (10, 10), 0.15, Camp.A)
    tir_b = partie._creer_tir((0, 0), (20, 20), 0.15, Camp.B)

    assert tir_a.id == 0
    assert tir_b.id == 1
    assert tir_a.id != tir_b.id


def test_identifiant_n_est_pas_reutilise_apres_disparition(monkeypatch):
    partie = Partie(REGLES_NORMAL, camps_ia=())

    # Neutraliser les combats pour isoler le cycle de vie du tir.
    monkeypatch.setattr(partie, "_agir", lambda soldat, dt: None)
    monkeypatch.setattr(partie, "_tirer", lambda tour, dt: None)

    premier = partie._creer_tir((0, 0), (10, 10), DT / 2, Camp.A)
    assert premier.id == 0

    partie.avancer()

    assert partie.tirs == []

    suivant = partie._creer_tir((0, 0), (20, 20), 0.15, Camp.B)

    assert suivant.id == 1


def test_compteur_des_tirs_est_propre_a_chaque_partie():
    partie_a = Partie(REGLES_NORMAL, camps_ia=())
    partie_b = Partie(REGLES_NORMAL, camps_ia=())

    tir_a = partie_a._creer_tir((0, 0), (10, 10), 0.15, Camp.A)
    tir_b = partie_b._creer_tir((0, 0), (10, 10), 0.15, Camp.A)

    assert tir_a.id == 0
    assert tir_b.id == 0
