"""Hébergement d'un duel : démarrer le serveur local sans bloquer l'interface.

Héberger lance le serveur de parties en sous-processus (``ServeurLocal``) puis
attend qu'il réponde, ce qui peut prendre plusieurs secondes. ``DemarrageServeur``
fait ce travail dans un fil et ne montre à l'interface qu'un état à lire :
``EN_COURS``, ``PRET`` ou ``ECHEC`` avec un message destiné au joueur.

Règle de propriété (``decisions.md``) : le client hébergeur démarre, confirme et
arrête le serveur. Un démarrage qui échoue ou qui est annulé n'en laisse jamais
un actif derrière lui.
"""

from __future__ import annotations

import logging
import socket
import threading
from enum import Enum
from typing import Protocol

from aiematour.client.local_server import (
    AdresseServeur,
    PortOccupeErreur,
    ServeurLocalErreur,
)

logger = logging.getLogger(__name__)

# Adresse privée jamais jointe : voir ``adresse_lan``.
_SONDE_LAN = ("10.255.255.255", 1)


class ServeurHebergeable(Protocol):
    """Ce que l'hébergement demande à un serveur local (``ServeurLocal`` le fournit)."""

    def demarrer(self) -> AdresseServeur: ...

    def arreter(self) -> None: ...


class EtatDemarrage(Enum):
    EN_COURS = "en_cours"
    PRET = "pret"
    ECHEC = "echec"


def adresse_lan() -> str | None:
    """Adresse IPv4 de cette machine sur le réseau local, ou ``None`` si introuvable.

    C'est celle que l'autre joueur doit saisir. On interroge le système sur
    l'interface qu'il choisirait pour joindre une adresse privée : aucun paquet
    n'est envoyé (UDP, sans écriture).
    """
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sonde:
            sonde.connect(_SONDE_LAN)
            adresse = str(sonde.getsockname()[0])
    except OSError:
        adresse = ""
    if adresse and not adresse.startswith("127."):
        return adresse
    try:
        adresse = socket.gethostbyname(socket.gethostname())
    except OSError:
        return None
    return None if adresse.startswith("127.") else adresse


def message_echec_demarrage(erreur: ServeurLocalErreur) -> str:
    """Phrase destinée au joueur pour un serveur qui n'a pas pu démarrer."""
    if isinstance(erreur, PortOccupeErreur):
        return (
            f"Le port {erreur.port} est déjà utilisé (une autre partie ou un autre "
            "programme l'occupe). Choisissez un autre port."
        )
    return f"Le serveur local n'a pas pu démarrer. {erreur}"


class DemarrageServeur:
    """Démarre un serveur local dans un fil ; l'interface lit ``etat`` à chaque image."""

    def __init__(self, serveur: ServeurHebergeable) -> None:
        self._serveur = serveur
        self._verrou = threading.Lock()
        self._etat = EtatDemarrage.EN_COURS
        self._adresse: AdresseServeur | None = None
        self._message: str | None = None
        self._annule = threading.Event()
        self._fil = threading.Thread(
            target=self._travail, name="demarrage-serveur", daemon=True
        )

    def lancer(self) -> None:
        self._fil.start()

    @property
    def etat(self) -> EtatDemarrage:
        with self._verrou:
            return self._etat

    @property
    def adresse(self) -> AdresseServeur | None:
        """Adresse à joindre (boucle locale) une fois le serveur ``PRET``."""
        with self._verrou:
            return self._adresse

    @property
    def message(self) -> str | None:
        """Explication du dernier échec, à montrer au joueur."""
        with self._verrou:
            return self._message

    def annuler(self) -> None:
        """Abandonne le démarrage et arrête le serveur, quel que soit son avancement.

        Sans attente : si le serveur est en train de démarrer, le fil du démarrage
        constate l'annulation et l'arrête lui-même.
        """
        self._annule.set()
        self._serveur.arreter()

    def _travail(self) -> None:
        try:
            adresse = self._serveur.demarrer()
        except ServeurLocalErreur as erreur:
            logger.warning("Démarrage du serveur local impossible : %s", erreur)
            message = (
                "Hébergement annulé."
                if self._annule.is_set()
                else message_echec_demarrage(erreur)
            )
            self._terminer(EtatDemarrage.ECHEC, message=message)
            return
        except Exception:  # un fil ne doit jamais mourir en silence
            logger.exception("Erreur inattendue au démarrage du serveur local")
            self._serveur.arreter()
            self._terminer(
                EtatDemarrage.ECHEC,
                message="Le serveur local n'a pas pu démarrer (erreur inattendue).",
            )
            return
        if self._annule.is_set():  # annulé pendant le démarrage : pas d'orphelin
            self._serveur.arreter()
            self._terminer(EtatDemarrage.ECHEC, message="Hébergement annulé.")
            return
        self._terminer(EtatDemarrage.PRET, adresse=adresse)

    def _terminer(
        self,
        etat: EtatDemarrage,
        *,
        adresse: AdresseServeur | None = None,
        message: str | None = None,
    ) -> None:
        with self._verrou:
            self._etat = etat
            self._adresse = adresse
            self._message = message


__all__ = [
    "DemarrageServeur",
    "EtatDemarrage",
    "ServeurHebergeable",
    "adresse_lan",
    "message_echec_demarrage",
]
