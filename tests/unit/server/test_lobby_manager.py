import pytest

from aiematour.server.lobby_manager import GestionnaireSalons, SalonErreur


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


def test_le_code_d_un_salon_est_court_et_sans_caracteres_ambigus():
    from aiematour.server.lobby_manager import (
        ALPHABET_CODE_SALON,
        LONGUEUR_CODE_SALON,
    )

    g = GestionnaireSalons()
    codes = {g.creer(f"j{i}", f"J{i}", "duel").salon_id for i in range(50)}

    assert len(codes) == 50  # jamais deux salons de même code
    for code in codes:
        assert len(code) == LONGUEUR_CODE_SALON
        assert set(code) <= set(ALPHABET_CODE_SALON)
    assert not set("01ILO") & set(ALPHABET_CODE_SALON)


def test_un_code_deja_pris_n_est_pas_reattribue(monkeypatch):
    from aiematour.server import lobby_manager

    reponses = iter("AAAAABBBBB")
    monkeypatch.setattr(lobby_manager.secrets, "choice", lambda _: next(reponses))

    code = lobby_manager.nouveau_code_salon({"AAAAA"})

    assert code == "BBBBB"
