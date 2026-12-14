"""Le pas de simulation : constante et accumulateur de temps réel."""

import pytest

from aiematour.commun.timing import (
    DT,
    FREQUENCE_SIMULATION,
    MAX_RATTRAPAGE,
    AccumulateurDePas,
)


def test_le_pas_est_de_20_hz():
    assert FREQUENCE_SIMULATION == 20
    assert DT == 0.05
    assert DT * FREQUENCE_SIMULATION == 1.0


def test_un_pas_exact_donne_un_pas():
    assert AccumulateurDePas().pas_dus(DT) == 1


def test_les_petits_ecarts_s_accumulent():
    acc = AccumulateurDePas()

    assert acc.pas_dus(0.03) == 0
    assert acc.pas_dus(0.03) == 1  # 0,06 s : un pas, reste 0,01 s
    assert acc.reste == pytest.approx(0.01)
    assert acc.pas_dus(0.04) == 1  # 0,05 s


def test_plusieurs_pas_d_un_coup():
    assert AccumulateurDePas().pas_dus(0.15) == 3


@pytest.mark.parametrize("images_par_seconde", [30, 60, 144])
def test_dix_secondes_donnent_exactement_deux_cents_pas(images_par_seconde):
    """Aucune dérive, quel que soit le rythme d'affichage."""
    acc = AccumulateurDePas()
    images = images_par_seconde * 10

    pas = sum(acc.pas_dus(1 / images_par_seconde) for _ in range(images))

    assert pas == 200


def test_le_rattrapage_est_plafonne():
    acc = AccumulateurDePas()

    assert acc.pas_dus(100.0) == round(MAX_RATTRAPAGE / DT)
    # Le retard n'est pas rattrapé ensuite : le jeu a ralenti.
    assert acc.pas_dus(0.0) == 0


def test_un_temps_negatif_est_ignore():
    acc = AccumulateurDePas()

    assert acc.pas_dus(-1.0) == 0
    assert acc.reste == 0


def test_remettre_a_zero_oublie_le_reste():
    acc = AccumulateurDePas()
    acc.pas_dus(0.04)

    acc.remettre_a_zero()

    assert acc.pas_dus(0.02) == 0


def test_parametres_invalides():
    with pytest.raises(ValueError):
        AccumulateurDePas(dt=0)
    with pytest.raises(ValueError):
        AccumulateurDePas(dt=0.05, max_rattrapage=0.01)
