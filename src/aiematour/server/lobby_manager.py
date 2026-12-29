"""Gestion métier des salons LAN (indépendante du transport)."""

from __future__ import annotations

import secrets
import threading
from collections.abc import Collection
from dataclasses import dataclass, field
from typing import Literal


class SalonErreur(ValueError):
    """Opération de salon impossible ou non autorisée."""


@dataclass
class Participant:
    joueur_id: str
    pseudo: str
    pret: bool = False
    camp: Literal["A", "B"] = "A"
    compte: bool = False


@dataclass
class SalonInterne:
    salon_id: str
    mode: str
    difficulte: str | None
    proprietaire_id: str
    participants: list[Participant] = field(default_factory=list)
    statut: Literal["attente", "en_cours", "ferme"] = "attente"
    partie_id: str | None = None
    # Joueurs qui regardent, sans compter dans les participants.
    spectateurs: list[str] = field(default_factory=list)


# Code de salon à dicter ou à taper : sans caractères ambigus (0/O, 1/I/L).
ALPHABET_CODE_SALON = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"
LONGUEUR_CODE_SALON = 5


def nouveau_code_salon(existants: Collection[str]) -> str:
    """Code court, aléatoire, absent de ``existants`` (les salons actuels)."""
    while True:
        code = "".join(
            secrets.choice(ALPHABET_CODE_SALON) for _ in range(LONGUEUR_CODE_SALON)
        )
        if code not in existants:
            return code


class GestionnaireSalons:
    """Deux joueurs par salon, et des spectateurs pour les seuls duels."""

    def __init__(self, *, spectateurs_max: int = 8) -> None:
        self.spectateurs_max = spectateurs_max
        self._salon_regarde: dict[str, str] = {}
        self._salons: dict[str, SalonInterne] = {}
        self._salon_joueur: dict[str, str] = {}
        self._lock = threading.RLock()

    def creer(
        self,
        joueur_id: str,
        pseudo: str,
        mode: str,
        difficulte: str | None = None,
        *,
        compte: bool = False,
    ) -> SalonInterne:
        if mode not in {"solo", "duel"}:
            raise SalonErreur("mode_invalide")
        with self._lock:
            if self._occupe(joueur_id):
                raise SalonErreur("deja_dans_un_salon")
            salon = SalonInterne(
                nouveau_code_salon(self._salons),
                mode,
                difficulte,
                joueur_id,
                [Participant(joueur_id, pseudo, camp="A", compte=compte)],
            )
            self._salons[salon.salon_id] = salon
            self._salon_joueur[joueur_id] = salon.salon_id
            return salon

    def lister(self, *, avec_regardables: bool = False) -> list[SalonInterne]:
        """Salons à rejoindre et, sur demande, duels complets à regarder."""
        with self._lock:
            return [
                s
                for s in self._salons.values()
                if (s.statut == "attente" and len(s.participants) < 2)
                or (
                    avec_regardables
                    and s.statut != "ferme"
                    and s.mode == "duel"
                    and len(s.participants) == 2
                )
            ]

    def _occupe(self, joueur_id: str) -> bool:
        return joueur_id in self._salon_joueur or joueur_id in self._salon_regarde

    def regarder(self, joueur_id: str, salon_id: str) -> SalonInterne:
        with self._lock:
            salon = self.obtenir(salon_id)
            if self._occupe(joueur_id):
                raise SalonErreur("deja_dans_un_salon")
            if salon.mode == "solo":
                raise SalonErreur("salon_solo_prive")
            if len(salon.spectateurs) >= self.spectateurs_max:
                raise SalonErreur("spectateurs_complet")
            salon.spectateurs.append(joueur_id)
            self._salon_regarde[joueur_id] = salon_id
            return salon

    def salon_regarde(self, joueur_id: str) -> SalonInterne | None:
        with self._lock:
            salon_id = self._salon_regarde.get(joueur_id)
            return self._salons.get(salon_id) if salon_id else None

    def obtenir(self, salon_id: str) -> SalonInterne:
        with self._lock:
            salon = self._salons.get(salon_id)
            if salon is None or salon.statut == "ferme":
                raise SalonErreur("salon_introuvable")
            return salon

    def rejoindre(
        self, joueur_id: str, pseudo: str, salon_id: str, *, compte: bool = False
    ) -> SalonInterne:
        with self._lock:
            salon = self.obtenir(salon_id)
            if self._occupe(joueur_id):
                raise SalonErreur("deja_dans_un_salon")
            if salon.statut != "attente" or len(salon.participants) >= 2:
                raise SalonErreur("salon_complet")
            if salon.mode == "solo":
                raise SalonErreur("salon_solo_prive")
            # Camp resté libre : si le créateur est parti, le nouveau venu prend le A.
            camp: Literal["A", "B"] = (
                "B" if any(p.camp == "A" for p in salon.participants) else "A"
            )
            salon.participants.append(
                Participant(joueur_id, pseudo, camp=camp, compte=compte)
            )
            self._salon_joueur[joueur_id] = salon_id
            return salon

    def definir_pret(self, joueur_id: str) -> SalonInterne:
        with self._lock:
            salon_id = self._salon_joueur.get(joueur_id)
            if salon_id is None:
                raise SalonErreur("pas_dans_un_salon")
            salon = self.obtenir(salon_id)
            if salon.statut != "attente":
                raise SalonErreur("salon_non_disponible")
            participant = next(
                p for p in salon.participants if p.joueur_id == joueur_id
            )
            participant.pret = True
            return salon

    def annuler_pret(self, joueur_id: str) -> SalonInterne | None:
        """Retire l'état « prêt » d'un joueur (ex. après une déconnexion).

        Tolérant : sans effet, et sans erreur, si le joueur n'est dans aucun
        salon ou si le salon n'est plus en attente. Renvoie le salon concerné,
        ou ``None`` si rien n'a été modifié.
        """
        with self._lock:
            salon_id = self._salon_joueur.get(joueur_id)
            salon = self._salons.get(salon_id) if salon_id else None
            if salon is None or salon.statut != "attente":
                return None
            participant = next(
                (p for p in salon.participants if p.joueur_id == joueur_id), None
            )
            if participant is None or not participant.pret:
                return None
            participant.pret = False
            return salon

    @staticmethod
    def peut_demarrer(salon: SalonInterne) -> bool:
        """Vrai si le salon, en attente, a tout ce qu'il faut pour lancer sa partie.

        Un salon solo démarre dès que son joueur est prêt ; un duel, quand ses
        deux joueurs le sont.
        """
        if salon.statut != "attente":
            return False
        attendus = 1 if salon.mode == "solo" else 2
        return len(salon.participants) == attendus and all(
            p.pret for p in salon.participants
        )

    def demarrer(self, salon_id: str, partie_id: str) -> SalonInterne:
        """Fait passer le salon à ``en_cours`` en le liant à sa partie."""
        with self._lock:
            salon = self.obtenir(salon_id)
            if not self.peut_demarrer(salon):
                raise SalonErreur("salon_non_pret")
            salon.statut = "en_cours"
            salon.partie_id = partie_id
            return salon

    def conclure(self, salon_id: str) -> SalonInterne:
        """Fin de partie : le salon (duel ou solo) est conservé et repasse en attente.

        Les participants restent au salon et se déclarent prêts de nouveau pour
        rejouer (``reouvrir``). Le salon ne se ferme que lorsque son joueur le
        quitte (``quitter``).
        """
        with self._lock:
            return self.reouvrir(salon_id)

    def reouvrir(self, salon_id: str) -> SalonInterne:
        """Ramène un salon dont la partie vient de finir à l'attente.

        Les participants restent dans le salon, la partie est oubliée et chacun
        doit se déclarer prêt de nouveau pour en lancer une autre. Tolérant :
        sans effet sur un salon qui n'est pas en cours (déjà rouvert, fermé).
        """
        with self._lock:
            salon = self._salons[salon_id]
            if salon.statut != "en_cours":
                return salon
            salon.statut = "attente"
            salon.partie_id = None
            for participant in salon.participants:
                participant.pret = False
            return salon

    def terminer(self, salon_id: str) -> SalonInterne:
        """Ferme le salon d'une partie finie : ses joueurs sont libérés.

        Tolérant : sans effet sur un salon déjà fermé. Les participants restent
        listés dans le salon (état final), mais ne lui sont plus rattachés et
        peuvent en créer ou en rejoindre un autre.
        """
        with self._lock:
            salon = self._salons[salon_id]
            for participant in salon.participants:
                if self._salon_joueur.get(participant.joueur_id) == salon_id:
                    del self._salon_joueur[participant.joueur_id]
            salon.statut = "ferme"
            self._liberer_spectateurs(salon)
            return salon

    def _liberer_spectateurs(self, salon: SalonInterne) -> None:
        """Salon fermé : la liste reste, pour les prévenir, mais ils sont libres."""
        for joueur_id in salon.spectateurs:
            self._salon_regarde.pop(joueur_id, None)

    def quitter(self, joueur_id: str) -> SalonInterne | None:
        with self._lock:
            regarde = self._salon_regarde.pop(joueur_id, None)
            if regarde is not None:
                salon = self._salons[regarde]
                salon.spectateurs.remove(joueur_id)
                return salon
            salon_id = self._salon_joueur.pop(joueur_id, None)
            if salon_id is None:
                return None
            salon = self._salons[salon_id]
            salon.participants = [
                p for p in salon.participants if p.joueur_id != joueur_id
            ]
            if not salon.participants:
                salon.statut = "ferme"
                self._liberer_spectateurs(salon)
            elif salon.statut == "attente":
                salon.proprietaire_id = salon.participants[0].joueur_id
                salon.participants[0].pret = False
            return salon

    def salon_du_joueur(self, joueur_id: str) -> SalonInterne | None:
        with self._lock:
            salon_id = self._salon_joueur.get(joueur_id)
            return self._salons.get(salon_id) if salon_id else None

    @staticmethod
    def public(salon: SalonInterne) -> dict:
        return {
            "salon_id": salon.salon_id,
            "mode": salon.mode,
            "statut": salon.statut,
            "participants": [
                {
                    "pseudo": p.pseudo,
                    "pret": p.pret,
                    "camp": p.camp,
                    "joueur_id": p.joueur_id,
                    "compte": p.compte,
                }
                for p in salon.participants
            ],
            "capacite_max": 2,
            "difficulte": salon.difficulte,
            "spectateurs": len(salon.spectateurs),
        }
