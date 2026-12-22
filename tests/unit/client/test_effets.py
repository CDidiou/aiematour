"""Effets d'emoji : l'état et l'âge, sans aucun dessin."""

import pytest

from aiematour.client.effets import (
    COLONNES_EFFET,
    DUREE_EFFET_S,
    Effet,
    Effets,
    Origine,
)


def test_un_effet_nait_a_l_age_zero_et_dure_deux_secondes_et_demie():
    effet = Effets().ajouter("😂", Origine.MOI)

    assert (effet.age, effet.duree) == (0.0, 2.5) == (0.0, DUREE_EFFET_S)
    assert effet.progression == 0.0
    assert not effet.expire


def test_la_progression_va_de_zero_a_un_et_ne_deborde_pas():
    effet = Effet("😂", Origine.MOI)

    assert effet.vieilli(DUREE_EFFET_S / 2).progression == pytest.approx(0.5)
    assert effet.vieilli(10 * DUREE_EFFET_S).progression == 1.0


def test_vieillir_ne_modifie_pas_l_effet_d_origine_et_ignore_un_temps_negatif():
    effet = Effet("😂", Origine.MOI, age=1.0)

    assert effet.vieilli(0.5).age == 1.5
    assert effet.vieilli(-3.0).age == 1.0
    assert effet.age == 1.0


def test_un_effet_expire_quand_son_age_atteint_sa_duree():
    effet = Effet("😡", Origine.ADVERSAIRE, duree=1.0)

    assert not effet.vieilli(0.99).expire
    assert effet.vieilli(1.0).expire


def test_plusieurs_effets_coexistent_dans_les_deux_camps():
    effets = Effets()
    effets.ajouter("😂", Origine.MOI)
    effets.ajouter("😡", Origine.ADVERSAIRE)
    effets.ajouter("😂", Origine.MOI)

    assert len(effets) == 3
    assert [e.origine for e in effets] == [Origine.MOI, Origine.ADVERSAIRE, Origine.MOI]


def test_les_effets_expires_sont_supprimes_et_les_autres_vieillissent():
    effets = Effets()
    effets.ajouter("😂", Origine.MOI)
    effets.mettre_a_jour(2.0)
    effets.ajouter("😡", Origine.ADVERSAIRE)

    effets.mettre_a_jour(0.6)  # le premier atteint 2,6 s, le second 0,6 s

    assert [(e.emoji, e.age) for e in effets] == [("😡", pytest.approx(0.6))]


def test_la_colonne_change_a_chaque_effet_pour_eviter_les_superpositions():
    effets = Effets()
    colonnes = [effets.ajouter("😂", Origine.MOI).colonne for _ in range(5)]

    assert colonnes == [i % COLONNES_EFFET for i in range(5)]
    assert len(set(colonnes[:COLONNES_EFFET])) == COLONNES_EFFET


def test_actifs_est_un_instantane():
    effets = Effets()
    effets.ajouter("😂", Origine.MOI)
    instantane = effets.actifs

    effets.mettre_a_jour(DUREE_EFFET_S)

    assert len(instantane) == 1
    assert effets.actifs == ()
