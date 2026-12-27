"""Découverte du serveur par UDP, sur la boucle locale (vraies sockets)."""

import asyncio
import json
import socket

import pytest

from aiematour.common.decouverte import AnnonceServeur
from aiematour.server.decouverte import (
    ProtocoleDecouverte,
    adresse_de_decouverte,
    source_locale,
)
from aiematour.server.websocket_server import ServeurWebSocket

RECHERCHE = json.dumps({"service": "aiematour", "type": "recherche"}).encode()


class _Demandeur(asyncio.DatagramProtocol):
    def __init__(self) -> None:
        self.recus: asyncio.Queue[bytes] = asyncio.Queue()

    def datagram_received(self, data, addr):
        self.recus.put_nowait(data)


async def _demarrer(**options):
    serveur = ServeurWebSocket(host="127.0.0.1", port=0, **options)
    pret = asyncio.Event()
    tache = asyncio.create_task(serveur.demarrer(pret=lambda *_: pret.set()))
    await asyncio.wait_for(pret.wait(), 5)
    return serveur, tache


async def _arreter(serveur, tache):
    serveur.demander_arret("test")
    await asyncio.wait_for(tache, 5)


async def _envoyer(port, donnees, delai=2.0):
    """Envoie un datagramme ; renvoie la réponse, ou ``None`` après ``delai``."""
    transport, demandeur = await asyncio.get_running_loop().create_datagram_endpoint(
        _Demandeur, remote_addr=("127.0.0.1", port)
    )
    try:
        transport.sendto(donnees)
        return await asyncio.wait_for(demandeur.recus.get(), delai)
    except TimeoutError:
        return None
    finally:
        transport.close()


async def test_le_serveur_s_annonce_avec_son_nom_et_son_port_reel():
    serveur, tache = await _demarrer(port_decouverte=0, nom_serveur="Salle")
    try:
        reponse = await _envoyer(serveur.port_decouverte_effectif, RECHERCHE)
        annonce = AnnonceServeur.model_validate_json(reponse)
        assert (annonce.nom, annonce.port) == ("Salle", serveur.port_effectif)
        assert annonce.version_protocole == "1.0"
    finally:
        await _arreter(serveur, tache)
    assert serveur.port_decouverte_effectif is None


@pytest.mark.parametrize(
    "donnees",
    [
        b"bonjour",
        b'{"service": "autre", "type": "recherche"}',
        b'{"service": "aiematour", "type": "recherche", "x": 1}',
        RECHERCHE + b" " * 600,
    ],
)
async def test_un_datagramme_etranger_reste_sans_reponse(donnees):
    serveur, tache = await _demarrer(port_decouverte=0)
    try:
        assert await _envoyer(serveur.port_decouverte_effectif, donnees, 0.3) is None
    finally:
        await _arreter(serveur, tache)


async def test_sans_port_la_decouverte_est_inactive():
    serveur, tache = await _demarrer()
    try:
        assert serveur.port_decouverte_effectif is None
    finally:
        await _arreter(serveur, tache)


async def test_un_port_udp_occupe_n_empeche_pas_le_serveur_de_demarrer(caplog):
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as occupe:
        occupe.bind(("127.0.0.1", 0))
        serveur, tache = await _demarrer(port_decouverte=occupe.getsockname()[1])
        try:
            assert serveur.port_decouverte_effectif is None
            assert "indisponible" in caplog.text
        finally:
            await _arreter(serveur, tache)


@pytest.mark.parametrize(
    ("adresse", "locale"),
    [
        ("192.168.1.20", True),
        ("10.0.0.5", True),
        ("172.16.4.1", True),
        ("127.0.0.1", True),
        ("169.254.3.3", True),
        ("8.8.8.8", False),
    ],
)
def test_on_ne_repond_qu_aux_adresses_locales(adresse, locale):
    assert source_locale(adresse) is locale


def test_aucune_reponse_a_une_adresse_publique():
    envois = []

    class Transport(asyncio.DatagramTransport):
        def sendto(self, data, addr=None):
            envois.append(addr)

    protocole = ProtocoleDecouverte(b"{}")
    protocole.connection_made(Transport())
    protocole.datagram_received(RECHERCHE, ("8.8.8.8", 4000))
    protocole.datagram_received(RECHERCHE, ("192.168.1.2", 4000))

    assert envois == [("192.168.1.2", 4000)]


def test_un_serveur_limite_a_la_machine_ne_s_annonce_qu_a_elle():
    assert adresse_de_decouverte("127.0.0.1") == "127.0.0.1"
    assert adresse_de_decouverte("0.0.0.0") == "0.0.0.0"
    assert adresse_de_decouverte("192.168.1.20") == "0.0.0.0"
