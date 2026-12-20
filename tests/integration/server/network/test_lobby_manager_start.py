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


# --- fin de partie : un duel garde son salon ----------------------------


def duel_en_cours(salons):
    salon = duel_complet(salons)
    salons.definir_pret("a")
    salons.definir_pret("b")
    salons.demarrer(salon.salon_id, "partie-1")
    return salon


def test_conclure_ramene_un_duel_en_attente_avec_ses_deux_joueurs(salons):
    salon = duel_en_cours(salons)

    salons.conclure(salon.salon_id)

    assert (salon.statut, salon.partie_id) == ("attente", None)
    assert [p.pseudo for p in salon.participants] == ["Alice", "Bob"]
    assert [p.pret for p in salon.participants] == [False, False]
    assert salons.salon_du_joueur("a") is salon and salons.salon_du_joueur("b") is salon


def test_apres_conclure_les_deux_joueurs_peuvent_relancer_une_partie(salons):
    salon = duel_en_cours(salons)
    salons.conclure(salon.salon_id)
    assert not salons.peut_demarrer(salon)  # chacun doit se redéclarer prêt

    salons.definir_pret("a")
    salons.definir_pret("b")

    assert salons.peut_demarrer(salon)
    salons.demarrer(salon.salon_id, "partie-2")
    assert salon.partie_id == "partie-2"


def test_conclure_conserve_un_salon_solo_et_permet_de_rejouer(salons):
    salon = salons.creer("a", "Alice", "solo")
    salons.definir_pret("a")
    salons.demarrer(salon.salon_id, "p1")

    salons.conclure(salon.salon_id)

    assert (salon.statut, salon.partie_id) == ("attente", None)
    assert salons.salon_du_joueur("a") is salon
    assert not salons.peut_demarrer(salon)  # le joueur doit se redéclarer prêt
    salons.definir_pret("a")
    salons.demarrer(salon.salon_id, "p2")
    assert salon.partie_id == "p2"


def test_reouvrir_est_sans_effet_sur_un_salon_qui_n_est_pas_en_cours(salons):
    salon = duel_complet(salons)
    salons.definir_pret("a")  # en attente, Alice prête

    salons.reouvrir(salon.salon_id)

    assert salon.participants[0].pret is True  # rien n'a été remis à zéro


def test_un_duel_conclu_reste_dans_la_liste_quand_un_joueur_le_quitte(salons):
    salon = duel_en_cours(salons)
    salons.conclure(salon.salon_id)

    salons.quitter("b")

    assert salons.lister() == [salon]  # une place libre : on peut le rejoindre


def test_l_etat_public_d_un_salon_expose_l_identifiant_public_des_joueurs(salons):
    salon = duel_complet(salons)

    publics = salons.public(salon)["participants"]

    assert [p["joueur_id"] for p in publics] == ["a", "b"]


# --- camps --------------------------------------------------------------


def test_celui_qui_rejoint_prend_le_camp_laisse_libre(salons):
    salon = salons.creer("a", "Alice", "duel")
    salons.rejoindre("b", "Bob", salon.salon_id)
    assert [p.camp for p in salon.participants] == ["A", "B"]

    salons.quitter("a")  # le créateur part : Bob garde le B
    salons.rejoindre("c", "Chloé", salon.salon_id)

    assert sorted(p.camp for p in salon.participants) == ["A", "B"]  # pas deux B
