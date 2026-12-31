"""Identités des joueurs, qui survivent à leurs connexions."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from websockets.asyncio.server import ServerConnection

from aiematour.server.connection_manager import Connexion

if TYPE_CHECKING:
    from aiematour.server.reseau.canal import CanalClient


@dataclass
class Joueur:
    """Identité d'un joueur, qui survit à ses connexions pendant le délai de reprise.

    ``canal`` est la connexion *actuelle* du joueur ; il vaut ``None`` tant qu'il
    est déconnecté. ``expire_a`` (horloge du serveur) n'est défini que pendant
    une déconnexion : au-delà, le joueur est purgé et son jeton de reprise ne
    vaut plus rien.
    """

    joueur_id: str
    pseudo: str
    jeton: str
    compte: bool = False
    # Identifiant du compte (« sub » du ticket) ; ``None`` pour un invité.
    compte_id: str | None = None
    expire_a: float | None = None
    canal: CanalClient | None = None

    @property
    def websocket(self) -> ServerConnection | None:
        return self.canal.ws if self.canal is not None else None

    @property
    def connexion(self) -> Connexion | None:
        return self.canal.connexion if self.canal is not None else None


@dataclass
class RegistreJoueurs:
    """Joueurs connus et jetons de reprise valides (jeton → ``joueur_id``)."""

    joueurs: dict[str, Joueur] = field(default_factory=dict)
    jetons: dict[str, str] = field(default_factory=dict, repr=False)
