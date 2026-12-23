"""Serveur solo : configuration, bandeau, repli de port et sortie."""

import errno
import tomllib
from pathlib import Path

import pytest

from aiematour.server import solo
from aiematour.server.config_server import ConfigServeur


def config_solo(**options):
    return solo.configuration_solo(**{"port": solo.PORT_SOLO_PAR_DEFAUT, **options})


# ----------------------------------------------------------------------
# Configuration
# ----------------------------------------------------------------------


def test_le_solo_ecoute_sur_la_boucle_locale_avec_le_port_par_defaut():
    config = config_solo()

    assert (config.network.address, config.network.port) == ("127.0.0.1", 8766)


def test_l_option_reseau_ouvre_le_solo_au_reseau_local():
    config = config_solo(reseau_local=True)

    assert (config.network.address, config.network.port) == ("0.0.0.0", 8766)


def test_le_port_solo_est_distinct_du_port_lan():
    assert solo.PORT_SOLO_PAR_DEFAUT != ConfigServeur().network.port


def test_le_solo_s_arrete_apres_60_minutes_sans_connexion_sans_duree_maximale():
    config = config_solo()

    assert config.features.idle_shutdown_min == 60
    assert config.features.max_lifetime_min is None


def test_la_ligne_de_commande_remplace_les_limites():
    config = config_solo(inactivite_min=15, duree_max_min=240)

    assert (config.features.idle_shutdown_min, config.features.max_lifetime_min) == (
        15,
        240,
    )


def test_un_fichier_de_configuration_ne_peut_pas_ouvrir_le_solo_au_reseau(tmp_path):
    fichier = tmp_path / "serveur.yaml"
    fichier.write_text(
        "network:\n  address: 0.0.0.0\n  port: 9999\nfeatures:\n  cheat_mode: true\n"
        "  idle_shutdown_min: 5\n",
        encoding="utf-8",
    )

    config = config_solo(config_path=fichier)

    assert config.network.address == "127.0.0.1"
    assert config.network.port == solo.PORT_SOLO_PAR_DEFAUT  # le port vient des options
    assert config.features.cheat_mode is True  # le reste du fichier est conservé
    assert config.features.idle_shutdown_min == 5  # limite du fichier conservée


def test_les_limites_a_zero_sont_refusees_en_ligne_de_commande():
    with pytest.raises(SystemExit):
        solo.lire_arguments(["--inactivite-min", "0"])
    with pytest.raises(SystemExit):
        solo.lire_arguments(["--duree-max-min", "0"])


# ----------------------------------------------------------------------
# Bandeau et messages
# ----------------------------------------------------------------------


def test_le_bandeau_donne_adresse_port_et_arret():
    texte = solo.bandeau("127.0.0.1", 8766, inactivite_min=60)

    assert "Adresse : 127.0.0.1" in texte
    assert "Port    : 8766" in texte
    assert "Ctrl+C" in texte and "fermez cette fenêtre" in texte.lower()
    assert "60 minutes" in texte
    assert "déjà utilisé" not in texte


def test_le_bandeau_signale_un_port_habituel_occupe():
    texte = solo.bandeau(
        "127.0.0.1", 51234, inactivite_min=60, port_habituel_occupe=True
    )

    assert "8766" in texte and "déjà utilisé" in texte
    assert "Port    : 51234" in texte


def test_les_durees_s_accordent_au_singulier():
    assert "1 minute " in solo.bandeau("127.0.0.1", 1, inactivite_min=1)
    assert "depuis 1 minute." in solo.message_arret(
        "inactivite", config_solo(inactivite_min=1)
    )


def test_le_message_d_arret_donne_la_raison():
    config = config_solo(inactivite_min=60, duree_max_min=120)

    assert "60 minutes" in solo.message_arret("inactivite", config)
    assert "120 minutes" in solo.message_arret("duree_max", config)
    assert solo.message_arret(None, config) == "Serveur arrêté."


# ----------------------------------------------------------------------
# main
# ----------------------------------------------------------------------


@pytest.fixture(name="servir_simule")
def _servir_simule(monkeypatch):
    appels = []

    def installer(comportement):
        async def servir(config, *, pret=None):
            appels.append(config)
            return await comportement(config, pret, len(appels))

        monkeypatch.setattr(solo, "servir_config", servir)
        return appels

    return installer


def test_main_affiche_le_bandeau_une_fois_pret(servir_simule, capsys):
    async def comportement(config, pret, _n):
        pret(config.network.address, 8766)

    appels = servir_simule(comportement)

    assert solo.main(["--sans-pause"]) == 0
    sortie = capsys.readouterr().out
    assert "Port    : 8766" in sortie and "Serveur arrêté." in sortie
    assert len(appels) == 1


def test_main_en_reseau_affiche_l_adresse_a_saisir(servir_simule, monkeypatch, capsys):
    async def comportement(config, pret, _n):
        assert config.network.address == "0.0.0.0"
        pret(config.network.address, 8766)

    servir_simule(comportement)
    monkeypatch.setattr(solo, "adresse_reseau_local", lambda: "192.168.1.20")

    assert solo.main(["--reseau", "--sans-pause"]) == 0
    assert "Adresse : 192.168.1.20" in capsys.readouterr().out


def test_main_affiche_le_port_reel_quand_le_port_zero_est_demande(
    servir_simule, capsys
):
    async def comportement(config, pret, _n):
        assert config.network.port == 0
        pret(config.network.address, 40123)

    servir_simule(comportement)

    assert solo.main(["--port", "0", "--sans-pause"]) == 0
    assert "Port    : 40123" in capsys.readouterr().out


def test_main_bascule_sur_un_port_libre_si_le_port_par_defaut_est_occupe(
    servir_simule, capsys
):
    async def comportement(config, pret, n):
        if n == 1:
            raise OSError(errno.EADDRINUSE, "Address already in use")
        pret(config.network.address, 40123)

    appels = servir_simule(comportement)

    assert solo.main(["--sans-pause"]) == 0
    assert [c.network.port for c in appels] == [8766, 0]
    assert "déjà utilisé" in capsys.readouterr().out


def test_main_ne_remplace_pas_un_port_demande_explicitement(servir_simule, capsys):
    async def comportement(_config, _pret, _n):
        raise OSError(errno.EADDRINUSE, "Address already in use")

    appels = servir_simule(comportement)

    assert solo.main(["--port", "9000", "--sans-pause"]) == solo.CODE_SORTIE_ERREUR
    assert len(appels) == 1
    assert "9000" in capsys.readouterr().err


def test_main_signale_un_arret_sur_inactivite(servir_simule, capsys):
    async def comportement(_config, pret, _n):
        pret("127.0.0.1", 8766)
        return "inactivite"

    servir_simule(comportement)

    assert solo.main(["--sans-pause"]) == 0
    assert "aucune connexion depuis 60 minutes" in capsys.readouterr().out


def test_main_s_arrete_proprement_sur_ctrl_c(servir_simule, capsys):
    async def comportement(_config, _pret, _n):
        raise KeyboardInterrupt

    servir_simule(comportement)

    assert solo.main(["--sans-pause"]) == 0
    assert "Serveur arrêté." in capsys.readouterr().out


def test_main_refuse_un_fichier_de_configuration_absent(capsys, tmp_path):
    code = solo.main(["--config", str(tmp_path / "absent.yaml"), "--sans-pause"])

    assert code == solo.CODE_SORTIE_CONFIGURATION
    assert "invalide" in capsys.readouterr().err


# ----------------------------------------------------------------------
# Déclaration de la commande
# ----------------------------------------------------------------------


def test_la_commande_est_declaree_dans_pyproject():
    racine = Path(__file__).resolve().parents[3]
    pyproject = tomllib.loads((racine / "pyproject.toml").read_text(encoding="utf-8"))

    assert (
        pyproject["project"]["scripts"]["aiematour-serveur-solo"]
        == "aiematour.server.solo:main"
    )
