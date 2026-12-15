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
from typing import Any, Literal

from aiematour.commun.camp import Camp
from aiematour.server.moteur.rules import (
    NIVEAUX,
    REGLES_CHEAT,
    REGLES_DUEL,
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
    """Intention de poser un personnage, pour le camp de son auteur."""

    nom: str
    x: float
    y: float
    client_action_id: str | None = None
    camp: Camp = Camp.A
    # ``None`` : le propriétaire de la session (mode solo).
    joueur_id: str | None = None


@dataclass(frozen=True)
class ReponseAction:
    """Réponse du gestionnaire à une pose demandée par un joueur.

    ``applied_tick`` est le tick auquel la pose prend effet (le prochain pas
    de simulation) ; il vaut ``None`` pour un refus. ``rejouee`` signale que la
    réponse est le résultat mémorisé d'une action déjà traitée. ``conflit``
    signale un ``client_action_id`` déjà utilisé avec un autre contenu : rien
    n'a été exécuté et ``resultat`` est alors celui de l'action d'origine.
    """

    resultat: ResultatAction
    applied_tick: int | None = None
    rejouee: bool = False
    conflit: bool = False


@dataclass
class ParticipantPartie:
    """Un joueur humain d'une partie : son camp, son jeton et sa présence.

    ``token`` est un secret interne au serveur, propre à ce participant : il
    autorise ses commandes et n'apparaît dans aucun état diffusé. Il n'a rien
    à voir avec le jeton de reprise réseau remis au client.
    """

    joueur_id: str
    camp: Camp
    token: str = field(default_factory=_nouveau_token, repr=False)
    connecte: bool = True
    # Instant (horloge du gestionnaire) de la déconnexion en cours ; ``None``
    # tant que le joueur est connecté. Posé une seule fois par déconnexion :
    # répéter « déconnecté » ne repousse jamais l'échéance d'abandon.
    deconnecte_depuis: float | None = None


@dataclass
class SessionPartie:
    """Métadonnées d'hébergement autour d'une instance de `Partie`.

    Une session compte un participant en mode solo, deux en mode duel. Le
    premier participant en est le propriétaire : ``owner_token`` et ``camp``
    restent exposés pour le mode solo et le client local.
    """

    partie_id: str
    partie: Partie
    difficulte: str
    participants: list[ParticipantPartie]
    mode: Literal["solo", "duel"] = "solo"
    # Partie « triche » : autorise les commandes privilégiées (ex. pause) et
    # rend la session non classée. Fixé à la création, jamais modifié ensuite.
    cheat_mode: bool = False
    cree_a: float = field(default_factory=time.monotonic)
    derniere_activite: float = field(default_factory=time.monotonic)
    # Clé : (joueur_id, client_action_id). Deux joueurs peuvent donc employer le
    # même identifiant d'action sans collision.
    _actions_vues: dict[tuple[str, str], ResultatAction] = field(default_factory=dict)
    _actions_ordre: dict[str, deque[str]] = field(default_factory=dict)
    # Même clé : (empreinte du contenu, tick d'application) des actions posées
    # par ``poser_action``, pour détecter la réutilisation d'un identifiant.
    _actions_meta: dict[tuple[str, str], tuple[tuple[str, float, float], int]] = field(
        default_factory=dict
    )
    en_pause: bool = False
    # Code stable de fin anormale (ex. « abandon »), repris dans les snapshots.
    raison_fin: str | None = None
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
    _actions_en_attente: set[tuple[str, str]] = field(default_factory=set)

    @property
    def proprietaire(self) -> ParticipantPartie:
        return self.participants[0]

    @property
    def owner_token(self) -> str:
        return self.proprietaire.token

    @property
    def camp(self) -> Camp:
        return self.proprietaire.camp

    @property
    def connecte(self) -> bool:
        """Vrai si tous les joueurs humains sont connectés."""
        return all(p.connecte for p in self.participants)

    def participant(self, joueur_id: str) -> ParticipantPartie | None:
        for p in self.participants:
            if p.joueur_id == joueur_id:
                return p
        return None

    def toucher(self, maintenant: float | None = None) -> None:
        self.derniere_activite = (
            maintenant if maintenant is not None else time.monotonic()
        )

    def memoriser_action(
        self,
        client_action_id: str,
        resultat: ResultatAction,
        limite: int = 64,
        *,
        joueur_id: str | None = None,
        meta: tuple[tuple[str, float, float], int] | None = None,
    ) -> None:
        """Mémorise le résultat d'une action ; ``limite`` s'applique par joueur."""
        joueur_id = joueur_id or self.proprietaire.joueur_id
        cle = (joueur_id, client_action_id)
        if cle in self._actions_vues:
            return
        self._actions_vues[cle] = resultat
        if meta is not None:
            self._actions_meta[cle] = meta
        ordre = self._actions_ordre.setdefault(joueur_id, deque())
        ordre.append(client_action_id)
        while len(ordre) > limite:
            ancien = (joueur_id, ordre.popleft())
            self._actions_vues.pop(ancien, None)
            self._actions_meta.pop(ancien, None)

    def action_connue(
        self, client_action_id: str, joueur_id: str | None = None
    ) -> ResultatAction | None:
        joueur_id = joueur_id or self.proprietaire.joueur_id
        return self._actions_vues.get((joueur_id, client_action_id))


class AccesRefuse(Exception):
    """Le jeton ou l'identifiant ne correspond pas à la partie."""


class PartieInconnue(Exception):
    """Aucune partie enregistrée sous cet identifiant."""


class PrivilegeRefuse(Exception):
    """Commande privilégiée refusée : mode triche absent ou joueur non propriétaire."""


class ModeIncompatible(Exception):
    """Opération non prévue pour ce mode de partie (ex. recommencer un duel)."""


class GestionnaireParties:
    """Registre en mémoire de parties indépendantes (solo ou duel).

    Chaque partie possède :
    - un ``partie_id`` non devinable ;
    - un participant par joueur humain (camp, jeton secret, présence) ; le jeton
      ne doit jamais être diffusé dans les états ;
    - un compteur ``tick`` propre à la simulation ;
    - un historique court, par joueur, des identifiants d'action pour
      l'idempotence.

    Présence (docs/protocol/decisions.md §5 et §11.2) : dès qu'un joueur humain
    est déconnecté, la simulation de toute la partie est suspendue. Le joueur a
    ``delai_reconnexion_secondes`` pour revenir ; passé ce délai, il abandonne
    et son adversaire l'emporte. Le délai se mesure par joueur depuis l'instant
    de sa déconnexion ; ni heartbeat ni snapshot ne le prolonge.

    Le compteur réseau ``seq`` n'appartient pas à une session de partie :
    il est fourni par la connexion destinataire lors de chaque émission.
    """

    def __init__(
        self,
        *,
        ttl_abandon_secondes: float = 300.0,  # Supprime une partie après une longue période d'inactivité.
        delai_reconnexion_secondes: float = 60.0,  # Fenêtre de reprise d'un joueur déconnecté.
        horloge: Callable[[], float] | None = None,
    ):
        self._parties: dict[str, SessionPartie] = {}
        self._verrou = threading.RLock()
        self.ttl_abandon_secondes = ttl_abandon_secondes
        self.delai_reconnexion_secondes = delai_reconnexion_secondes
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
        joueur_id: str | None = None,
    ) -> SessionPartie:
        """Crée une partie solo isolée et renvoie sa session (avec owner_token).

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

        ``joueur_id`` identifie le joueur humain (camp A) ; sans valeur, un
        identifiant est généré.
        """
        regles = regles or NIVEAUX.get(difficulte, REGLES_NORMAL)
        if cheat_mode is None:
            cheat_mode = regles is REGLES_CHEAT
        maintenant = self._horloge()
        session = SessionPartie(
            partie_id=_nouveau_id(),
            participants=[ParticipantPartie(joueur_id or _nouveau_id(), Camp.A)],
            mode="solo",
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

    def creer_duel(
        self,
        joueur_a: str,
        joueur_b: str,
        *,
        regles: Regles | None = None,
        seed: int | None = None,
    ) -> SessionPartie:
        """Crée un duel entre deux joueurs humains (aucune IA).

        ``joueur_a`` occupe le camp A et en est le propriétaire, ``joueur_b``
        le camp B. Chaque participant reçoit son propre jeton. Le mode triche
        est interdit dès que deux humains jouent (decisions.md §11.7).
        """
        if joueur_a == joueur_b:
            raise ValueError("Un duel oppose deux joueurs distincts.")
        regles = regles or REGLES_DUEL
        if regles is REGLES_CHEAT:
            raise ValueError("Le mode triche est interdit en duel.")
        maintenant = self._horloge()
        session = SessionPartie(
            partie_id=_nouveau_id(),
            participants=[
                ParticipantPartie(joueur_a, Camp.A),
                ParticipantPartie(joueur_b, Camp.B),
            ],
            mode="duel",
            cheat_mode=False,
            partie=Partie(regles=regles, seed=seed, camps_ia=()),
            difficulte="duel",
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

        Réservé au mode solo : un joueur ne peut pas relancer seul un duel.

        Sans ``seed``, une nouvelle graine aléatoire est tirée : rejouer la
        même graine à chaque « Recommencer » donnerait toujours la même partie.
        """
        session = self._exiger(partie_id, owner_token)
        if session.mode != "solo":
            raise ModeIncompatible(partie_id)
        with session.verrou:
            session.partie = Partie(
                regles=session.partie.regles,
                seed=seed,
                camps_ia=tuple(session.partie.ia),
            )
            session.tick = 0
            session.raison_fin = None
            session.file_actions.clear()
            session._actions_en_attente.clear()
            session._actions_vues.clear()
            session._actions_ordre.clear()
            session._actions_meta.clear()
            for participant in session.participants:
                participant.connecte = True
                participant.deconnecte_depuis = None
            session.toucher(self._horloge())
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

    def _exiger_participant(
        self, partie_id: str, token: str
    ) -> tuple[SessionPartie, ParticipantPartie]:
        """Retrouve le participant qui détient ``token`` (propriétaire ou non)."""
        session = self.obtenir(partie_id)
        trouve: ParticipantPartie | None = None
        # Pas de court-circuit : la durée ne dépend pas du rang du participant.
        for participant in session.participants:
            if secrets.compare_digest(participant.token, token):
                trouve = participant
        if trouve is None:
            raise AccesRefuse(partie_id)
        return session, trouve

    def _exiger(self, partie_id: str, owner_token: str) -> SessionPartie:
        return self._exiger_participant(partie_id, owner_token)[0]

    # ------------------------------------------------------------------
    # Présence / abandon
    # ------------------------------------------------------------------

    def marquer_connecte(
        self, partie_id: str, owner_token: str, connecte: bool = True
    ) -> SessionPartie:
        """Enregistre la présence du participant qui détient ``owner_token``.

        Une déconnexion suspend aussitôt la simulation de la partie. Répéter
        « déconnecté » ne repousse pas l'échéance d'abandon. Une reprise tardive
        (délai écoulé) ne ressuscite pas la partie : l'abandon est d'abord
        appliqué.
        """
        session, participant = self._exiger_participant(partie_id, owner_token)
        with session.verrou:
            self._changer_presence(session, participant, connecte)
        return session

    def _changer_presence(
        self, session: SessionPartie, participant: ParticipantPartie, connecte: bool
    ) -> None:
        """Cœur de ``marquer_connecte`` ; le verrou de la session doit être tenu."""
        maintenant = self._horloge()
        if connecte:
            self._appliquer_expiration(session, maintenant)
            if not participant.connecte:
                session.toucher(maintenant)
            participant.connecte = True
            participant.deconnecte_depuis = None
        elif participant.connecte:
            participant.connecte = False
            participant.deconnecte_depuis = maintenant
            session.toucher(maintenant)

    def reconnecter(
        self, partie_id: str, owner_token: str, *, seq: int
    ) -> dict[str, Any]:
        """Reprise d'un joueur : le marque présent et renvoie son snapshot complet.

        Les deux gestes forment une seule section critique : la simulation ne
        peut pas avancer entre l'instant où le joueur redevient présent et
        celui où l'état qu'on lui envoie est figé (decisions.md §11.2 : le
        snapshot complet précède la reprise). Une reprise tardive applique
        d'abord l'abandon : le snapshot décrit alors une partie terminée.
        """
        session, participant = self._exiger_participant(partie_id, owner_token)
        with session.verrou:
            self._changer_presence(session, participant, True)
            session.toucher(self._horloge())
            return serialiser_snapshot(session, seq=seq, pour_camp=participant.camp)

    def _appliquer_expiration(self, session: SessionPartie, maintenant: float) -> None:
        """Termine par abandon la partie dont un joueur n'est pas revenu à temps.

        Si plusieurs échéances sont dépassées, c'est le joueur déconnecté le
        premier qui abandonne. Le verrou de la session doit être tenu.
        """
        if session.partie.etat != "en_cours":
            return
        expires = [
            p
            for p in session.participants
            if p.deconnecte_depuis is not None
            and maintenant - p.deconnecte_depuis >= self.delai_reconnexion_secondes
        ]
        if not expires:
            return
        perdant = min(expires, key=lambda p: p.deconnecte_depuis or 0.0)
        session.partie.terminer_par_abandon(perdant.camp)
        session.raison_fin = "abandon"
        # La conservation (ttl_abandon_secondes) court depuis l'abandon.
        session.toucher(maintenant)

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
        """Valide et applique une pose ; idempotent si ``client_action_id`` est fourni.

        ``owner_token`` est le jeton du participant qui agit ; la pose est faite
        pour son camp. Refusée (``partie_suspendue``) tant qu'un joueur est
        déconnecté.
        """
        session, participant = self._exiger_participant(partie_id, owner_token)
        # Le test d'idempotence, la validation, l'application et la mémorisation
        # forment une seule section critique : sans cela, deux envois simultanés
        # du même ``client_action_id`` pourraient poser deux personnages.
        with session.verrou:
            session.toucher(self._horloge())

            if client_action_id:
                connu = session.action_connue(client_action_id, participant.joueur_id)
                if connu is not None:
                    return connu

            if not session.connecte:
                # Non mémorisé : le même identifiant pourra être renvoyé après la reprise.
                return ResultatAction(
                    False,
                    "partie_suspendue",
                    "La partie est suspendue : un joueur est déconnecté.",
                )

            resultat = session.partie.poser_avec_resultat(
                participant.camp, nom, x, y
            )

            if client_action_id:
                session.memoriser_action(
                    client_action_id, resultat, joueur_id=participant.joueur_id
                )

            return resultat

    def poser_action(
        self,
        partie_id: str,
        owner_token: str,
        nom: str,
        x: float,
        y: float,
        *,
        client_action_id: str,
    ) -> ReponseAction:
        """Pose demandée par un joueur, avec idempotence stricte.

        Comme ``poser``, mais renvoie le tick d'application et distingue :
        - la répétition fidèle d'une action (résultat d'origine renvoyé, rien
          n'est réexécuté) ;
        - la réutilisation d'un identifiant avec un autre contenu (``conflit`` :
          rien n'est exécuté, decisions.md §7).
        """
        session, participant = self._exiger_participant(partie_id, owner_token)
        empreinte = (nom, float(x), float(y))
        cle = (participant.joueur_id, client_action_id)
        with session.verrou:
            session.toucher(self._horloge())

            connu = session.action_connue(client_action_id, participant.joueur_id)
            if connu is not None:
                meta = session._actions_meta.get(cle)
                if meta is not None and meta[0] != empreinte:
                    return ReponseAction(connu, conflit=True)
                return ReponseAction(
                    connu, applied_tick=meta[1] if meta else None, rejouee=True
                )

            if not session.connecte:
                # Non mémorisé : le même identifiant pourra être renvoyé après la reprise.
                return ReponseAction(
                    ResultatAction(
                        False,
                        "partie_suspendue",
                        "La partie est suspendue : un joueur est déconnecté.",
                    )
                )

            resultat = session.partie.poser_avec_resultat(participant.camp, nom, x, y)
            tick = session.tick + 1  # pris en compte dès le prochain pas
            session.memoriser_action(
                client_action_id,
                resultat,
                joueur_id=participant.joueur_id,
                meta=(empreinte, tick) if resultat.acceptee else None,
            )
            return ReponseAction(resultat, applied_tick=tick if resultat.acceptee else None)

    def abandonner(self, partie_id: str, owner_token: str) -> SessionPartie:
        """Le joueur abandonne : son adversaire l'emporte (l'IA en solo).

        Sans effet si la partie est déjà terminée (l'abandon est idempotent).
        """
        session, participant = self._exiger_participant(partie_id, owner_token)
        with session.verrou:
            if session.partie.etat == "en_cours":
                session.partie.terminer_par_abandon(participant.camp)
                session.raison_fin = "abandon"
            session.toucher(self._horloge())
        return session

    def definir_pause(
        self,
        partie_id: str,
        owner_token: str,
        pause_value: bool,
    ) -> None:
        """Met la simulation en pause ou la relance (commande de triche).

        L'autorisation est vérifiée ici, à chaque appel : le client ne décide
        jamais seul. Lève ``PrivilegeRefuse`` hors mode triche, ou si le
        demandeur n'est pas le propriétaire de la partie.
        """
        session, participant = self._exiger_participant(partie_id, owner_token)
        if not session.cheat_mode or participant is not session.proprietaire:
            raise PrivilegeRefuse(partie_id)
        with session.verrou:
            session.en_pause = pause_value
            session.toucher(self._horloge())

    # ------------------------------------------------------------------
    # Simulation
    # ------------------------------------------------------------------

    def doit_avancer(self, session: SessionPartie) -> bool:
        """La simulation progresse seulement si la partie est en cours, non
        mise en pause (triche) et que tous les joueurs humains sont connectés.

        La suspension est immédiate : aucune temporisation après une
        déconnexion.
        """
        if session.en_pause:
            return False
        if session.partie.etat != "en_cours":
            return False
        return session.connecte

    def avancer(self, partie_id: str) -> SessionPartie:
        """Exécute un tick complet pour une partie.

        Applique d'abord l'abandon d'un joueur dont le délai de reprise est
        écoulé, même si la simulation est suspendue.
        """
        session = self.obtenir(partie_id)
        with session.verrou:
            self._appliquer_expiration(session, self._horloge())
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

        Le snapshot est établi du point de vue du participant qui détient
        ``owner_token`` ; demander le point de vue du camp adverse est refusé.
        """
        session, participant = self._exiger_participant(partie_id, owner_token)
        if pour_camp is not None and pour_camp is not participant.camp:
            raise AccesRefuse(partie_id)
        with session.verrou:
            session.toucher(self._horloge())
            return serialiser_snapshot(
                session,
                seq=seq,
                pour_camp=participant.camp,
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

        L'action sera exécutée au début du prochain tick, pour le camp du
        participant qui détient ``owner_token``. Pendant une suspension, elle
        reste en file et n'est traitée qu'à la reprise.
        Retourne le tick auquel elle sera traitée.
        """
        session, participant = self._exiger_participant(partie_id, owner_token)

        with session.verrou:
            session.toucher(self._horloge())

            if client_action_id:
                # Action déjà exécutée.
                if session.action_connue(client_action_id, participant.joueur_id):
                    return session.tick + 1

                # Action déjà en attente : ne pas la dupliquer.
                cle = (participant.joueur_id, client_action_id)
                if cle in session._actions_en_attente:
                    return session.tick + 1

                session._actions_en_attente.add(cle)

            session.file_actions.append(
                ActionPose(
                    nom=nom,
                    x=x,
                    y=y,
                    client_action_id=client_action_id,
                    camp=participant.camp,
                    joueur_id=participant.joueur_id,
                )
            )

            return session.tick + 1

    def appliquer_actions(self, session: SessionPartie) -> None:
        """Vide la file et applique les actions dans leur ordre d'arrivée."""

        while session.file_actions:
            action = session.file_actions.popleft()
            joueur_id = action.joueur_id or session.proprietaire.joueur_id

            if action.client_action_id:
                session._actions_en_attente.discard((joueur_id, action.client_action_id))

                connu = session.action_connue(action.client_action_id, joueur_id)
                if connu is not None:
                    continue

            resultat = session.partie.poser_avec_resultat(
                action.camp,
                action.nom,
                action.x,
                action.y,
            )

            if action.client_action_id:
                session.memoriser_action(
                    action.client_action_id,
                    resultat,
                    joueur_id=joueur_id,
                )
