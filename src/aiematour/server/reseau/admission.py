"""Admission d'une connexion : handshake, règles des invités, places."""

from __future__ import annotations

import asyncio
import logging
from collections.abc import Callable, Iterable
from contextlib import suppress

from websockets.exceptions import ConnectionClosed

from aiematour.common.messages import VERSION_CONTRAT, VERSION_PROTOCOLE
from aiematour.common.protocol import decoder_json, decoder_message
from aiematour.server.protection import ControleAcces, origine
from aiematour.server.reseau.canal import CanalClient
from aiematour.version import VERSION_SERVEUR

logger = logging.getLogger(__name__)

# Temps laissé à un client refusé pour lire le motif et fermer lui-même.
DELAI_AVANT_FERMETURE_S = 1.0


class Admission:
    def __init__(
        self,
        *,
        acces: ControleAcces,
        connexions_max: int | None,
        triche_autorisee: Callable[[], bool],
        invites_acceptes: bool = True,
        connexions_invitees_max: int = 4,
    ) -> None:
        self.acces = acces
        self.connexions_max = connexions_max
        self._triche_autorisee = triche_autorisee
        self.invites_acceptes = invites_acceptes
        self.connexions_invitees_max = connexions_invitees_max
        # Connexions admises encore ouvertes (tenu par la boucle du serveur).
        self.joueurs_admis = 0

    async def handshake(self, canal: CanalClient) -> bool:
        """Attend le ``hello`` et répond ``welcome`` ; ``False`` si la connexion doit se terminer."""
        brut = await asyncio.wait_for(canal.ws.recv(), timeout=10)
        brut_dict = decoder_json(brut)
        if brut_dict.get("type") != "hello":
            await canal.envoyer(
                "error",
                {
                    "code": "hello_requis",
                    "message": "Le premier message doit être hello.",
                },
            )
            return False
        acceptee = brut_dict.get("version_protocole") == VERSION_PROTOCOLE
        if acceptee:
            decoder_message(brut, direction="client")  # ErreurProtocole sinon
            if not await self._admettre(canal):
                return False
        await canal.envoyer(
            "welcome",
            {
                "version_serveur": VERSION_SERVEUR,
                "version_acceptee": acceptee,
                "triche_autorisee": self._triche_autorisee(),
                "version_contrat": VERSION_CONTRAT,
            },
        )
        if not acceptee:
            await canal.ws.close(code=1002, reason="Version de protocole incompatible")
            return False
        return True

    async def _admettre(self, canal: CanalClient) -> bool:
        """Place disponible ; ``False`` : connexion fermée."""
        if (
            self.connexions_max is not None
            and self.joueurs_admis >= self.connexions_max
        ):
            await self.exclure(canal, "serveur_complet", "Le serveur est complet.")
            return False
        return True

    def noter_adresse(self, canal: CanalClient) -> bool:
        """Note l'adresse réelle du client ; ``True`` s'il passe par un relais."""
        requete = canal.ws.request
        canal.adresse, relaye = origine(
            str(canal.ws.remote_address[0]),
            [] if requete is None else requete.headers.get_all("X-Forwarded-For"),
        )
        return relaye

    def refus_invite(
        self,
        canal: CanalClient,
        code: str | None,
        adresses_invitees: Iterable[str],
    ) -> str | None:
        """Code du refus d'un nouvel invité, ``None`` s'il peut entrer.

        ``adresses_invitees`` : une adresse par invité connecté en ce moment.
        """
        relaye = self.noter_adresse(canal)
        if not self.invites_acceptes:
            return "invites_refuses"
        if not self.acces.autoriser(canal.adresse, relaye=relaye, code=code):
            logger.warning("Accès refusé à %s", canal.adresse)
            return "acces_refuse"
        # Après le code : qui ne l'a pas n'apprend rien sur les places occupées.
        presents = sum(1 for a in adresses_invitees if a == canal.adresse)
        if presents >= self.connexions_invitees_max:
            logger.warning("Trop de connexions invitées depuis %s", canal.adresse)
            return "trop_de_connexions_invitees"
        return None

    async def exclure(self, canal: CanalClient, code: str, message: str) -> None:
        await canal.envoyer("error", {"code": code, "message": message})

        async def jeter() -> None:
            # Ce que le client a encore envoyé est lu et jeté : sans cela, sa
            # trame de fermeture attendrait derrière, jusqu'au délai de fermeture.
            with suppress(ConnectionClosed):
                async for _ in canal.ws:
                    pass

        lecture = asyncio.create_task(jeter())
        # Le client ferme dès qu'il a lu le motif. Fermer aussitôt ferait arriver
        # les deux ensemble, et Godot abandonne alors le message reçu.
        await asyncio.wait({lecture}, timeout=DELAI_AVANT_FERMETURE_S)
        await canal.ws.close(code=1008, reason=code)
        await lecture
