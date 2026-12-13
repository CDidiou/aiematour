"""Transport WebSocket asyncio et handshake V1.0."""
from __future__ import annotations

import asyncio
import json
import logging
import secrets
import time
import uuid
from dataclasses import dataclass
from typing import Any

from websockets.asyncio.server import ServerConnection, serve
from websockets.exceptions import ConnectionClosed

from aiematour.commun.messages import VERSION_PROTOCOLE, valider_message
from aiematour.commun.protocole import ErreurProtocole, decoder_json, decoder_message, encoder_message
from aiematour.server.gestionnaire_connexions import Connexion, GestionnaireConnexions, preparer_enveloppe_serveur
from aiematour.server.gestionnaire_salons import GestionnaireSalons, SalonErreur

logger = logging.getLogger(__name__)


@dataclass
class Joueur:
    joueur_id: str
    pseudo: str
    jeton: str
    expire_a: float | None = None
    websocket: ServerConnection | None = None


class ServeurWebSocket:
    """Serveur V1 de négociation, identification et opérations de salon."""

    def __init__(self, *, host: str = "0.0.0.0", port: int = 8765, triche_autorisee: bool = False, delai_reconnexion_s: int = 60, nom_serveur: str = "AieMaTour") -> None:
        self.host, self.port = host, port
        self.triche_autorisee = triche_autorisee
        self.delai_reconnexion_s = delai_reconnexion_s
        self.nom_serveur = nom_serveur
        self.connexions = GestionnaireConnexions()
        self.salons = GestionnaireSalons()
        self.joueurs: dict[str, Joueur] = {}
        self._jetons: dict[str, str] = {}
        self._server: Any = None

    async def demarrer(self) -> None:
        self._server = await serve(self._gerer_client, self.host, self.port, max_size=4096, ping_interval=20, ping_timeout=20)
        logger.info("Serveur %s à l'écoute sur %s:%s", self.nom_serveur, self.host, self.port)
        await self._server.serve_forever()

    async def fermer(self) -> None:
        if self._server is not None:
            self._server.close()
            await self._server.wait_closed()

    async def _envoyer(self, ws: ServerConnection, connexion: Connexion, type_message: str, payload: dict[str, Any], *, partie_id: str | None = None) -> None:
        message = preparer_enveloppe_serveur(type_message, payload, connexion=connexion, partie_id=partie_id)
        await ws.send(encoder_message(message, direction="serveur"))

    async def _gerer_client(self, ws: ServerConnection) -> None:
        connexion = self.connexions.creer()
        joueur: Joueur | None = None
        try:
            # Le premier message doit être hello.
            brut = await asyncio.wait_for(ws.recv(), timeout=10)
            brut_dict = decoder_json(brut)
            if brut_dict.get("type") != "hello":
                await self._envoyer(ws, connexion, "error", {"code": "hello_requis", "message": "Le premier message doit être hello."})
                return
            acceptee = brut_dict.get("version_protocole") == VERSION_PROTOCOLE
            if acceptee:
                message = decoder_message(brut, direction="client")
            await self._envoyer(ws, connexion, "welcome", {"version_serveur": "1.0.0", "version_acceptee": acceptee, "triche_autorisee": self.triche_autorisee})
            if not acceptee:
                await ws.close(code=1002, reason="Version de protocole incompatible")
                return

            async for brut in ws:
                try:
                    msg = decoder_message(brut, direction="client")
                except ErreurProtocole as exc:
                    await self._envoyer(ws, connexion, "error", {"code": "message_invalide", "message": str(exc)[:256]})
                    await ws.close(code=1002, reason="Message invalide")
                    break
                typ, payload = msg["type"], msg["payload"]
                if typ == "connexion":
                    if joueur is not None:
                        await self._refus(ws, connexion, typ, "deja_identifie", "Cette connexion est déjà identifiée.")
                        continue
                    token = payload.get("jeton_reprise")
                    if token:
                        jid = self._jetons.get(token)
                        candidat = self.joueurs.get(jid or "")
                        if candidat is None or (candidat.expire_a is not None and candidat.expire_a < time.monotonic()):
                            await self._refus(ws, connexion, typ, "jeton_invalide", "Jeton de reprise invalide ou expiré.")
                            await ws.close(code=1008, reason="Jeton invalide")
                            break
                        joueur = candidat
                        self._jetons.pop(token, None)
                        joueur.jeton = secrets.token_urlsafe(32)
                        joueur.expire_a = None
                    else:
                        jid = uuid.uuid4().hex
                        joueur = Joueur(jid, payload["pseudo"], secrets.token_urlsafe(32))
                        self.joueurs[jid] = joueur
                    joueur.websocket = ws
                    connexion.associer_joueur(joueur.joueur_id)
                    self._jetons[joueur.jeton] = joueur.joueur_id
                    await self._envoyer(ws, connexion, "connecte", {"profil": {"pseudo": joueur.pseudo, "joueur_id": joueur.joueur_id}, "jeton_reprise": joueur.jeton})
                elif typ == "ping":
                    await self._envoyer(ws, connexion, "pong", payload)
                elif joueur is None:
                    await self._refus(ws, connexion, typ, "non_identifie", "Identifiez-vous avant cette opération.")
                elif typ == "lister_salons":
                    salons = [self.salons.public(s) for s in self.salons.lister()]
                    await self._envoyer(ws, connexion, "salons", {"salons": salons})
                elif typ == "creer_salon":
                    try:
                        salon = self.salons.creer(joueur.joueur_id, joueur.pseudo, payload["mode"], payload.get("difficulte"))
                        await self._envoyer(ws, connexion, "salon", {"salon": self.salons.public(salon)})
                    except SalonErreur as exc:
                        await self._refus(ws, connexion, typ, str(exc), "Création du salon refusée.")
                elif typ == "rejoindre_salon":
                    try:
                        salon = self.salons.rejoindre(joueur.joueur_id, joueur.pseudo, payload["salon_id"])
                        await self._envoyer(ws, connexion, "salon", {"salon": self.salons.public(salon)})
                    except SalonErreur as exc:
                        await self._refus(ws, connexion, typ, str(exc), "Impossible de rejoindre ce salon.")
                elif typ == "pret":
                    try:
                        salon = self.salons.definir_pret(joueur.joueur_id)
                        await self._envoyer(ws, connexion, "salon", {"salon": self.salons.public(salon)})
                    except SalonErreur as exc:
                        await self._refus(ws, connexion, typ, str(exc), "Impossible de modifier l'état prêt.")
                elif typ == "quitter_salon":
                    salon = self.salons.quitter(joueur.joueur_id)
                    if salon is None:
                        await self._refus(ws, connexion, typ, "pas_dans_un_salon", "Vous n'êtes dans aucun salon.")
                    else:
                        await self._envoyer(ws, connexion, "salon", {"salon": self.salons.public(salon)})
                elif typ in {"action", "resync_request", "abandonner"}:
                    await self._refus(ws, connexion, typ, "partie_non_demarree", "Le transport de partie sera activé avec le démarrage des parties.")
                else:
                    await self._refus(ws, connexion, typ, "operation_non_supportee", "Opération non prise en charge.")
        except (asyncio.TimeoutError, ErreurProtocole) as exc:
            logger.info("Handshake interrompu : %s", exc)
        except ConnectionClosed:
            pass
        finally:
            if joueur is not None:
                joueur.websocket = None
                joueur.expire_a = time.monotonic() + self.delai_reconnexion_s
            self.connexions.fermer(connexion.connexion_id)

    async def _refus(self, ws: ServerConnection, connexion: Connexion, demande: str, code: str, message: str) -> None:
        await self._envoyer(ws, connexion, "refus", {"code": code[:128], "message": message[:256], "type_demande": demande})
