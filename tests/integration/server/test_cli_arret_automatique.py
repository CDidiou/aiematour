"""Options de ligne de commande d'arrêt automatique et de port libre."""

from pathlib import Path

import pytest

from aiematour.server import cli


def test_les_options_d_arret_automatique_sont_lues():
    args = cli.lire_arguments(["--inactivite-min", "60", "--duree-max-min", "1440"])

    assert (args.inactivite_min, args.duree_max_min) == (60, 1440)
    sans = cli.lire_arguments([])
    assert (sans.inactivite_min, sans.duree_max_min) == (None, None)


@pytest.fixture(name="fichier")
def _fichier(tmp_path):
    chemin = tmp_path / "serveur.yaml"
    chemin.write_text("features:\n  idle_shutdown_min: 10\n", encoding="utf-8")
    return chemin


def test_la_ligne_de_commande_remplace_les_limites_du_fichier(fichier):
    config = cli._config_effective(
        fichier, None, None, inactivite_min=30, duree_max_min=90
    )

    assert config.features.idle_shutdown_min == 30
    assert config.features.max_lifetime_min == 90


def test_sans_option_les_limites_du_fichier_sont_conservees(fichier):
    config = cli._config_effective(fichier, None, None)

    assert config.features.idle_shutdown_min == 10
    assert config.features.max_lifetime_min is None


def test_le_port_zero_passe_la_validation_de_la_ligne_de_commande(fichier):
    config = cli._config_effective(fichier, "127.0.0.1", 0)

    assert (config.network.address, config.network.port) == ("127.0.0.1", 0)


def test_main_transmet_les_limites_au_service(monkeypatch):
    appels = []

    async def servir_simule(config_path, **options):
        appels.append((config_path, options))

    monkeypatch.setattr(cli, "servir", servir_simule)

    assert cli.main(["--inactivite-min", "45"]) == 0
    assert appels == [(Path("config/serveur.yaml"), {"inactivite_min": 45})]


def test_main_signale_un_arret_automatique(monkeypatch, caplog):
    async def servir_simule(_config_path):
        return "inactivite"

    monkeypatch.setattr(cli, "servir", servir_simule)
    caplog.set_level("INFO")

    assert cli.main([]) == 0
    assert "inactivite" in caplog.text


@pytest.mark.parametrize("option", ["--inactivite-min", "--duree-max-min"])
def test_une_limite_nulle_est_refusee_par_la_validation(monkeypatch, caplog, option):
    # La validation de la configuration refuse 0 : le serveur ne démarre pas.
    assert cli.main([option, "0"]) == cli.CODE_SORTIE_CONFIGURATION
    assert "invalide" in caplog.text
