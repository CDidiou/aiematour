"""Configuration : port 0 (port libre) et limites d'arrêt automatique."""

import pytest
from pydantic import ValidationError

from aiematour.server.config_server import (
    ConfigServeur,
    ConfigurationFonctionnalites,
    ConfigurationReseau,
)


def test_le_port_zero_est_accepte_pour_demander_un_port_libre():
    assert ConfigurationReseau(port=0).port == 0


def test_un_port_negatif_ou_trop_grand_reste_refuse():
    with pytest.raises(ValidationError):
        ConfigurationReseau(port=-1)
    with pytest.raises(ValidationError):
        ConfigurationReseau(port=65536)


def test_aucun_arret_automatique_par_defaut():
    fonctionnalites = ConfigServeur().features

    assert fonctionnalites.idle_shutdown_min is None
    assert fonctionnalites.max_lifetime_min is None


def test_les_limites_sont_lues_en_minutes():
    fonctionnalites = ConfigurationFonctionnalites(
        idle_shutdown_min=60, max_lifetime_min=1440
    )

    assert (fonctionnalites.idle_shutdown_min, fonctionnalites.max_lifetime_min) == (
        60,
        1440,
    )


@pytest.mark.parametrize("cle", ["idle_shutdown_min", "max_lifetime_min"])
def test_une_limite_nulle_ou_negative_est_refusee(cle):
    with pytest.raises(ValidationError):
        ConfigurationFonctionnalites(**{cle: 0})
