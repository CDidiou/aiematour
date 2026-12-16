"""Tests des identifiants entiers stables des tours et des soldats."""

from aiematour.commun.camp import Camp
from aiematour.commun.terrain import MILIEU
from aiematour.server.ai import ActionPose
from aiematour.server.moteur.rules import REGLES_NORMAL, Partie


def _poser_trois_soldats(partie, camp=Camp.A):
    y = MILIEU + 50 if camp is Camp.A else MILIEU - 50
    for x in (50, 150, 250):
        resultat = partie.poser_avec_resultat(camp, "Golem", x, y)
        assert resultat.acceptee, resultat.code


def test_ids_des_tours_sont_uniques_et_stables():
    partie = Partie(REGLES_NORMAL)

    ids = [tour.id for tour in partie.tours]

    assert ids == list(range(len(partie.tours)))


def test_soldats_posés_recoivent_des_ids_croissants():
    partie = Partie(REGLES_NORMAL)
    partie.energie[Camp.A] = 100

    _poser_trois_soldats(partie)

    assert [s.id for s in partie.soldats] == [0, 1, 2]


def test_id_survit_a_la_mort_d_un_autre_soldat():
    partie = Partie(REGLES_NORMAL)
    partie.energie[Camp.A] = 100
    _poser_trois_soldats(partie)
    premier, deuxieme, troisieme = partie.soldats
    # Le deuxième meurt : le nettoyage de avancer() le retire de la liste.
    deuxieme.pv = 0

    partie.avancer()

    survivants = {s.id: s for s in partie.soldats if s.id in (0, 1, 2)}
    assert set(survivants) == {premier.id, troisieme.id}
    assert survivants[troisieme.id] is troisieme


def test_id_jamais_reutilise_apres_la_mort():
    partie = Partie(REGLES_NORMAL)
    partie.energie[Camp.A] = 100
    _poser_trois_soldats(partie)
    ids_initiaux = {s.id for s in partie.soldats}
    for soldat in partie.soldats:
        soldat.pv = 0
    partie.avancer()
    partie.energie[Camp.A] = 100

    assert partie.poser_avec_resultat(Camp.A, "Ninja", 100, MILIEU + 50)

    nouveau = partie.soldats[-1]
    assert nouveau.id not in ids_initiaux


def test_ennemis_de_l_ia_partagent_le_meme_compteur_que_le_joueur():
    class IAUneApparition:
        def __init__(self):
            self.deja = False

        def decider(self, dt, energie, cout_de):
            if self.deja:
                return []
            self.deja = True
            return [ActionPose("Golem", 100, 180)]

    partie = Partie(REGLES_NORMAL)
    partie.ia = {Camp.B: IAUneApparition()}
    partie.energie[Camp.A] = 100
    partie.poser_avec_resultat(Camp.A, "Archer", 100, MILIEU + 50)

    partie.avancer()

    ids = [s.id for s in partie.soldats]
    assert len(ids) == len(set(ids)) == 2


def test_deux_parties_ont_chacune_leur_compteur():
    a = Partie(REGLES_NORMAL)
    b = Partie(REGLES_NORMAL)
    a.energie[Camp.A] = b.energie[Camp.A] = 100

    a.poser_avec_resultat(Camp.A, "Golem", 100, MILIEU + 50)
    a.poser_avec_resultat(Camp.A, "Golem", 150, MILIEU + 50)
    b.poser_avec_resultat(Camp.A, "Golem", 100, MILIEU + 50)

    assert [s.id for s in a.soldats] == [0, 1]
    assert [s.id for s in b.soldats] == [0]


def test_tirs_recoivent_des_ids_croissants_et_uniques():
    partie = Partie(REGLES_NORMAL)

    premier = partie._creer_tir((1, 2), (3, 4), 0.15, Camp.A)
    deuxieme = partie._creer_tir((5, 6), (7, 8), 0.15, Camp.B)

    assert (premier.id, deuxieme.id) == (0, 1)
    assert len({tir.id for tir in partie.tirs}) == 2


def test_id_tir_reste_stable_pendant_sa_duree_de_vie():
    partie = Partie(REGLES_NORMAL)
    tir = partie._creer_tir((1, 2), (3, 4), 0.15, Camp.A)

    partie.avancer()

    tir_actif = next(t for t in partie.tirs if t.id == tir.id)
    assert tir_actif is tir
    assert tir_actif.duree < 0.15


def test_compteur_tir_est_propre_a_chaque_partie():
    a = Partie(REGLES_NORMAL)
    b = Partie(REGLES_NORMAL)

    assert a._creer_tir((0, 0), (1, 1), 0.15, Camp.A).id == 0
    assert a._creer_tir((0, 0), (1, 1), 0.15, Camp.A).id == 1
    assert b._creer_tir((0, 0), (1, 1), 0.15, Camp.A).id == 0


def test_id_tir_n_est_pas_reutilise_apres_expiration():
    partie = Partie(REGLES_NORMAL)
    premier = partie._creer_tir((0, 0), (1, 1), 0.01, Camp.A)

    partie.avancer()

    assert premier not in partie.tirs
    suivant = partie._creer_tir((0, 0), (1, 1), 0.15, Camp.A)
    assert suivant.id == premier.id + 1
