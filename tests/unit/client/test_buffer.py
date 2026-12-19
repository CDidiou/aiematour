"""Tests du tampon temporel : fluidité, retard, pas d'extrapolation, sauts."""

from __future__ import annotations

import math
from itertools import pairwise

import pytest

from aiematour.client.buffer import TamponTemporel
from aiematour.client.view import SoldatVue, VueJeu
from aiematour.common.camp import Camp


def vue_a(x: float, energie: float = 0.0) -> VueJeu:
    return VueJeu(
        mon_camp=Camp.A,
        issue="en_cours",
        energie=energie,
        energie_max=10.0,
        portee_tour=150.0,
        couts={"Golem": 3.0},
        tours=(),
        soldats=(
            SoldatVue(
                id=1, camp=Camp.A, nom="Golem", x=x, y=0.0, pv=10.0, pv_max=10.0,
                rayon=5.0, portee=20.0,
            ),
        ),
        tirs=(),
    )  # fmt: skip


def x_de(tampon: TamponTemporel) -> float:
    return tampon.vue().soldats[0].x


def tampon_avec(*ticks: int, retard: float = 1.0, **kw) -> TamponTemporel:
    """Un tampon dont le soldat est en x = 100 × tick."""
    tampon = TamponTemporel(retard, **kw)
    for tick in ticks:
        tampon.ajouter(tick, vue_a(100.0 * tick, energie=float(tick)))
    return tampon


def test_un_tampon_vide_n_a_pas_de_vue():
    tampon = TamponTemporel()

    assert tampon.vue() is None
    assert tampon.vide
    tampon.avancer(1.0)  # ne lève pas
    assert tampon.vue() is None


def test_un_seul_snapshot_est_montre_tel_quel():
    tampon = tampon_avec(7)

    assert x_de(tampon) == 700.0
    tampon.avancer(5.0)
    assert x_de(tampon) == 700.0


def test_la_position_est_interpolee_entre_les_deux_snapshots_voisins():
    tampon = tampon_avec(10, 11)  # retard 1 : écart nul, l'horloge va à vitesse 1

    tampon.avancer(0.5)

    assert x_de(tampon) == pytest.approx(1050.0)
    assert tampon.temps == pytest.approx(10.5)


def test_le_discret_vient_du_snapshot_suivant():
    tampon = tampon_avec(10, 11)

    tampon.avancer(0.25)

    assert tampon.vue().energie == 11.0


def test_pas_d_extrapolation_apres_le_dernier_snapshot():
    tampon = tampon_avec(10, 11)

    tampon.avancer(0.9)
    for _ in range(50):
        tampon.avancer(1.0)

    assert x_de(tampon) == 1100.0
    assert tampon.temps == 11.0


def test_un_snapshot_en_retard_fige_l_image_puis_elle_repart():
    tampon = tampon_avec(10, 11)
    for _ in range(10):
        tampon.avancer(1.0)
    fige = x_de(tampon)

    tampon.ajouter(12, vue_a(1200.0))
    tampon.avancer(0.5)

    assert fige == 1100.0
    assert 1100.0 < x_de(tampon) <= 1200.0


def test_un_tick_deja_connu_est_remplace():
    tampon = tampon_avec(10, 11)
    tampon.ajouter(11, vue_a(5000.0))
    tampon.avancer(1.0)

    assert x_de(tampon) == 5000.0


def test_un_trou_trop_grand_n_est_pas_interpole():
    tampon = tampon_avec(10, trou_max=4)

    tampon.ajouter(30, vue_a(3000.0))

    assert tampon.dernier_tick == 30
    assert x_de(tampon) == 3000.0  # on saute, on ne fait pas glisser
    assert tampon.temps == 30.0


def test_un_tick_qui_recule_vide_le_tampon():
    tampon = tampon_avec(10, 11)

    tampon.ajouter(3, vue_a(300.0))

    assert tampon.dernier_tick == 3
    assert x_de(tampon) == 300.0


def test_un_grand_retard_de_l_horloge_provoque_un_saut_au_retard_vise():
    tampon = tampon_avec(0, retard=1.0, ecart_max=3.0)
    for tick in range(1, 6):
        tampon.ajouter(tick, vue_a(100.0 * tick))
    assert tampon.temps == 0.0  # l'horloge n'a pas bougé : 5 ticks de retard

    tampon.avancer(0.01)

    assert tampon.temps == 4.0  # dernier (5) - retard (1)


def test_l_horloge_revient_au_retard_vise_sans_jamais_reculer():
    retard = 2.0
    tampon = TamponTemporel(retard)
    precedent = -math.inf
    for tick in range(120):
        tampon.ajouter(tick, vue_a(100.0 * tick))
        retard_mesure = tick - tampon.temps  # à l'arrivée du snapshot
        tampon.avancer(1.0)
        assert tampon.temps >= precedent
        precedent = tampon.temps

    assert retard_mesure == pytest.approx(retard, abs=0.2)


def test_a_60_images_par_seconde_le_mouvement_est_regulier_malgre_les_20_hz():
    """Le but du tampon : un pas de rendu constant, sans à-coups de 50 ms."""
    tampon = TamponTemporel()
    xs: list[float] = []
    tick_envoye = 0
    t = 0.0
    dt_rendu = 1 / 60
    for _ in range(600):
        t += dt_rendu
        while tick_envoye <= t * 20:  # le serveur envoie à 20 Hz
            tampon.ajouter(tick_envoye, vue_a(100.0 * tick_envoye))
            tick_envoye += 1
        tampon.avancer(dt_rendu * 20)
        xs.append(x_de(tampon))

    pas = [b - a for a, b in pairwise(xs[120:])]
    assert min(pas) > 0
    assert max(pas) - min(pas) < 0.15 * (sum(pas) / len(pas))


def test_une_gigue_du_reseau_ne_fait_ni_reculer_ni_depasser():
    """Snapshots livrés par paquets irréguliers : l'affichage ne recule jamais."""
    tampon = TamponTemporel(1.5)
    livraisons = {0: [0, 1], 3: [2, 3, 4], 4: [5], 9: [6, 7, 8, 9]}  # image -> ticks
    precedent = -math.inf
    for image in range(14):
        for tick in livraisons.get(image, []):
            tampon.ajouter(tick, vue_a(100.0 * tick))
        tampon.avancer(1.0)
        x = x_de(tampon)
        assert x >= precedent
        assert x <= 100.0 * tampon.dernier_tick
        precedent = x


@pytest.mark.parametrize("ticks", [0.0, -1.0, math.nan])
def test_un_temps_nul_negatif_ou_invalide_est_ignore(ticks):
    tampon = tampon_avec(10, 11)
    avant = tampon.temps

    tampon.avancer(ticks)

    assert tampon.temps == avant


@pytest.mark.parametrize("retard", [-1.0, math.nan, math.inf])
def test_un_retard_invalide_est_refuse(retard):
    with pytest.raises(ValueError):
        TamponTemporel(retard)


def test_vider_remet_a_zero():
    tampon = tampon_avec(10, 11)

    tampon.vider()

    assert tampon.vue() is None
    assert tampon.dernier_tick is None


def test_le_tampon_reste_borne_et_continue_a_servir_une_vue():
    tampon = TamponTemporel(2.0)
    for tick in range(500):
        tampon.ajouter(tick, vue_a(100.0 * tick))
        tampon.avancer(1.0)

    assert x_de(tampon) == pytest.approx(100.0 * (499 - 1.0), abs=5.0)
