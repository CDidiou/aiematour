"""Gestionnaire de parties indépendantes.

Couche d'hébergement au-dessus du moteur (`Partie`). Aucune dépendance à
Pygame, Flask ou Socket.IO : le backend web s'appuie sur ce module pour
créer, retrouver, faire avancer et sécuriser l'accès aux parties.
"""

from __future__ import annotations

import secrets
import threading
import time
import uuid
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, Optional

from aiematour.commun.camp import Camp
from aiematour.server.moteur.regles import (
    NIVEAUX,
    Partie,
    REGLES_NORMAL,
    Regles,
    ResultatAction,
)
from aiematour.server.serializer import serialiser_partie


def _nouveau_id() -> str:
    return uuid.uuid4().hex


def _nouveau_token() -> str:
    return secrets.token_urlsafe(32)


@dataclass
class SessionPartie:
    """Métadonnées d'hébergement autour d'une instance de `Partie`."""

    partie_id: str
    owner_token: str
    partie: Partie
    difficulte: str
    camp: Camp = Camp.A
    seq: int = 0
    connecte: bool = True
    cree_a: float = field(default_factory=time.monotonic)
    derniere_activite: float = field(default_factory=time.monotonic)
    _actions_vues: Dict[str, ResultatAction] = field(default_factory=dict)
    _actions_ordre: list[str] = field(default_factory=list)
    # Verrou propre à la partie : la boucle de simulation et les handlers
    # réseau s'exécutent dans des threads différents. Tout accès à `partie`
    # (avancer, poser, recommencer, sérialisation) doit le prendre. Réentrant
    # pour permettre les appels imbriqués ; jamais pris avant le verrou du
    # gestionnaire (ordre : gestionnaire, puis session — ou l'un des deux seul).
    verrou: threading.RLock = field(
        default_factory=threading.RLock, repr=False, compare=False
    )

    def toucher(self, maintenant: Optional[float] = None) -> None:
        self.derniere_activite = (
            maintenant if maintenant is not None else time.monotonic()
        )

    def prochaine_seq(self) -> int:
        self.seq += 1
        return self.seq

    def memoriser_action(
        self, client_action_id: str, resultat: ResultatAction, limite: int = 64
    ) -> None:
        if client_action_id in self._actions_vues:
            return
        self._actions_vues[client_action_id] = resultat
        self._actions_ordre.append(client_action_id)
        while len(self._actions_ordre) > limite:
            ancien = self._actions_ordre.pop(0)
            self._actions_vues.pop(ancien, None)

    def action_connue(self, client_action_id: str) -> Optional[ResultatAction]:
        return self._actions_vues.get(client_action_id)


class AccesRefuse(Exception):
    """Le jeton ou l'identifiant ne correspond pas à la partie."""


class PartieInconnue(Exception):
    """Aucune partie enregistrée sous cet identifiant."""


class GestionnaireParties:
    """Registre en mémoire de parties solo indépendantes.

    Chaque partie possède :
    - un ``partie_id`` non devinable ;
    - un ``owner_token`` secret (ne doit pas être diffusé dans les états) ;
    - un compteur ``seq`` pour ordonner les snapshots émis ;
    - un historique court des ``client_action_id`` pour l'idempotence.
    """

    def __init__(
        self,
        *,
        ttl_abandon_secondes: float = 300.0,
        pause_sans_connexion_secondes: float = 10.0,
        horloge: Optional[Callable[[], float]] = None,
    ):
        self._parties: Dict[str, SessionPartie] = {}
        self._verrou = threading.RLock()
        self.ttl_abandon_secondes = ttl_abandon_secondes
        self.pause_sans_connexion_secondes = pause_sans_connexion_secondes
        self._horloge = horloge or time.monotonic

    # ------------------------------------------------------------------
    # Création / destruction
    # ------------------------------------------------------------------

    def creer(
        self,
        difficulte: str = "normal",
        *,
        regles: Optional[Regles] = None,
        seed: Optional[int] = None,
    ) -> SessionPartie:
        """Crée une partie isolée et renvoie sa session (avec owner_token).

        ``regles`` permet au client desktop de transmettre un profil spécial
        (notamment le mode triche) sans contourner le gestionnaire.

        ``seed`` rend le comportement aléatoire du bot reproductible ; sans
        elle, chaque partie reçoit sa propre graine aléatoire (``partie.seed``).
        """
        regles = regles or NIVEAUX.get(difficulte, REGLES_NORMAL)
        maintenant = self._horloge()
        session = SessionPartie(
            partie_id=_nouveau_id(),
            owner_token=_nouveau_token(),
            partie=Partie(regles=regles, seed=seed),
            difficulte=(
                difficulte
                if difficulte in NIVEAUX
                else "cheat"
                if regles is not None and regles is not REGLES_NORMAL
                else "normal"
            ),
            cree_a=maintenant,
            derniere_activite=maintenant,
        )
        with self._verrou:
            self._parties[session.partie_id] = session
        return session

    def detruire(self, partie_id: str) -> None:
        with self._verrou:
            self._parties.pop(partie_id, None)

    def recommencer(
        self, partie_id: str, owner_token: str, *, seed: Optional[int] = None
    ) -> SessionPartie:
        """Remplace la partie par une nouvelle instance, même id et token.

        Sans ``seed``, une nouvelle graine aléatoire est tirée : rejouer la
        même graine à chaque « Recommencer » donnerait toujours la même partie.
        """
        session = self._exiger(partie_id, owner_token)
        with session.verrou:
            session.partie = Partie(regles=session.partie.regles, seed=seed)
            session.seq = 0
            session._actions_vues.clear()
            session._actions_ordre.clear()
            session.toucher(self._horloge())
            session.connecte = True
        return session

    # ------------------------------------------------------------------
    # Accès contrôlé
    # ------------------------------------------------------------------

    def obtenir(self, partie_id: str) -> SessionPartie:
        with self._verrou:
            session = self._parties.get(partie_id)
        if session is None:
            raise PartieInconnue(partie_id)
        return session

    def autoriser(self, partie_id: str, owner_token: str) -> SessionPartie:
        return self._exiger(partie_id, owner_token)

    def _exiger(self, partie_id: str, owner_token: str) -> SessionPartie:
        session = self.obtenir(partie_id)
        if not secrets.compare_digest(session.owner_token, owner_token):
            raise AccesRefuse(partie_id)
        return session

    # ------------------------------------------------------------------
    # Connexion / activité
    # ------------------------------------------------------------------

    def marquer_connecte(
        self, partie_id: str, owner_token: str, connecte: bool = True
    ) -> SessionPartie:
        session = self._exiger(partie_id, owner_token)
        with session.verrou:
            session.connecte = connecte
            session.toucher(self._horloge())
        return session

    def nombre_parties(self) -> int:
        with self._verrou:
            return len(self._parties)

    # ------------------------------------------------------------------
    # Actions joueur
    # ------------------------------------------------------------------

    def poser(
        self,
        partie_id: str,
        owner_token: str,
        nom: str,
        x: float,
        y: float,
        *,
        client_action_id: Optional[str] = None,
    ) -> ResultatAction:
        """Valide et applique une pose ; idempotent si ``client_action_id`` est fourni."""
        session = self._exiger(partie_id, owner_token)
        # Le test d'idempotence, la validation, l'application et la mémorisation
        # forment une seule section critique : sans cela, deux envois simultanés
        # du même ``client_action_id`` pourraient poser deux personnages.
        with session.verrou:
            session.toucher(self._horloge())

            if client_action_id:
                connu = session.action_connue(client_action_id)
                if connu is not None:
                    return connu

            resultat = session.partie.poser_avec_resultat(session.camp, nom, x, y)

            if client_action_id:
                session.memoriser_action(client_action_id, resultat)

            return resultat

    # ------------------------------------------------------------------
    # Simulation
    # ------------------------------------------------------------------

    def doit_avancer(self, session: SessionPartie) -> bool:
        """La simulation progresse seulement si un propriétaire est présent
        ou si la pause sans connexion n'est pas encore écoulée.
        """
        if session.partie.etat != "en_cours":
            return False
        if session.connecte:
            return True
        inactif = self._horloge() - session.derniere_activite
        return inactif < self.pause_sans_connexion_secondes

    def avancer(self, partie_id: str) -> SessionPartie:
        """Fait avancer une partie d'un pas, si elle n'est pas en pause / terminée."""
        session = self.obtenir(partie_id)
        with session.verrou:
            if self.doit_avancer(session):
                session.partie.avancer()
        return session

    def avancer_toutes(self) -> None:
        """Tick global : avance d'un pas chaque partie éligible."""
        with self._verrou:
            ids = list(self._parties.keys())
        for partie_id in ids:
            self.avancer(partie_id)

    # ------------------------------------------------------------------
    # Snapshots et séquence
    # ------------------------------------------------------------------

    def snapshot(self, partie_id: str, owner_token: str) -> Dict[str, Any]:
        """État sérialisable + numéro de séquence (incrémenté à chaque émission)."""
        session = self._exiger(partie_id, owner_token)
        with session.verrou:
            session.toucher(self._horloge())
            seq = session.prochaine_seq()
            return serialiser_partie(session, seq)

    # ------------------------------------------------------------------
    # Nettoyage
    # ------------------------------------------------------------------

    def purger_abandonnees(self) -> int:
        """Détruit les parties sans activité depuis ``ttl_abandon_secondes``."""
        maintenant = self._horloge()
        a_supprimer = []
        with self._verrou:
            for partie_id, session in self._parties.items():
                if maintenant - session.derniere_activite >= self.ttl_abandon_secondes:
                    a_supprimer.append(partie_id)
            for partie_id in a_supprimer:
                self._parties.pop(partie_id, None)
        return len(a_supprimer)
