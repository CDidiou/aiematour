"""Serveur de scène : un faux serveur WebSocket que le test pilote message par message.

Il parle le protocole V1.0 (hello/welcome, connexion/connecte, debut_partie,
snapshot, action/action_result, resync_request) mais n'a ni moteur ni salon :
le test décide de ce qu'il envoie, à quel moment, avec quel ``seq``, et quand
il coupe. C'est ce qui permet de tester les cas que le vrai serveur ne produit
pas sur demande : trous de séquence, doublons, silence, coupure franche, refus
de version.

Un seul fil traite la connexion en cours (lecture, écriture, ordres du test) :
les ordres du test passent par une file, comme pour le client.
"""

from __future__ import annotations

import queue
import threading
import time
from collections.abc import Callable
from typing import Any

from websockets.exceptions import ConnectionClosed
from websockets.sync.server import ServerConnection, serve

from aiematour.common.characters import PERSONNAGES
from aiematour.common.protocol import decoder_message, encoder_message

PARTIE_ID = "partie-1"
PORTEE_TOUR = 150.0


def attendre(condition: Callable[[], bool], delai: float = 5.0) -> bool:
    """Attend qu'une condition devienne vraie ; ``False`` si le délai passe."""
    fin = time.monotonic() + delai
    while time.monotonic() < fin:
        if condition():
            return True
        time.sleep(0.005)
    return condition()


def catalogue() -> list[dict[str, Any]]:
    return [
        {
            "nom": p.nom,
            "cout": float(p.cout),
            "pv": p.pv,
            "attaque": p.attaque,
            "vitesse": p.vitesse,
            "portee": p.portee,
            "fort_contre": p.fort_contre,
            "faible_contre": p.faible_contre,
        }
        for p in PERSONNAGES
    ]


def etat_public(
    tick: int,
    *,
    camp: str = "A",
    etat: str = "en_cours",
    soldats: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Payload de snapshot minimal. ``energie`` vaut le tick : lisible dans la vue."""
    return {
        "etat": etat,
        "mon_camp": camp,
        "energie": float(tick),
        "energie_max": 1000.0,
        "tours": [],
        "soldats": soldats or [],
        "tirs": [],
    }


def soldat(x: float, *, id: int = 1, camp: str = "A") -> dict[str, Any]:
    return {
        "id": id,
        "camp": camp,
        "nom": PERSONNAGES[0].nom,
        "x": x,
        "y": 100.0,
        "pv": 10.0,
        "pv_max": 10.0,
        "rayon": 5.0,
    }


class ServeurDeScene:
    def __init__(
        self,
        *,
        version_acceptee: bool = True,
        jeton_invalide: bool = False,
        sans_debut_partie: bool = False,
    ) -> None:
        self.version_acceptee = version_acceptee
        self.jeton_invalide = jeton_invalide  # refuse toute reprise
        self.sans_debut_partie = sans_debut_partie
        self.muet_aux_poses = False  # ne répond pas aux actions
        self.refus_poses: str | None = None  # code de refus à renvoyer, sinon accepte
        self.tick = 0

        self.connexions = 0  # handshakes aboutis
        self.jetons_recus: list[str | None] = []
        self.actions: list[dict[str, Any]] = []  # payloads reçus, doublons compris
        self.resyncs: list[dict[str, Any]] = []
        self.messages_recus: list[dict[str, Any]] = []

        self._ordres: queue.SimpleQueue[Callable[[ServerConnection], None]] = (
            queue.SimpleQueue()
        )
        self._seq = 0
        self._arret = threading.Event()
        self._serveur = serve(self._connexion, "127.0.0.1", 0)
        self.port: int = self._serveur.socket.getsockname()[1]
        self._fil = threading.Thread(
            target=self._serveur.serve_forever, name="serveur-de-scene", daemon=True
        )
        self._fil.start()

    # -- Ordres du test ------------------------------------------------------------

    def emettre(
        self,
        type_message: str,
        payload: dict[str, Any],
        *,
        decalage: int = 0,
        tick: int | None = None,
        partie: bool = True,
    ) -> None:
        """Envoie un message serveur.

        ``decalage`` fabrique les anomalies de séquence : 0 = le ``seq`` suivant,
        ``n > 0`` = ``n`` messages perdus avant celui-ci (trou), ``-1`` = le ``seq``
        du message précédent (doublon).
        """

        def envoyer(ws: ServerConnection) -> None:
            self._envoyer(
                ws,
                type_message,
                payload,
                decalage=decalage,
                tick=tick,
                partie=partie,
            )

        self._ordres.put(envoyer)

    def snapshot(self, tick: int, *, decalage: int = 0, **kw: Any) -> None:
        """Snapshot du tick donné (le serveur avance jusque-là)."""
        self.tick = tick
        self.emettre("snapshot", etat_public(tick, **kw), tick=tick, decalage=decalage)

    def emettre_brut(self, texte: str | bytes) -> None:
        """Envoie une trame telle quelle (messages invalides, hors protocole)."""
        self._ordres.put(lambda ws, t=texte: ws.send(t))

    def couper(self) -> None:
        """Coupure franche, sans code de fermeture propre."""
        self._ordres.put(lambda ws: ws.close(1011, "coupure"))

    def fermer_avec(self, code: int, raison: str = "") -> None:
        self._ordres.put(lambda ws: ws.close(code, raison))

    def arreter(self) -> None:
        """Éteint le serveur : plus aucune connexion possible."""
        self._arret.set()
        self._serveur.shutdown()
        self._fil.join(timeout=3.0)

    # -- Connexion -----------------------------------------------------------------

    def _envoyer(
        self,
        ws: ServerConnection,
        type_message: str,
        payload: dict[str, Any],
        *,
        decalage: int = 0,
        tick: int | None = None,
        partie: bool = False,
    ) -> None:
        seq = self._seq + 1 + decalage
        self._seq = max(self._seq, seq)
        message: dict[str, Any] = {
            "version_protocole": "1.0",
            "type": type_message,
            "seq": seq,
            "payload": payload,
        }
        if partie:
            message["partie_id"] = PARTIE_ID
        if tick is not None:
            message["tick"] = tick
        ws.send(encoder_message(message, direction="serveur"))

    def _recevoir(self, ws: ServerConnection) -> dict[str, Any]:
        message = decoder_message(ws.recv(timeout=5.0), direction="client")
        self.messages_recus.append(message)
        return message

    def _connexion(self, ws: ServerConnection) -> None:
        try:
            self._servir(ws)
        except (ConnectionClosed, TimeoutError):
            pass  # le client est parti : normal dans ces tests

    def _servir(self, ws: ServerConnection) -> None:
        self._seq = 0
        self._recevoir(ws)  # hello
        self._envoyer(
            ws,
            "welcome",
            {"version_serveur": "scene", "version_acceptee": self.version_acceptee},
        )
        if not self.version_acceptee:
            ws.close(1002, "Version de protocole incompatible")
            return
        jeton_recu = self._recevoir(ws)["payload"].get("jeton_reprise")
        self.jetons_recus.append(jeton_recu)
        if jeton_recu is not None and self.jeton_invalide:
            self._envoyer(
                ws, "refus", {"code": "jeton_invalide", "message": "Jeton invalide."}
            )
            ws.close(1008, "Jeton invalide")
            return
        self.connexions += 1
        self._envoyer(
            ws,
            "connecte",
            {
                "profil": {"pseudo": "Bob", "joueur_id": "joueur-b"},
                "jeton_reprise": f"jeton-{self.connexions}",
            },
        )
        while not self._ordres.empty():  # ordres périmés d'une connexion précédente
            self._ordres.get_nowait()
        if jeton_recu is None and not self.sans_debut_partie:
            self._envoyer(
                ws,
                "debut_partie",
                {
                    "salon_id": "salon-1",
                    "camp": "A",
                    "catalogue": catalogue(),
                    "portee_tour": PORTEE_TOUR,
                    "graine": 1,
                },
                partie=True,
            )
        if not self.sans_debut_partie:
            self._envoyer(
                ws, "snapshot", etat_public(self.tick), tick=self.tick, partie=True
            )
        self._boucle(ws)

    def _boucle(self, ws: ServerConnection) -> None:
        while not self._arret.is_set():
            while True:
                try:
                    ordre = self._ordres.get_nowait()
                except queue.Empty:
                    break
                ordre(ws)
            try:
                brut = ws.recv(timeout=0.01)
            except TimeoutError:
                continue
            message = decoder_message(brut, direction="client")
            self.messages_recus.append(message)
            if message["type"] == "action":
                self._action(ws, message["payload"])
            elif message["type"] == "resync_request":
                self.resyncs.append(message["payload"])
                self._envoyer(
                    ws,
                    "snapshot",
                    etat_public(self.tick),
                    tick=self.tick,
                    partie=True,
                )

    def _action(self, ws: ServerConnection, payload: dict[str, Any]) -> None:
        self.actions.append(payload)
        if self.muet_aux_poses:
            return
        corps: dict[str, Any] = {
            "action_id": payload["action_id"],
            "status": "rejected" if self.refus_poses else "accepted",
            "applied_tick": self.tick,
        }
        if self.refus_poses:
            corps["reason"] = self.refus_poses
        self._envoyer(ws, "action_result", corps, tick=self.tick, partie=True)
