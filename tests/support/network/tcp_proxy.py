"""Relais TCP coupable : simule une coupure réseau entre un client et un serveur.

Le client se connecte au port du relais, qui relaie les octets vers le serveur.
``couper()`` ferme brutalement toutes les connexions en cours et refuse les
nouvelles ; ``retablir()`` les accepte de nouveau. Pour le serveur comme pour le
client, c'est ce que produit un câble débranché puis rebranché, sans aucune
fermeture WebSocket propre.

Aucune dépendance au jeu : le relais ne comprend pas le protocole.
"""

from __future__ import annotations

import contextlib
import socket
import threading
from types import TracebackType
from typing import Self

_TAILLE_LECTURE = 65536


class RelaisTcp:
    def __init__(self, port_cible: int, hote_cible: str = "127.0.0.1") -> None:
        self._cible = (hote_cible, port_cible)
        self._ecoute = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self._ecoute.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self._ecoute.bind(("127.0.0.1", 0))
        self._ecoute.listen()
        self._ecoute.settimeout(0.1)
        self.port: int = self._ecoute.getsockname()[1]
        self._verrou = threading.Lock()
        self._sockets: list[socket.socket] = []
        self._coupe = False
        self._arret = threading.Event()
        self.connexions_acceptees = 0
        self._fil = threading.Thread(
            target=self._accepter, name="relais-tcp", daemon=True
        )
        self._fil.start()

    # -- Pilotage ------------------------------------------------------------------

    def couper(self) -> None:
        """Ferme toutes les connexions relayées et refuse les suivantes."""
        with self._verrou:
            self._coupe = True
            sockets, self._sockets = self._sockets, []
        for sock in sockets:
            self._fermer(sock)

    def retablir(self) -> None:
        """Accepte de nouveau les connexions."""
        with self._verrou:
            self._coupe = False

    def fermer(self) -> None:
        self._arret.set()
        self.couper()
        with contextlib.suppress(OSError):
            self._ecoute.close()
        self._fil.join(timeout=2.0)

    def __enter__(self) -> Self:
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        tb: TracebackType | None,
    ) -> None:
        self.fermer()

    # -- Interne -------------------------------------------------------------------

    @staticmethod
    def _fermer(sock: socket.socket) -> None:
        with contextlib.suppress(OSError):
            sock.shutdown(socket.SHUT_RDWR)
        with contextlib.suppress(OSError):
            sock.close()

    def _accepter(self) -> None:
        while not self._arret.is_set():
            try:
                client, _ = self._ecoute.accept()
            except TimeoutError:
                continue
            except OSError:
                return
            with self._verrou:
                refuse = self._coupe
            if refuse:
                self._fermer(client)
                continue
            try:
                serveur = socket.create_connection(self._cible, timeout=2.0)
            except OSError:
                self._fermer(client)
                continue
            serveur.settimeout(None)
            client.settimeout(None)
            with self._verrou:
                if self._coupe:
                    refuse = True
                else:
                    self._sockets += [client, serveur]
                    self.connexions_acceptees += 1
            if refuse:
                self._fermer(client)
                self._fermer(serveur)
                continue
            for source, destination in ((client, serveur), (serveur, client)):
                threading.Thread(
                    target=self._pomper,
                    args=(source, destination),
                    name="relais-tcp-pompe",
                    daemon=True,
                ).start()

    def _pomper(self, source: socket.socket, destination: socket.socket) -> None:
        try:
            while True:
                donnees = source.recv(_TAILLE_LECTURE)
                if not donnees:
                    break
                destination.sendall(donnees)
        except OSError:
            pass
        finally:
            self._fermer(source)
            self._fermer(destination)
