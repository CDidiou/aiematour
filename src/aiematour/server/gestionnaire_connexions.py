"""Gestion des connexions réseau et attribution du compteur ``seq`` par connexion.

Conformément au protocole V1.0 (docs/protocole/protocole_reseau.md §2.1 et §4.1,
docs/protocole/decisions_v2.0.md §2 et §6) :

- chaque connexion possède son propre compteur ``seq_sortant`` ;
- le premier message serveur porte ``seq = 1`` ;
- chaque message serveur suivant incrémente de 1 ;
- une reconnexion ouvre un nouveau flux (le compteur repart à 1) ;
- ``seq`` n'appartient ni à la session de partie ni au moteur ;
- seuls les messages serveur → client portent ``seq``.

Ce module ne connaît ni WebSocket concret ni règles de jeu. Il fournit
l'objet ``Connexion`` et le registre qui les suit, afin que la couche
d'émission puisse obtenir un ``seq`` frais avant chaque envoi.
"""

from __future__ import annotations

import secrets
import threading
import time
from dataclasses import dataclass, field
from enum import StrEnum

from aiematour.commun.json_types import JSONObject


class EtatConnexion(StrEnum):
    """États du cycle de vie d'une connexion (decisions_v2.0.md §3)."""

    EN_ATTENTE = "en_attente"  # WebSocket ouvert, en attente de hello
    PROTOCOLE_ACCEPTE = "protocole_accepte"  # welcome envoyé, en attente de connexion
    IDENTIFIEE = "identifiee"  # joueur associé après connecte
    FERMEE = "fermee"


def _generer_connexion_id() -> str:
    """Identifiant opaque et non devinable pour une connexion."""
    return secrets.token_urlsafe(16)


@dataclass
class Connexion:
    """Représente un canal de transport éphémère (WebSocket).

    Le compteur ``_seq_sortant`` est strictement local à cette instance.
    Il commence à 0 ; le premier appel à ``prochain_seq()`` renvoie 1.
    """

    connexion_id: str = field(default_factory=_generer_connexion_id)
    etat: EtatConnexion = EtatConnexion.EN_ATTENTE
    joueur_id: str | None = None
    creee_a: float = field(default_factory=time.monotonic)
    derniere_activite: float = field(default_factory=time.monotonic)

    # Compteur interne : 0 au départ → premier message = 1
    _seq_sortant: int = field(default=0, init=False, repr=False)
    _verrou: threading.Lock = field(
        default_factory=threading.Lock, init=False, repr=False
    )

    def prochain_seq(self) -> int:
        """Attribue et retourne le prochain ``seq`` pour un message serveur.

        Thread-safe. Incrémente le compteur de 1 à chaque appel.
        Le premier appel sur une connexion fraîche renvoie toujours 1.
        """
        with self._verrou:
            self._seq_sortant += 1
            return self._seq_sortant

    @property
    def dernier_seq_emis(self) -> int:
        """Dernière valeur de ``seq`` déjà attribuée (0 si aucun message émis)."""
        with self._verrou:
            return self._seq_sortant

    def toucher(self, maintenant: float | None = None) -> None:
        """Met à jour l'horodatage de dernière activité."""
        self.derniere_activite = (
            maintenant if maintenant is not None else time.monotonic()
        )

    def associer_joueur(self, joueur_id: str) -> None:
        """Lie la connexion à un joueur après un handshake réussi."""
        if self.etat == EtatConnexion.FERMEE:
            raise RuntimeError("Impossible d'associer un joueur à une connexion fermée")
        self.joueur_id = joueur_id
        self.etat = EtatConnexion.IDENTIFIEE

    def accepter_protocole(self) -> None:
        """Passe à PROTOCOLE_ACCEPTE après un hello valide."""
        if self.etat != EtatConnexion.EN_ATTENTE:
            raise RuntimeError(f"Transition invalide : {self.etat} → protocole_accepte")
        self.etat = EtatConnexion.PROTOCOLE_ACCEPTE

    def fermer(self) -> None:
        """Marque la connexion comme fermée. Le compteur n'est plus utilisable."""
        self.etat = EtatConnexion.FERMEE
        self.joueur_id = None


class GestionnaireConnexions:
    """Registre en mémoire des connexions actives.

    Responsabilités :
    - créer une connexion (nouveau flux ``seq``) ;
    - retrouver une connexion par identifiant ;
    - fournir le prochain ``seq`` pour une connexion donnée ;
    - retirer les connexions fermées.
    """

    def __init__(self) -> None:
        self._connexions: dict[str, Connexion] = {}
        self._verrou = threading.RLock()

    def creer(self) -> Connexion:
        """Crée une nouvelle connexion avec un compteur ``seq`` frais (repart à 1)."""
        connexion = Connexion()
        with self._verrou:
            self._connexions[connexion.connexion_id] = connexion
        return connexion

    def obtenir(self, connexion_id: str) -> Connexion | None:
        """Retourne la connexion si elle existe encore, sinon ``None``."""
        with self._verrou:
            return self._connexions.get(connexion_id)

    def exiger(self, connexion_id: str) -> Connexion:
        """Retourne la connexion ou lève ``KeyError``."""
        connexion = self.obtenir(connexion_id)
        if connexion is None:
            raise KeyError(f"Connexion inconnue : {connexion_id}")
        return connexion

    def prochain_seq(self, connexion_id: str) -> int:
        """Raccourci : attribue le prochain ``seq`` pour la connexion indiquée.

        Lève ``KeyError`` si la connexion n'existe pas.
        Lève ``RuntimeError`` si la connexion est déjà fermée.
        """
        connexion = self.exiger(connexion_id)
        if connexion.etat == EtatConnexion.FERMEE:
            raise RuntimeError(
                f"Impossible d'attribuer un seq sur une connexion fermée : {connexion_id}"
            )
        return connexion.prochain_seq()

    def fermer(self, connexion_id: str) -> None:
        """Ferme et retire la connexion du registre."""
        with self._verrou:
            connexion = self._connexions.pop(connexion_id, None)
            if connexion is not None:
                connexion.fermer()

    def lister(self) -> list[Connexion]:
        """Liste des connexions encore présentes (copie)."""
        with self._verrou:
            return list(self._connexions.values())

    def compter(self) -> int:
        """Nombre de connexions actives."""
        with self._verrou:
            return len(self._connexions)


def preparer_enveloppe_serveur(
    type_message: str,
    payload: JSONObject,
    *,
    connexion: Connexion,
    partie_id: str | None = None,
    tick: int | None = None,
    version_protocole: str = "1.0",
) -> JSONObject:
    """Construit une enveloppe serveur V1.0 en attribuant le ``seq`` de la connexion.

    C'est le point d'entrée recommandé pour toute émission serveur :
    le ``seq`` est obtenu atomiquement juste avant la construction du message.
    """
    seq = connexion.prochain_seq()
    message: JSONObject = {
        "version_protocole": version_protocole,
        "type": type_message,
        "seq": seq,
        "payload": payload,
    }
    if partie_id is not None:
        message["partie_id"] = partie_id
    if tick is not None:
        message["tick"] = tick
    return message
