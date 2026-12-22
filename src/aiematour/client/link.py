"""Liaison WebSocket du client avec un serveur de parties (fil dédié, jamais bloquante).

Une ``LiaisonServeur`` possède la connexion : elle ouvre la socket, fait le
handshake (``hello``/``welcome``, ``connexion``/``connecte``), lit les messages
du serveur et envoie ceux du client, le tout dans **un seul fil** qui est le
seul à toucher la socket. Le reste du client ne voit que deux files :

- ``envoyer()`` dépose un message sortant et rend la main tout de suite ;
- ``recevoir()`` rend les événements arrivés depuis le dernier appel.

Ce que la liaison garantit, pour que les couches au-dessus restent simples :

- **séquence** : les ``seq`` serveur sont suivis par connexion. Un message déjà
  traité (``seq`` inférieur ou égal au dernier) est jeté ; un trou est signalé
  par un événement ``RuptureSequence`` avant le message qui le révèle ;
- **reprise** : après une perte de liaison, elle se reconnecte avec le jeton de
  reprise (``decisions.md`` §5) jusqu'à ``delai_reprise`` secondes, puis
  signale un événement ``LiaisonReprise`` (le ``seq`` repart à 1) ;
- **fin définitive** : version refusée, jeton expiré, connexion remplacée ou
  délai dépassé mettent la liaison en ``FERMEE`` avec un message lisible ; elle
  ne se reconnecte pas ;
- **échec de la première connexion** : pas de nouvel essai, une erreur claire
  tout de suite (l'adresse saisie est sans doute fausse).

La liaison ne sait rien des salons ni de la partie : elle transporte.
"""

from __future__ import annotations

import logging
import queue
import threading
import time
from dataclasses import dataclass, field
from typing import Any

from websockets.exceptions import ConnectionClosed, WebSocketException
from websockets.sync.client import ClientConnection, connect

from aiematour.client.game_client import EtatConnexion, StatutConnexion
from aiematour.common.protocol import (
    ErreurProtocole,
    decoder_message,
    encoder_message,
)

log = logging.getLogger(__name__)

CODE_CONNEXION_REMPLACEE = 4001  # le serveur a donné la place à une autre connexion
CODE_PROTOCOLE = 1002

# Pas de lecture : borne le temps de réaction à l'envoi d'un message et à la fermeture.
_PAS_DE_LECTURE = 0.01


@dataclass(frozen=True, slots=True)
class ParametresLiaison:
    hote: str
    port: int
    pseudo: str
    version_client: str = "aiematour-client"
    # Fenêtre pendant laquelle le serveur garde la place du joueur (decisions.md §5).
    delai_reprise: float = 60.0
    # Délais entre deux tentatives de reprise ; le dernier se répète.
    delais_nouvel_essai: tuple[float, ...] = (0.25, 0.5, 1.0, 2.0)
    delai_ouverture: float = 5.0  # connexion TCP et handshake

    @property
    def adresse(self) -> str:
        return f"{self.hote}:{self.port}"


@dataclass(frozen=True, slots=True)
class MessageRecu:
    """Un message serveur, validé par le protocole, dans l'ordre d'arrivée."""

    message: dict[str, Any]


@dataclass(frozen=True, slots=True)
class RuptureSequence:
    """Des messages ont été perdus : ``attendu`` était le ``seq`` suivant, ``recu`` est arrivé."""

    attendu: int
    recu: int


@dataclass(frozen=True, slots=True)
class LiaisonReprise:
    """Nouvelle connexion établie après une perte : le ``seq`` serveur repart à 1."""


Evenement = MessageRecu | RuptureSequence | LiaisonReprise


class _Definitif(Exception):
    """Échec qui rend toute nouvelle tentative inutile."""


class _Transitoire(Exception):
    """Échec qui peut passer (réseau coupé, serveur qui redémarre)."""


@dataclass
class _Etat:
    statut: StatutConnexion = field(
        default_factory=lambda: StatutConnexion(
            EtatConnexion.CONNEXION, "Connexion au serveur…"
        )
    )
    jeton: str | None = None
    ouverte: bool = False  # handshake fait : on peut envoyer
    verrou: threading.Lock = field(default_factory=threading.Lock)


class LiaisonServeur:
    def __init__(
        self, parametres: ParametresLiaison, *, jeton_reprise: str | None = None
    ) -> None:
        self._p = parametres
        self._etat = _Etat(jeton=jeton_reprise)
        self._entree: queue.SimpleQueue[Evenement] = queue.SimpleQueue()
        self._sortie: queue.SimpleQueue[str] = queue.SimpleQueue()
        self._suivi = _Suivi()
        self._arret = threading.Event()
        self._fil = threading.Thread(
            target=self._travail, name="liaison-serveur", daemon=True
        )
        self._fil.start()

    # -- Interface non bloquante -----------------------------------------------

    @property
    def statut(self) -> StatutConnexion:
        with self._etat.verrou:
            return self._etat.statut

    @property
    def jeton_reprise(self) -> str | None:
        """Dernier jeton reçu : il permet de reprendre la session après un arrêt du client."""
        with self._etat.verrou:
            return self._etat.jeton

    def envoyer(
        self,
        type_message: str,
        payload: dict[str, Any] | None = None,
        **enveloppe: Any,
    ) -> bool:
        """Dépose un message client. ``False`` s'il n'est pas parti faute de liaison.

        Un message n'est jamais gardé pour plus tard : une pose envoyée après une
        reprise serait périmée. L'appelant décide de la renvoyer ou de la refuser.
        Lève ``ErreurProtocole`` si le message est invalide (erreur de programme).
        """
        texte = encoder_message(
            {
                "version_protocole": "1.0",
                "type": type_message,
                "payload": payload or {},
                **enveloppe,
            },
            direction="client",
        )
        with self._etat.verrou:
            if not self._etat.ouverte:
                return False
        self._sortie.put(texte)
        return True

    def recevoir(self) -> list[Evenement]:
        """Événements arrivés depuis le dernier appel, dans l'ordre. Ne bloque pas."""
        evenements: list[Evenement] = []
        while True:
            try:
                evenements.append(self._entree.get_nowait())
            except queue.Empty:
                return evenements

    def fermer(self) -> None:
        """Arrête la liaison et rend la main rapidement. Idempotent."""
        self._arret.set()
        if threading.current_thread() is not self._fil:
            self._fil.join(timeout=2.0)
        with self._etat.verrou:
            self._etat.ouverte = False
            if self._etat.statut.etat is not EtatConnexion.FERMEE:
                self._etat.statut = StatutConnexion(EtatConnexion.FERMEE)

    # -- Fil de la liaison ---------------------------------------------------------

    def _definir(self, etat: EtatConnexion, message: str | None = None) -> None:
        with self._etat.verrou:
            self._etat.statut = StatutConnexion(etat, message)

    def _travail(self) -> None:
        try:
            self._boucle()
        except Exception:  # un fil ne doit jamais mourir en silence
            log.exception("Erreur inattendue dans la liaison serveur")
            self._terminer("Erreur interne de la liaison réseau.")

    def _terminer(self, message: str | None, *, injoignable: bool = False) -> None:
        with self._etat.verrou:
            self._etat.ouverte = False
            if self._etat.statut.etat is not EtatConnexion.FERMEE or message:
                self._etat.statut = StatutConnexion(
                    EtatConnexion.FERMEE, message, injoignable
                )

    def _boucle(self) -> None:
        deja_connecte = self._etat.jeton is not None  # reprise demandée dès le départ
        perdu_depuis: float | None = None
        essai = 0
        while not self._arret.is_set():
            try:
                ws = self._ouvrir()
            except _Definitif as erreur:
                self._terminer(str(erreur))
                return
            except (_Transitoire, OSError, TimeoutError, WebSocketException) as erreur:
                log.info("Connexion impossible à %s : %s", self._p.adresse, erreur)
                if not deja_connecte:
                    self._terminer(
                        f"Impossible de joindre le serveur {self._p.adresse}.",
                        injoignable=True,
                    )
                    return
                perdu_depuis = perdu_depuis or time.monotonic()
                if time.monotonic() - perdu_depuis > self._p.delai_reprise:
                    self._terminer(
                        "Connexion perdue : le délai de reprise est dépassé."
                    )
                    return
                self._definir(
                    EtatConnexion.RECONNEXION, "Connexion perdue, nouvelle tentative…"
                )
                delais = self._p.delais_nouvel_essai
                self._arret.wait(delais[min(essai, len(delais) - 1)])
                essai += 1
                continue

            if deja_connecte:
                self._entree.put(LiaisonReprise())
            deja_connecte = True
            perdu_depuis = None
            essai = 0
            self._definir(EtatConnexion.CONNECTEE)
            with self._etat.verrou:
                self._etat.ouverte = True
            raison = self._servir(ws)
            with self._etat.verrou:
                self._etat.ouverte = False
            self._vider_sortie()  # rien ne part vers une connexion morte
            if raison is not None:  # arrêt demandé ou fin définitive
                if not self._arret.is_set():
                    self._terminer(raison)
                return
            perdu_depuis = time.monotonic()
            self._definir(
                EtatConnexion.RECONNEXION, "Connexion perdue, nouvelle tentative…"
            )

    def _vider_sortie(self) -> None:
        while True:
            try:
                self._sortie.get_nowait()
            except queue.Empty:
                return

    def _ouvrir(self) -> ClientConnection:
        """Connexion, ``hello`` puis ``connexion`` (nouvelle ou reprise)."""
        ws = connect(
            f"ws://{self._p.hote}:{self._p.port}",
            open_timeout=self._p.delai_ouverture,
            close_timeout=1.0,
            proxy=None,  # un jeu en réseau local ne passe pas par un proxy
            legacy=True,  # la socket vit dans ce fil, pas dans un bloc ``with``
        )
        try:
            self._envoyer_direct(
                ws, "hello", {"version_client": self._p.version_client}
            )
            suivi = _Suivi()
            welcome = self._attendre(ws, suivi, "welcome")
            if not welcome["payload"]["version_acceptee"]:
                raise _Definitif("Version du protocole incompatible avec le serveur.")
            with self._etat.verrou:
                jeton = self._etat.jeton
            payload: dict[str, Any] = {"pseudo": self._p.pseudo}
            if jeton:
                payload["jeton_reprise"] = jeton
            self._envoyer_direct(ws, "connexion", payload)
            reponse = self._attendre(ws, suivi, "connecte", "refus")
            if reponse["type"] == "refus":
                code = reponse["payload"]["code"]
                if code == "jeton_invalide":
                    raise _Definitif("Session expirée : la partie a été abandonnée.")
                raise _Definitif(reponse["payload"]["message"])
            with self._etat.verrou:
                self._etat.jeton = reponse["payload"]["jeton_reprise"]
            self._suivi = suivi
            return ws
        except BaseException:
            ws.close()
            raise

    def _attendre(
        self, ws: ClientConnection, suivi: _Suivi, *types: str
    ) -> dict[str, Any]:
        """Lit jusqu'à un message d'un de ces types ; chaque message lu est transmis."""
        fin = time.monotonic() + self._p.delai_ouverture
        while True:
            restant = fin - time.monotonic()
            if restant <= 0 or self._arret.is_set():
                raise _Transitoire("handshake interrompu ou trop long")
            try:
                brut = ws.recv(timeout=restant)
            except TimeoutError as erreur:
                raise _Transitoire("handshake trop long") from erreur
            except ConnectionClosed as erreur:
                raise self._cause_fermeture(erreur) from erreur
            message = self._decoder(brut)
            if message is None:
                continue
            self._transmettre(message, suivi)
            if message["type"] in types:
                return message

    def _cause_fermeture(self, erreur: ConnectionClosed) -> Exception:
        code = erreur.rcvd.code if erreur.rcvd is not None else None
        if code == CODE_CONNEXION_REMPLACEE:
            return _Definitif("Connexion remplacée par une autre session.")
        if code == CODE_PROTOCOLE:
            return _Definitif("Le serveur a refusé la connexion (protocole).")
        if code == 1008:
            return _Definitif("Session expirée : la partie a été abandonnée.")
        return _Transitoire(f"connexion fermée ({code})")

    def _servir(self, ws: ClientConnection) -> str | None:
        """Lit et envoie jusqu'à la fin de la connexion.

        Rend ``None`` si la perte est transitoire (on reprend), sinon le message
        de fin définitive ; en cas d'arrêt demandé, ferme proprement.
        """
        suivi = self._suivi
        try:
            while not self._arret.is_set():
                self._envoyer_en_attente(ws)
                try:
                    brut = ws.recv(timeout=_PAS_DE_LECTURE)
                except TimeoutError:
                    continue
                message = self._decoder(brut)
                if message is not None:
                    self._transmettre(message, suivi)
            # Ce qui était déjà déposé part avant la fermeture : un « quitter le
            # salon » suivi de ``fermer()`` doit arriver au serveur.
            self._envoyer_en_attente(ws)
            return "Liaison fermée."
        except ConnectionClosed as erreur:
            cause = self._cause_fermeture(erreur)
            return str(cause) if isinstance(cause, _Definitif) else None
        except OSError:
            return None  # socket morte : perte transitoire
        finally:
            try:
                ws.close()
            except Exception:  # fermeture au mieux : la socket est peut-être déjà morte
                log.debug("Fermeture de la socket", exc_info=True)

    def _envoyer_en_attente(self, ws: ClientConnection) -> None:
        while True:
            try:
                texte = self._sortie.get_nowait()
            except queue.Empty:
                return
            ws.send(texte)

    def _envoyer_direct(
        self, ws: ClientConnection, type_message: str, payload: dict[str, Any]
    ) -> None:
        ws.send(
            encoder_message(
                {"version_protocole": "1.0", "type": type_message, "payload": payload},
                direction="client",
            )
        )

    def _decoder(self, brut: str | bytes) -> dict[str, Any] | None:
        try:
            return decoder_message(brut, direction="serveur")
        except ErreurProtocole as erreur:
            log.warning("Message serveur invalide ignoré : %s", erreur)
            return None

    def _transmettre(self, message: dict[str, Any], suivi: _Suivi) -> None:
        verdict = suivi.examiner(message["seq"])
        if verdict is _Suivi.DOUBLON:
            return
        if isinstance(verdict, RuptureSequence):
            self._entree.put(verdict)
        self._entree.put(MessageRecu(message))


class _Suivi:
    """Suit le ``seq`` serveur d'une connexion (il repart à 1 à chaque connexion)."""

    DOUBLON = object()

    def __init__(self) -> None:
        self.dernier = 0

    def examiner(self, seq: int) -> object | RuptureSequence | None:
        if seq <= self.dernier:
            return self.DOUBLON
        rupture = (
            RuptureSequence(attendu=self.dernier + 1, recu=seq)
            if seq != self.dernier + 1
            else None
        )
        self.dernier = seq
        return rupture
