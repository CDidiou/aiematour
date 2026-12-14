import pytest

from aiematour.server.gestionnaire_salons import GestionnaireSalons, SalonErreur


def test_creer_et_lister_salon_duel():
    gestionnaire = GestionnaireSalons()
    salon = gestionnaire.creer("j1", "Alice", "duel")
    assert salon.statut == "attente"
    assert gestionnaire.public(salon)["capacite_max"] == 2
    assert gestionnaire.lister() == [salon]


def test_deuxieme_joueur_rejoint_et_troisieme_refuse():
    g = GestionnaireSalons()
    salon = g.creer("j1", "Alice", "duel")
    g.rejoindre("j2", "Bob", salon.salon_id)
    with pytest.raises(SalonErreur, match="salon_complet"):
        g.rejoindre("j3", "Chloé", salon.salon_id)
    assert [p.camp for p in salon.participants] == ["A", "B"]


def test_un_joueur_ne_peut_pas_etre_dans_deux_salons():
    g = GestionnaireSalons()
    g.creer("j1", "Alice", "duel")
    with pytest.raises(SalonErreur, match="deja_dans_un_salon"):
        g.creer("j1", "Alice", "duel")


def test_transfert_proprietaire_et_fermeture():
    g = GestionnaireSalons()
    salon = g.creer("j1", "Alice", "duel")
    g.rejoindre("j2", "Bob", salon.salon_id)
    g.quitter("j1")
    assert salon.proprietaire_id == "j2"
    g.quitter("j2")
    assert salon.statut == "ferme"


def test_solo_refuse_second_joueur():
    g = GestionnaireSalons()
    salon = g.creer("j1", "Alice", "solo")
    with pytest.raises(SalonErreur, match="salon_solo_prive"):
        g.rejoindre("j2", "Bob", salon.salon_id)
