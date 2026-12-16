"""Salons : conditions de démarrage, passage à « en_cours », clôture, camps."""

import pytest

from aiematour.server.lobby_manager import GestionnaireSalons, SalonErreur


@pytest.fixture
def salons():
    return GestionnaireSalons()


def duel_complet(salons):
    salon = salons.creer("a", "Alice", "duel")
    salons.rejoindre("b", "Bob", salon.salon_id)
    return salon


# --- peut_demarrer ------------------------------------------------------


def test_un_duel_demarre_quand_ses_deux_joueurs_sont_prets(salons):
    salon = duel_complet(salons)
    salons.definir_pret("a")
    assert not salons.peut_demarrer(salon)  # Bob n'est pas prêt

    salons.definir_pret("b")

    assert salons.peut_demarrer(salon)


def test_un_duel_incomplet_ne_demarre_pas_meme_si_son_joueur_est_pret(salons):
    salon = salons.creer("a", "Alice", "duel")
    salons.definir_pret("a")

    assert not salons.peut_demarrer(salon)


def test_un_salon_solo_demarre_des_que_son_joueur_est_pret(salons):
    salon = salons.creer("a", "Alice", "solo")
    assert not salons.peut_demarrer(salon)

    salons.definir_pret("a")

    assert salons.peut_demarrer(salon)


def test_un_salon_deja_en_cours_ne_redemarre_pas(salons):
    salon = salons.creer("a", "Alice", "solo")
    salons.definir_pret("a")
    salons.demarrer(salon.salon_id, "p1")

    assert not salons.peut_demarrer(salon)


# --- demarrer / terminer ------------------------------------------------


def test_demarrer_lie_le_salon_a_sa_partie(salons):
    salon = duel_complet(salons)
    salons.definir_pret("a")
    salons.definir_pret("b")

    salons.demarrer(salon.salon_id, "partie-1")

    assert (salon.statut, salon.partie_id) == ("en_cours", "partie-1")
    assert salons.lister() == []  # un salon en cours n'est plus proposé


def test_demarrer_refuse_un_salon_pas_pret(salons):
    salon = duel_complet(salons)
    salons.definir_pret("a")

    with pytest.raises(SalonErreur, match="salon_non_pret"):
        salons.demarrer(salon.salon_id, "partie-1")
    assert salon.statut == "attente"


def test_terminer_ferme_le_salon_et_libere_ses_joueurs(salons):
    salon = duel_complet(salons)
    salons.definir_pret("a")
    salons.definir_pret("b")
    salons.demarrer(salon.salon_id, "partie-1")

    salons.terminer(salon.salon_id)

    assert salon.statut == "ferme"
    assert salons.salon_du_joueur("a") is None and salons.salon_du_joueur("b") is None
    assert [p.pseudo for p in salon.participants] == [
        "Alice",
        "Bob",
    ]  # état final conservé
    assert salons.creer("a", "Alice", "solo").statut == "attente"  # Alice peut rejouer


def test_terminer_deux_fois_est_sans_effet(salons):
    salon = salons.creer("a", "Alice", "solo")
    salons.definir_pret("a")
    salons.demarrer(salon.salon_id, "p1")
    salons.terminer(salon.salon_id)

    salons.terminer(salon.salon_id)

    assert salon.statut == "ferme"


def test_terminer_ne_libere_pas_un_joueur_deja_dans_un_autre_salon(salons):
    salon = salons.creer("a", "Alice", "solo")
    salons.definir_pret("a")
    salons.demarrer(salon.salon_id, "p1")
    salons.terminer(salon.salon_id)
    autre = salons.creer("a", "Alice", "solo")  # Alice a déjà rejoué

    salons.terminer(salon.salon_id)  # rappel tardif sur l'ancien salon

    assert salons.salon_du_joueur("a") is autre


# --- camps --------------------------------------------------------------


def test_celui_qui_rejoint_prend_le_camp_laisse_libre(salons):
    salon = salons.creer("a", "Alice", "duel")
    salons.rejoindre("b", "Bob", salon.salon_id)
    assert [p.camp for p in salon.participants] == ["A", "B"]

    salons.quitter("a")  # le créateur part : Bob garde le B
    salons.rejoindre("c", "Chloé", salon.salon_id)

    assert sorted(p.camp for p in salon.participants) == ["A", "B"]  # pas deux B
