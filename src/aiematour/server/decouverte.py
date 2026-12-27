"""Réponse aux recherches de serveur diffusées sur le réseau local."""

from __future__ import annotations

import asyncio
import ipaddress
import logging
import secrets
import socket
from typing import Self

from pydantic import ValidationError

from aiematour.common.decouverte import (
    SERVICE,
    TAILLE_MAX_DATAGRAMME,
    AnnonceServeur,
    DemandeDecouverte,
)
from aiematour.common.messages import VERSION_PROTOCOLE

logger = logging.getLogger(__name__)

HOTES_BOUCLE_LOCALE = ("127.0.0.1", "localhost", "::1")


def adresse_de_decouverte(hote_serveur: str) -> str:
    """Un serveur limité à la machine ne s'annonce qu'à elle."""
    return "127.0.0.1" if hote_serveur in HOTES_BOUCLE_LOCALE else "0.0.0.0"


def source_locale(adresse: str) -> bool:
    """Vrai pour une adresse privée ou locale : on ne répond pas à Internet."""
    ip = ipaddress.ip_address(adresse)
    return ip.is_private or ip.is_loopback or ip.is_link_local


class ProtocoleDecouverte(asyncio.DatagramProtocol):
    def __init__(self, annonce: bytes) -> None:
        self._annonce = annonce
        self._transport: asyncio.DatagramTransport | None = None

    def connection_made(self, transport: asyncio.BaseTransport) -> None:
        assert isinstance(transport, asyncio.DatagramTransport)
        self._transport = transport

    def datagram_received(self, data: bytes, addr: tuple[str, int]) -> None:
        if len(data) > TAILLE_MAX_DATAGRAMME or not source_locale(addr[0]):
            return
        try:
            DemandeDecouverte.model_validate_json(data)
        except ValidationError:
            logger.debug("Datagramme de découverte ignoré, de %s", addr[0])
            return
        if self._transport is not None:
            logger.debug("Recherche de serveur reçue de %s", addr[0])
            self._transport.sendto(self._annonce, addr)

    def error_received(self, exc: Exception) -> None:
        logger.debug("Découverte : %s", exc)


class ServiceDecouverte:
    """Socket UDP ouverte tant que le serveur écoute."""

    def __init__(self, transport: asyncio.DatagramTransport) -> None:
        self._transport = transport

    @property
    def port(self) -> int:
        return int(self._transport.get_extra_info("sockname")[1])

    @classmethod
    async def ouvrir(
        cls, *, hote_serveur: str, port_serveur: int, nom: str, port: int
    ) -> Self | None:
        """Ouvre la découverte ; ``None`` si impossible (le serveur continue)."""
        annonce = AnnonceServeur(
            service=SERVICE,
            type="annonce",
            id=secrets.token_hex(8),
            nom=nom[:64],
            port=port_serveur,
            version_protocole=VERSION_PROTOCOLE,
        )
        adresse = adresse_de_decouverte(hote_serveur)
        douille = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try:
            douille.bind((adresse, port))
            douille.setblocking(False)
            transport, _ = await asyncio.get_running_loop().create_datagram_endpoint(
                lambda: ProtocoleDecouverte(annonce.model_dump_json().encode()),
                sock=douille,
            )
        except OSError as erreur:
            douille.close()
            logger.warning(
                "Découverte sur le réseau local indisponible (UDP %s) : %s",
                port,
                erreur,
            )
            return None
        service = cls(transport)
        logger.info("Découverte sur le réseau local : UDP %s", service.port)
        return service

    def fermer(self) -> None:
        self._transport.close()
