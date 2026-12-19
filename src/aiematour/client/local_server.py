"""Serveur de parties lancé par le client dans un sous-processus.

Le client parle toujours au serveur par le protocole, à une adresse.
Cette classe fournit l'adresse d'un serveur local :

- solo (V3) : ``ServeurLocal()``, écoute sur la boucle locale seulement, port libre ;
- hébergement d'un duel : ``ServeurLocal(ouvert_au_lan=True, port=8765)``.

Le serveur est le même programme qu'un serveur dédié. Ce module n'importe rien
du paquet ``server`` : il le lance comme un programme externe.
"""

from __future__ import annotations

import atexit
import logging
import socket
import subprocess
import sys
import tempfile
import time
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import IO, Any, Self

logger = logging.getLogger(__name__)

MARQUEUR_SERVEUR = "--aiematour-serveur"
HOTE_LOCAL = "127.0.0.1"
HOTE_LAN = "0.0.0.0"
DELAI_DEMARRAGE_S = 10.0
DELAI_ARRET_S = 5.0
INTERVALLE_SONDE_S = 0.05


_DEMARRAGE_ANNULE = "Le démarrage du serveur a été annulé."


class ServeurLocalErreur(RuntimeError):
    """Le serveur local n'a pas pu démarrer ou n'est plus joignable."""


class PortOccupeErreur(ServeurLocalErreur):
    """Le port demandé est déjà pris : un autre serveur (ou programme) l'écoute."""

    def __init__(self, port: int) -> None:
        super().__init__(f"Le port {port} est déjà utilisé.")
        self.port = port


@dataclass(frozen=True, slots=True)
class AdresseServeur:
    """Adresse à laquelle un client se connecte."""

    hote: str
    port: int

    @property
    def url(self) -> str:
        return f"ws://{self.hote}:{self.port}"


def commande_serveur(
    hote: str, port: int, config: Path | None = None, *, gele: bool | None = None
) -> list[str]:
    """Commande qui lance le serveur.

    Dans l'exécutable PyInstaller, on relance ce même exécutable avec
    ``--aiematour-serveur`` (voir ``client/__main__.py``).
    """
    est_gele = getattr(sys, "frozen", False) if gele is None else gele
    base = (
        [sys.executable, MARQUEUR_SERVEUR]
        if est_gele
        else [sys.executable, "-m", "aiematour.server"]
    )
    commande = [*base, "--host", hote, "--port", str(port)]
    if config is not None:
        commande += ["--config", str(config)]
    return commande


def port_libre(hote: str = HOTE_LOCAL) -> int:
    """Demande au système un port TCP libre."""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind((hote, 0))
        return int(sock.getsockname()[1])


def port_joignable(hote: str, port: int, delai_s: float = 0.2) -> bool:
    """Vrai si quelque chose accepte déjà une connexion TCP à cette adresse."""
    try:
        with socket.create_connection((hote, port), timeout=delai_s):
            return True
    except OSError:
        return False


class ServeurLocal:
    """Cycle de vie d'un serveur local : démarrer, attendre qu'il réponde, arrêter."""

    def __init__(
        self,
        *,
        ouvert_au_lan: bool = False,
        port: int | None = None,
        config: Path | None = None,
        delai_demarrage_s: float = DELAI_DEMARRAGE_S,
        lanceur: Callable[..., subprocess.Popen[bytes]] = subprocess.Popen,
        sonde: Callable[[str, int], bool] = port_joignable,
        pause: Callable[[float], None] = time.sleep,
        horloge: Callable[[], float] = time.monotonic,
    ) -> None:
        self._bind = HOTE_LAN if ouvert_au_lan else HOTE_LOCAL
        self._port_demande = port
        self._config = config
        self._delai_demarrage_s = delai_demarrage_s
        self._lanceur = lanceur
        self._sonde = sonde
        self._pause = pause
        self._horloge = horloge
        self._processus: subprocess.Popen[bytes] | None = None
        self._journal: IO[bytes] | None = None
        self._adresse: AdresseServeur | None = None

    @property
    def adresse(self) -> AdresseServeur | None:
        """Adresse jointe par le client (boucle locale), ou ``None`` si arrêté."""
        return self._adresse

    @property
    def actif(self) -> bool:
        return self._processus is not None and self._processus.poll() is None

    def demarrer(self) -> AdresseServeur:
        """Lance le serveur et attend qu'il accepte les connexions.

        Lève ``ServeurLocalErreur`` si le port est occupé, si le processus
        s'arrête, si le délai de démarrage est dépassé, ou si ``arreter()`` est
        appelé (depuis un autre fil) avant que le serveur ne réponde.
        """
        if self._processus is not None:
            raise ServeurLocalErreur("Le serveur local est déjà démarré.")
        port = self._port_demande if self._port_demande is not None else port_libre()
        if self._sonde(HOTE_LOCAL, port):
            raise PortOccupeErreur(port)

        commande = commande_serveur(self._bind, port, self._config)
        logger.info("Démarrage du serveur local : %s", commande)
        self._journal = tempfile.TemporaryFile()  # noqa: SIM115 - fermé dans _nettoyer
        options: dict[str, Any] = {}
        if sys.platform == "win32":
            options["creationflags"] = getattr(subprocess, "CREATE_NO_WINDOW", 0)
        try:
            self._processus = self._lanceur(
                commande,
                stdin=subprocess.DEVNULL,
                stdout=self._journal,
                stderr=subprocess.STDOUT,
                **options,
            )
        except OSError as erreur:
            self._nettoyer()
            raise ServeurLocalErreur(f"Lancement impossible : {erreur}") from erreur
        atexit.register(self.arreter)

        try:
            self._attendre(port)
        except ServeurLocalErreur:
            self.arreter()
            raise
        if self._processus is None:  # arrêté depuis un autre fil pendant l'attente
            raise ServeurLocalErreur(_DEMARRAGE_ANNULE)
        self._adresse = AdresseServeur(HOTE_LOCAL, port)
        return self._adresse

    def _attendre(self, port: int) -> None:
        fin = self._horloge() + self._delai_demarrage_s
        while True:
            processus = self._processus
            if processus is None:  # ``arreter()`` appelé depuis un autre fil
                raise ServeurLocalErreur(_DEMARRAGE_ANNULE)
            code = processus.poll()
            if code is not None:
                raise ServeurLocalErreur(
                    f"Le serveur s'est arrêté (code {code}) : {self._fin_du_journal()}"
                )
            if self._sonde(HOTE_LOCAL, port):
                return
            if self._horloge() >= fin:
                raise ServeurLocalErreur(
                    f"Le serveur ne répond pas après {self._delai_demarrage_s:g} s."
                )
            self._pause(INTERVALLE_SONDE_S)

    def _fin_du_journal(self, octets: int = 600) -> str:
        if self._journal is None:
            return ""
        try:
            self._journal.flush()
            self._journal.seek(0, 2)
            taille = self._journal.tell()
            self._journal.seek(max(0, taille - octets))
            return self._journal.read().decode("utf-8", errors="replace").strip()
        except (OSError, ValueError):
            return ""

    def arreter(self) -> None:
        """Arrête le serveur ; sans effet s'il n'est pas démarré."""
        processus, self._processus = self._processus, None
        self._adresse = None
        atexit.unregister(self.arreter)
        if processus is not None:
            if processus.poll() is None:
                processus.terminate()
                try:
                    processus.wait(timeout=DELAI_ARRET_S)
                except subprocess.TimeoutExpired:
                    logger.warning("Le serveur local ne s'arrête pas : arrêt forcé.")
                    processus.kill()

            processus.wait()        
        self._nettoyer()

    def _nettoyer(self) -> None:
        if self._journal is not None:
            self._journal.close()
            self._journal = None

    def __enter__(self) -> Self:
        self.demarrer()
        return self

    def __exit__(self, *_exc: object) -> None:
        self.arreter()


__all__ = [
    "AdresseServeur",
    "PortOccupeErreur",
    "ServeurLocal",
    "ServeurLocalErreur",
    "commande_serveur",
    "port_joignable",
    "port_libre",
]
