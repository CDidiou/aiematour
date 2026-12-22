"""Doubles de test d'une ``SessionDuel`` : fausse liaison, fausse partie.

Rien ne touche le réseau ni un processus : le test écrit le scénario message par
message et lit ce que la session a envoyé.
"""

from __future__ import annotations

from typing import Any

from aiematour.client.game_client import EtatConnexion, StatutConnexion
from aiematour.client.link import (
    Evenement,
    LiaisonReprise,
    MessageRecu,
    ParametresLiaison,
)
from aiematour.client.session_duel import Phase, SessionDuel
from tests.support.client.fake_game import vue_minimale

HOTE = "joueur-hote"
INVITE = "joueur-invite"
SALON_ID = "salon-1"
PARTIE_ID = "partie-1"


def message(type_message: str, payload: dict[str, Any] | None = None, **env: Any):
    return {
        "version_protocole": "1.0",
        "type": type_message,
        "payload": payload or {},
        "seq": 1,
        **env,
    }


def participant(pseudo: str, joueur_id: str, *, pret: bool = False, camp: str = "A"):
    return {"pseudo": pseudo, "pret": pret, "camp": camp, "joueur_id": joueur_id}


def salon(participants, statut: str = "attente", mode: str = "duel", salon_id=SALON_ID):
    return {
        "salon_id": salon_id,
        "mode": mode,
        "statut": statut,
        "participants": participants,
        "capacite_max": 2,
        "difficulte": None,
    }


def msg_salon(participants, statut: str = "attente", salon_id: str = SALON_ID):
    return message("salon", {"salon": salon(participants, statut, salon_id=salon_id)})


def msg_salons(*salons):
    return message("salons", {"salons": list(salons)})


def msg_connecte(joueur_id: str = HOTE):
    return message(
        "connecte",
        {"profil": {"pseudo": "x", "joueur_id": joueur_id}, "jeton_reprise": "jeton"},
    )


def msg_refus(code: str, type_demande: str | None):
    texte = {"code": code, "message": "refus"}
    if type_demande is not None:
        texte["type_demande"] = type_demande
    return message("refus", texte)


def msg_debut(partie_id: str = PARTIE_ID):
    return message("debut_partie", {"salon_id": SALON_ID}, partie_id=partie_id)


def msg_snapshot(tick: int = 1, partie_id: str = PARTIE_ID):
    return message("snapshot", {"etat": "en_cours"}, partie_id=partie_id, tick=tick)


def msg_fin(raison: str = "tours_detruites", partie_id: str = PARTIE_ID):
    return message(
        "partie_finished", {"vainqueur": "A", "raison": raison}, partie_id=partie_id
    )


class FausseLiaison:
    def __init__(self, parametres: ParametresLiaison, journal: list | None = None):
        self.parametres = parametres
        self.statut = StatutConnexion(EtatConnexion.CONNEXION, "Connexion…")
        self.envoyes: list[tuple[str, dict, dict]] = []
        self.fermee = False
        self._entree: list[Evenement] = []
        self._journal = journal if journal is not None else []

    # -- ce que la session utilise
    def envoyer(self, type_message, payload=None, **enveloppe) -> bool:
        if self.statut.etat is not EtatConnexion.CONNECTEE or self.fermee:
            return False
        self.envoyes.append((type_message, payload or {}, enveloppe))
        return True

    def recevoir(self) -> list[Evenement]:
        evenements, self._entree = self._entree, []
        return evenements

    def fermer(self) -> None:
        self.fermee = True
        self._journal.append("liaison fermée")
        self.statut = StatutConnexion(EtatConnexion.FERMEE)

    # -- ce que le test écrit
    def connecter(self, joueur_id: str = HOTE) -> None:
        self.statut = StatutConnexion(EtatConnexion.CONNECTEE)
        self._entree.append(MessageRecu(msg_connecte(joueur_id)))

    def recoit(self, *messages) -> None:
        self._entree.extend(MessageRecu(m) for m in messages)

    def reprise(self) -> None:
        self._entree.append(LiaisonReprise())

    def coupee(self) -> None:
        self.statut = StatutConnexion(EtatConnexion.RECONNEXION, "Connexion perdue…")

    def morte(self, texte: str, injoignable: bool = False) -> None:
        self.statut = StatutConnexion(EtatConnexion.FERMEE, texte, injoignable)

    def types_envoyes(self) -> list[str]:
        return [t for t, _, _ in self.envoyes]


class PartieEspion:
    """Une partie factice qui montre ce que la session lui a transmis."""

    def __init__(self, facette) -> None:
        self.facette = facette
        self.evenements: list[Evenement] = []
        self.fermee = False
        self.secondes_sans_snapshot = 0.0
        self.issue = "en_cours"

    def mettre_a_jour(self, ecoule: float) -> None:
        self.evenements.extend(self.facette.recevoir())

    def types_recus(self) -> list[str]:
        return [
            e.message["type"] for e in self.evenements if isinstance(e, MessageRecu)
        ]

    def vue(self):
        import dataclasses

        return dataclasses.replace(vue_minimale(), issue=self.issue)

    def poser(self, nom, x, y) -> None: ...

    def retirer_resultats(self) -> list:
        return []

    @property
    def connexion(self) -> StatutConnexion:
        return self.facette.statut

    def fermer(self) -> None:
        self.fermee = True


class Banc:
    """Une session de duel et ses doubles."""

    def __init__(self, session_factory) -> None:
        self.liaisons: list[FausseLiaison] = []
        self.parties: list[PartieEspion] = []
        self.journal: list[str] = []
        self.session: SessionDuel = session_factory(self)

    @property
    def liaison(self) -> FausseLiaison:
        return self.liaisons[-1]

    @property
    def partie(self) -> PartieEspion:
        return self.parties[-1]

    def fabrique_liaison(self, parametres):
        liaison = FausseLiaison(parametres, self.journal)
        self.liaisons.append(liaison)
        return liaison

    def fabrique_partie(self, facette):
        partie = PartieEspion(facette)
        self.parties.append(partie)
        return partie

    def avancer(self, secondes: float = 0.05, images: int = 1) -> None:
        for _ in range(images):
            self.session.mettre_a_jour(secondes)

    def jusqu_a(self, condition, delai: float = 3.0) -> None:
        """Fait tourner la session (les fils de démarrage ont besoin de temps réel)."""
        import time

        fin = time.monotonic() + delai
        while time.monotonic() < fin:
            self.session.mettre_a_jour(0.01)
            if condition():
                return
            time.sleep(0.005)
        raise AssertionError(f"condition non atteinte ; phase={self.session.phase}")


def banc_creer(**options) -> Banc:
    """Un joueur qui vient de choisir « créer un salon » (adresse du serveur saisie)."""

    def fabriquer(banc: Banc) -> SessionDuel:
        return SessionDuel.creer(
            "Alice",
            "192.168.1.20",
            8765,
            fabrique_liaison=banc.fabrique_liaison,
            fabrique_partie=banc.fabrique_partie,
            **options,
        )

    return Banc(fabriquer)


def banc_rejoindre(salon: str | None = SALON_ID, **options) -> Banc:
    """Un joueur qui vient de choisir « rejoindre » (avec ou sans code de salon)."""

    def fabriquer(banc: Banc) -> SessionDuel:
        return SessionDuel.rejoindre(
            "Bob",
            "192.168.1.20",
            8765,
            salon,
            fabrique_liaison=banc.fabrique_liaison,
            fabrique_partie=banc.fabrique_partie,
            **options,
        )

    return Banc(fabriquer)


def premier_au_salon() -> Banc:
    """Le créateur : le serveur a créé son salon, il y attend, seul."""
    banc = banc_creer()
    banc.liaison.connecter(HOTE)
    banc.avancer()
    assert banc.liaison.envoyes[-1] == ("creer_salon", {"mode": "duel"}, {})
    banc.liaison.recoit(msg_salon([participant("Alice", HOTE)]))
    banc.avancer()
    assert banc.session.phase is Phase.SALON
    return banc


def second_au_salon() -> Banc:
    """Le second joueur : il a rejoint le salon par son code, ils sont deux."""
    banc = banc_rejoindre()
    banc.liaison.connecter(INVITE)
    banc.avancer()
    assert banc.liaison.envoyes[-1] == ("rejoindre_salon", {"salon_id": SALON_ID}, {})
    banc.liaison.recoit(
        msg_salon([participant("Alice", HOTE), participant("Bob", INVITE, camp="B")])
    )
    banc.avancer()
    assert banc.session.phase is Phase.SALON
    return banc
