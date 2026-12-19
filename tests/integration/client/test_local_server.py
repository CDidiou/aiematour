"""Tests du serveur local lancé par le client (``client/local_server.py``)."""

import socket
import subprocess
import sys
import time

import pytest

from aiematour.client import __main__ as point_entree
from aiematour.client.local_server import (
    HOTE_LAN,
    HOTE_LOCAL,
    MARQUEUR_SERVEUR,
    AdresseServeur,
    ServeurLocal,
    ServeurLocalErreur,
    commande_serveur,
    port_joignable,
    port_libre,
)


class FauxProcessus:
    def __init__(self, code_sortie=None, refuse_terminate=False):
        self.code = code_sortie
        self.refuse_terminate = refuse_terminate
        self.appels = []

    def poll(self):
        return self.code

    def terminate(self):
        self.appels.append("terminate")
        if not self.refuse_terminate:
            self.code = 0

    def kill(self):
        self.appels.append("kill")
        self.code = -9

    def wait(self, timeout=None):
        self.appels.append("wait")
        if self.code is None:
            raise subprocess.TimeoutExpired("x", timeout)
        return self.code


class Lanceur:
    def __init__(self, processus):
        self.processus = processus
        self.commandes = []

    def __call__(self, commande, **options):
        self.commandes.append((commande, options))
        return self.processus


def _serveur(processus, sonde, **options):
    horloge = iter(range(1000))
    lanceur = Lanceur(processus)
    return (
        ServeurLocal(
            lanceur=lanceur,
            sonde=sonde,
            pause=lambda _s: None,
            horloge=lambda: float(next(horloge)) / 10,
            **options,
        ),
        lanceur,
    )


def test_l_adresse_donne_l_url_websocket():
    assert AdresseServeur("127.0.0.1", 8765).url == "ws://127.0.0.1:8765"


def test_commande_en_mode_normal_lance_le_module_serveur():
    commande = commande_serveur("127.0.0.1", 9000, gele=False)

    assert commande == [
        sys.executable,
        "-m",
        "aiematour.server",
        "--host",
        "127.0.0.1",
        "--port",
        "9000",
    ]


def test_commande_en_executable_gele_utilise_le_marqueur(tmp_path):
    commande = commande_serveur("0.0.0.0", 8765, tmp_path / "s.yaml", gele=True)

    assert commande[:2] == [sys.executable, MARQUEUR_SERVEUR]
    assert commande[-2:] == ["--config", str(tmp_path / "s.yaml")]


def test_le_marqueur_du_point_d_entree_est_celui_du_module():
    assert point_entree.MARQUEUR_SERVEUR == MARQUEUR_SERVEUR


def test_port_libre_est_utilisable_puis_non_joignable():
    port = port_libre()

    assert 1 <= port <= 65535
    assert not port_joignable(HOTE_LOCAL, port)


def test_port_joignable_voit_un_port_occupe():
    with socket.socket() as ecoute:
        ecoute.bind((HOTE_LOCAL, 0))
        ecoute.listen()

        assert port_joignable(HOTE_LOCAL, ecoute.getsockname()[1])


def test_le_solo_n_ecoute_que_sur_la_boucle_locale():
    reponses = iter([False, True])  # port libre, puis serveur prêt
    serveur, lanceur = _serveur(FauxProcessus(), lambda *_: next(reponses), port=9100)

    adresse = serveur.demarrer()

    commande, _ = lanceur.commandes[0]
    assert commande[commande.index("--host") + 1] == HOTE_LOCAL
    assert adresse == AdresseServeur(HOTE_LOCAL, 9100)
    assert serveur.adresse == adresse
    serveur.arreter()


def test_l_hebergement_ecoute_sur_le_reseau_mais_le_client_se_connecte_en_local():
    reponses = iter([False, True])
    serveur, lanceur = _serveur(
        FauxProcessus(), lambda *_: next(reponses), port=8765, ouvert_au_lan=True
    )

    adresse = serveur.demarrer()

    commande, _ = lanceur.commandes[0]
    assert commande[commande.index("--host") + 1] == HOTE_LAN
    assert adresse.hote == HOTE_LOCAL
    serveur.arreter()


def test_un_port_occupe_est_refuse_sans_lancer_de_processus():
    serveur, lanceur = _serveur(FauxProcessus(), lambda *_: True, port=8765)

    with pytest.raises(ServeurLocalErreur, match="8765"):
        serveur.demarrer()

    assert lanceur.commandes == []


def test_attend_que_le_serveur_reponde():
    reponses = iter([False, False, False, True])
    serveur, _ = _serveur(FauxProcessus(), lambda *_: next(reponses), port=9100)

    assert serveur.demarrer().port == 9100
    serveur.arreter()


def test_un_processus_qui_s_arrete_est_signale_avec_son_code():
    serveur, _ = _serveur(FauxProcessus(code_sortie=2), lambda *_: False, port=9100)

    with pytest.raises(ServeurLocalErreur, match="code 2"):
        serveur.demarrer()

    assert not serveur.actif
    assert serveur.adresse is None


def test_un_serveur_trop_lent_est_arrete_apres_le_delai():
    processus = FauxProcessus()
    serveur, _ = _serveur(processus, lambda *_: False, port=9100, delai_demarrage_s=0.5)

    with pytest.raises(ServeurLocalErreur, match="ne répond pas"):
        serveur.demarrer()

    assert "terminate" in processus.appels


def test_un_arret_demande_pendant_le_demarrage_l_annule_sans_orphelin():
    """L'utilisateur annule l'hébergement alors que le serveur n'a pas encore répondu."""
    processus = FauxProcessus()
    sondes = []

    def sonde(*_args):
        sondes.append(1)
        if len(sondes) == 3:  # 1 : port libre ?  2, 3 : le serveur répond-il ?
            serveur.arreter()  # ce que ferait un autre fil, ici et maintenant
        return False

    serveur, _ = _serveur(processus, sonde, port=9100, delai_demarrage_s=60)

    with pytest.raises(ServeurLocalErreur, match="annulé"):
        serveur.demarrer()

    assert not serveur.actif
    assert serveur.adresse is None
    assert "terminate" in processus.appels


def test_un_lancement_impossible_est_une_erreur_du_serveur_local():
    def lanceur(*_a, **_k):
        raise FileNotFoundError("python introuvable")

    serveur = ServeurLocal(lanceur=lanceur, sonde=lambda *_: False, port=9100)

    with pytest.raises(ServeurLocalErreur, match="introuvable"):
        serveur.demarrer()


def test_un_deuxieme_demarrage_est_refuse():
    reponses = iter([False, True])
    serveur, _ = _serveur(FauxProcessus(), lambda *_: next(reponses), port=9100)
    serveur.demarrer()

    with pytest.raises(ServeurLocalErreur, match="déjà"):
        serveur.demarrer()
    serveur.arreter()


def test_un_arret_qui_ne_vient_pas_est_force():
    processus = FauxProcessus(refuse_terminate=True)
    reponses = iter([False, True])
    serveur, _ = _serveur(processus, lambda *_: next(reponses), port=9100)
    serveur.demarrer()
    original = processus.wait
    delais = []

    def wait(timeout=None):
        delais.append(timeout)
        return original(timeout)

    processus.wait = wait
    serveur.arreter()

    assert processus.appels.count("kill") == 1
    assert delais[0] is not None


def test_arreter_deux_fois_ou_sans_demarrer_est_sans_effet():
    serveur = ServeurLocal(lanceur=Lanceur(FauxProcessus()), sonde=lambda *_: False)

    serveur.arreter()
    serveur.arreter()


def test_le_gestionnaire_de_contexte_demarre_et_arrete():
    processus = FauxProcessus()
    reponses = iter([False, True])
    serveur, _ = _serveur(processus, lambda *_: next(reponses), port=9100)

    with serveur as ouvert:
        assert ouvert.actif

    assert "terminate" in processus.appels
    assert not serveur.actif


def test_vrai_serveur_demarre_repond_puis_s_arrete():
    """Lance réellement ``python -m aiematour.server`` sur un port libre."""
    with ServeurLocal(delai_demarrage_s=20) as serveur:
        adresse = serveur.adresse
        assert adresse is not None
        assert port_joignable(adresse.hote, adresse.port)
        assert serveur.actif

    fin = time.monotonic() + 2.0
    while port_joignable(adresse.hote, adresse.port):
        if time.monotonic() >= fin:
            break
        time.sleep(0.05)

    assert not port_joignable(adresse.hote, adresse.port)


def test_vrai_serveur_sur_un_port_occupe_est_refuse():
    with socket.socket() as ecoute:
        ecoute.bind((HOTE_LOCAL, 0))
        ecoute.listen()
        with pytest.raises(ServeurLocalErreur, match="déjà utilisé"):
            ServeurLocal(port=ecoute.getsockname()[1]).demarrer()
