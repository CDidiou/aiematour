"""Gestionnaire de parties indépendantes.

Couche d'hébergement au-dessus du moteur (`Partie`). Aucune dépendance à
Pygame ni à un transport réseau : le client local (solo) et le serveur
WebSocket s'appuient sur ce module pour créer, retrouver, faire avancer et
sécuriser l'accès aux parties.
"""

from __future__ import annotations

import secrets
import threading
import time
import uuid
from collections import deque
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

from aiematour.commun.camp import Camp
from aiematour.server.moteur.regles import (
    NIVEAUX,
    REGLES_CHEAT,
    REGLES_NORMAL,
    Partie,
    Regles,
    ResultatAction,
)
from aiematour.server.serializer import serialiser_snapshot


def _nouveau_id() -> str:
    return uuid.uuid4().hex


def _nouveau_token() -> str:
    return secrets.token_urlsafe(32)


@dataclass(frozen=True)
class ActionPose:  # action: Poser. Plus tard: abandonner, changer_controleur, ...
    """Intention de poser un personnage."""

    nom: str
    x: float
    y: float
    client_action_id: str | None = None


@dataclass
class SessionPartie:
    """Métadonnées d'hébergement autour d'une instance de `Partie`."""

    partie_id: str
    owner_token: str
    partie: Partie
    difficulte: str
    camp: Camp = Camp.A
    connecte: bool = True
    # Partie « triche » : autorise les commandes privilégiées (ex. pause) et
    # rend la session non classée. Fixé à la création, jamais modifié ensuite.
    cheat_mode: bool = False
    cree_a: float = field(default_factory=time.monotonic)
    derniere_activite: float = field(default_factory=time.monotonic)
    _actions_vues: dict[str, ResultatAction] = field(default_factory=dict)
    _actions_ordre: list[str] = field(default_factory=list)
    en_pause: bool = False
    # Verrou propre à la partie : la boucle de simulation et les handlers
    # réseau s'exécutent dans des threads différents. Tout accès à `partie`
    # (avancer, poser, recommencer, sérialisation) doit le prendre. Réentrant
    # pour permettre les appels imbriqués ; jamais pris avant le verrou du
    # gestionnaire (ordre : gestionnaire, puis session — ou l'un des deux seul).
    verrou: threading.RLock = field(
        default_factory=threading.RLock, repr=False, compare=False
    )

    tick: int = 0
    file_actions: deque[ActionPose] = field(default_factory=deque)
    _actions_en_attente: set[str] = field(default_factory=set)

    def toucher(self, maintenant: float | None = None) -> None:
        self.derniere_activite = (
            maintenant if maintenant is not None else time.monotonic()
        )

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

    def action_connue(self, client_action_id: str) -> ResultatAction | None:
        return self._actions_vues.get(client_action_id)


class AccesRefuse(Exception):
    """Le jeton ou l'identifiant ne correspond pas à la partie."""


class PartieInconnue(Exception):
    """Aucune partie enregistrée sous cet identifiant."""


class PrivilegeRefuse(Exception):
    """Commande privilégiée refusée : la partie n'est pas en mode triche."""


class GestionnaireParties:
    """Registre en mémoire de parties solo indépendantes.

    Chaque partie possède :
    - un ``partie_id`` non devinable ;
    - un ``owner_token`` secret (ne doit pas être diffusé dans les états) ;
    - un compteur ``tick`` propre à la simulation ;
    - un historique court des identifiants d'action pour l'idempotence.

    Le compteur réseau ``seq`` n'appartient pas à une session de partie :
    il est fourni par la connexion destinataire lors de chaque émission.
    """

    def __init__(
        self,
        *,
        ttl_abandon_secondes: float = 300.0,  # Supprime une partie après une longue période d'inactivité.
        pause_sans_connexion_secondes: float = 10.0,  # Détermine combien de temps la simulation peut rester active après une déconnexion.
        horloge: Callable[[], float] | None = None,
    ):
        self._parties: dict[str, SessionPartie] = {}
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
        regles: Regles | None = None,
        seed: int | None = None,
        cheat_mode: bool | None = None,
    ) -> SessionPartie:
        """Crée une partie isolée et renvoie sa session (avec owner_token).

        ``regles`` permet au client desktop de transmettre un profil spécial
        (notamment le mode triche) sans contourner le gestionnaire.

        ``cheat_mode`` décide si les commandes privilégiées (pause) sont
        permises. Sans valeur explicite, il vaut vrai uniquement pour le
        profil ``REGLES_CHEAT`` : une partie aux règles de triche est donc
        toujours une partie de triche. C'est le créateur de la partie (ici le
        processus local, plus tard le serveur) qui le fixe, jamais un client
        distant.

        ``seed`` rend le comportement aléatoire du bot reproductible ; sans
        elle, chaque partie reçoit sa propre graine aléatoire (``partie.seed``).
        """
        regles = regles or NIVEAUX.get(difficulte, REGLES_NORMAL)
        if cheat_mode is None:
            cheat_mode = regles is REGLES_CHEAT
        maintenant = self._horloge()
        session = SessionPartie(
            partie_id=_nouveau_id(),
            owner_token=_nouveau_token(),
            cheat_mode=cheat_mode,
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
        self, partie_id: str, owner_token: str, *, seed: int | None = None
    ) -> SessionPartie:
        """Remplace la partie par une nouvelle instance, même id et token.

        Sans ``seed``, une nouvelle graine aléatoire est tirée : rejouer la
        même graine à chaque « Recommencer » donnerait toujours la même partie.
        """
        session = self._exiger(partie_id, owner_token)
        with session.verrou:
            session.partie = Partie(regles=session.partie.regles, seed=seed)
            session.tick = 0
            session.file_actions.clear()
            session._actions_en_attente.clear()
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
        client_action_id: str | None = None,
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

    def definir_pause(
        self,
        partie_id: str,
        owner_token: str,
        pause_value: bool,
    ) -> None:
        """Met la simulation en pause ou la relance (commande de triche).

        L'autorisation est vérifiée ici, à chaque appel : le client ne décide
        jamais seul. Lève ``PrivilegeRefuse`` hors mode triche.
        """
        session = self._exiger(partie_id, owner_token)
        if not session.cheat_mode:
            raise PrivilegeRefuse(partie_id)
        with session.verrou:
            session.en_pause = pause_value
            session.toucher(self._horloge())

    # ------------------------------------------------------------------
    # Simulation
    # ------------------------------------------------------------------

    def doit_avancer(self, session: SessionPartie) -> bool:
        """La simulation progresse seulement si un propriétaire est présent
        ou si la pause sans connexion n'est pas encore écoulée.
        """
        if session.en_pause:
            return False
        if session.partie.etat != "en_cours":
            return False
        if session.connecte:
            return True

        inactif = self._horloge() - session.derniere_activite
        return inactif < self.pause_sans_connexion_secondes

    def avancer(self, partie_id: str) -> SessionPartie:
        """Exécute un tick complet pour une partie."""
        session = self.obtenir(partie_id)
        with session.verrou:
            if self.doit_avancer(session):
                self.appliquer_actions(session)
                session.partie.avancer()
                session.tick += 1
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

    def snapshot(
        self,
        partie_id: str,
        owner_token: str,
        *,
        seq: int,
        pour_camp: Camp | None = None,
    ) -> dict[str, Any]:
        """Construit un snapshot V1.0 pour une connexion destinataire.

        ``seq`` est attribué par la couche de connexion. Il est obligatoire :
        le gestionnaire de parties ne possède et ne calcule aucun compteur
        de séquence réseau. Le ``tick`` provient exclusivement de la session.
        """
        session = self._exiger(partie_id, owner_token)
        with session.verrou:
            session.toucher(self._horloge())
            return serialiser_snapshot(
                session,
                seq=seq,
                pour_camp=pour_camp,
            )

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

    # ------------------------------------------------------------------
    # File d'actions
    # ------------------------------------------------------------------
    def programmer_poser(
        self,
        partie_id: str,
        owner_token: str,
        nom: str,
        x: float,
        y: float,
        *,
        client_action_id: str | None = None,
    ) -> int:
        """Place une intention de pose dans la file.

        L'action sera exécutée au début du prochain tick.
        Retourne le tick auquel elle sera traitée.
        """
        session = self._exiger(partie_id, owner_token)

        with session.verrou:
            session.toucher(self._horloge())

            if client_action_id:
                # Action déjà exécutée.
                if session.action_connue(client_action_id):
                    return session.tick + 1

                # Action déjà en attente : ne pas la dupliquer.
                if client_action_id in session._actions_en_attente:
                    return session.tick + 1

                session._actions_en_attente.add(client_action_id)

            session.file_actions.append(
                ActionPose(
                    nom=nom,
                    x=x,
                    y=y,
                    client_action_id=client_action_id,
                )
            )

            return session.tick + 1

    def appliquer_actions(self, session: SessionPartie) -> None:
        """Vide la file et applique les actions dans leur ordre d'arrivée."""

        while session.file_actions:
            action = session.file_actions.popleft()

            if action.client_action_id:
                session._actions_en_attente.discard(action.client_action_id)

                connu = session.action_connue(action.client_action_id)
                if connu is not None:
                    continue

            resultat = session.partie.poser_avec_resultat(
                session.camp,
                action.nom,
                action.x,
                action.y,
            )

            if action.client_action_id:
                session.memoriser_action(
                    action.client_action_id,
                    resultat,
                )
