"""Hébergement : démarrage du serveur local sans bloquer, échecs lisibles, pas d'orphelin."""

import socket
import time

from tests.support.client.fake_duel import FauxServeur

from aiematour.client.hebergement import (
    DemarrageServeur,
    EtatDemarrage,
    adresse_lan,
    message_echec_demarrage,
)
from aiematour.client.local_server import PortOccupeErreur, ServeurLocalErreur


def attendre(condition, delai=2.0):
    fin = time.monotonic() + delai
    while time.monotonic() < fin:
        if condition():
            return True
        time.sleep(0.005)
    return condition()


def test_le_demarrage_ne_bloque_pas_et_donne_l_adresse_une_fois_pret():
    serveur = FauxServeur(bloque=True)
    demarrage = DemarrageServeur(serveur)

    demarrage.lancer()

    assert demarrage.etat is EtatDemarrage.EN_COURS  # rendu la main tout de suite
    assert demarrage.adresse is None
    serveur.liberer.set()
    assert attendre(lambda: demarrage.etat is EtatDemarrage.PRET)
    assert demarrage.adresse.port == 8765
    assert serveur.arrets == 0


def test_un_port_occupe_donne_un_message_qui_propose_un_autre_port():
    demarrage = DemarrageServeur(FauxServeur(echec=PortOccupeErreur(8765)))

    demarrage.lancer()

    assert attendre(lambda: demarrage.etat is EtatDemarrage.ECHEC)
    assert "8765" in demarrage.message
    assert "autre port" in demarrage.message
    assert demarrage.adresse is None


def test_un_serveur_qui_s_arrete_est_explique():
    erreur = ServeurLocalErreur("Le serveur s'est arrêté (code 2) : boom")
    demarrage = DemarrageServeur(FauxServeur(echec=erreur))

    demarrage.lancer()

    assert attendre(lambda: demarrage.etat is EtatDemarrage.ECHEC)
    assert "n'a pas pu démarrer" in demarrage.message
    assert "code 2" in demarrage.message


def test_une_erreur_inattendue_arrete_le_serveur_et_est_signalee():
    serveur = FauxServeur(echec=RuntimeError("bug"))
    demarrage = DemarrageServeur(serveur)

    demarrage.lancer()

    assert attendre(lambda: demarrage.etat is EtatDemarrage.ECHEC)
    assert "inattendue" in demarrage.message
    assert serveur.arrets == 1  # pas d'orphelin


def test_annuler_pendant_le_demarrage_arrete_le_serveur_sans_attendre():
    serveur = FauxServeur(bloque=True)
    demarrage = DemarrageServeur(serveur)
    demarrage.lancer()

    debut = time.monotonic()
    demarrage.annuler()

    assert time.monotonic() - debut < 0.5  # n'attend pas la fin du démarrage
    assert serveur.arrets == 1
    serveur.liberer.set()  # le démarrage aboutit après coup : il doit s'arrêter seul
    assert attendre(lambda: demarrage.etat is EtatDemarrage.ECHEC)
    assert demarrage.message == "Hébergement annulé."
    assert demarrage.adresse is None
    assert serveur.arrets == 2


def test_annuler_un_demarrage_interrompu_est_signale_comme_annule():
    serveur = FauxServeur(
        echec=ServeurLocalErreur("Le démarrage du serveur a été annulé.")
    )
    demarrage = DemarrageServeur(serveur)
    demarrage.annuler()

    demarrage.lancer()

    assert attendre(lambda: demarrage.etat is EtatDemarrage.ECHEC)
    assert demarrage.message == "Hébergement annulé."


def test_message_de_port_occupe_cite_le_port():
    assert "9000" in message_echec_demarrage(PortOccupeErreur(9000))


# -- adresse à communiquer ----------------------------------------------------


class FausseSocket:
    def __init__(self, adresse="192.168.1.20", echec=False):
        self._adresse, self._echec = adresse, echec

    def __enter__(self):
        return self

    def __exit__(self, *_):
        return False

    def connect(self, _cible):
        if self._echec:
            raise OSError("réseau injoignable")

    def getsockname(self):
        return (self._adresse, 4242)


def test_adresse_lan_lit_l_interface_choisie_par_le_systeme(monkeypatch):
    monkeypatch.setattr(socket, "socket", lambda *_a, **_k: FausseSocket())

    assert adresse_lan() == "192.168.1.20"


def test_adresse_lan_se_rabat_sur_le_nom_de_la_machine(monkeypatch):
    monkeypatch.setattr(socket, "socket", lambda *_a, **_k: FausseSocket(echec=True))
    monkeypatch.setattr(socket, "gethostbyname", lambda _nom: "10.0.0.7")

    assert adresse_lan() == "10.0.0.7"


def test_adresse_lan_refuse_la_boucle_locale(monkeypatch):
    monkeypatch.setattr(socket, "socket", lambda *_a, **_k: FausseSocket("127.0.0.1"))
    monkeypatch.setattr(socket, "gethostbyname", lambda _nom: "127.0.1.1")

    assert adresse_lan() is None


def test_adresse_lan_sans_resolution_possible(monkeypatch):
    def echec(_nom):
        raise OSError("pas de résolution")

    monkeypatch.setattr(socket, "socket", lambda *_a, **_k: FausseSocket(echec=True))
    monkeypatch.setattr(socket, "gethostbyname", echec)

    assert adresse_lan() is None
