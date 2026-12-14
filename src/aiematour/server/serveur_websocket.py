"""Transport WebSocket asyncio et handshake V1.0."""
from __future__ import annotations

import asyncio
import json
import logging
import secrets
import time
import uuid
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from websockets.asyncio.server import ServerConnection, serve
from websockets.exceptions import ConnectionClosed

from aiematour.commun.messages import VERSION_PROTOCOLE, valider_message
from aiematour.commun.protocole import ErreurProtocole, decoder_json, decoder_message, encoder_message
from aiematour.server.gestionnaire_connexions import Connexion, GestionnaireConnexions, preparer_enveloppe_serveur
from aiematour.server.gestionnaire_salons import GestionnaireSalons, SalonErreur

logger = logging.getLogger(__name__)

# Code de fermeture (plage privée 4000-4999) envoyé à une connexion remplacée par
# une reprise de session : le client sait qu'il ne doit pas se reconnecter en boucle.
CODE_CONNEXION_REMPLACEE = 4001


@dataclass
class Joueur:
    """Identité d'un joueur, qui survit à ses connexions pendant le délai de reprise.

    ``connexion`` et ``websocket`` désignent la connexion *actuelle* du joueur ;
    ils valent ``None`` tant qu'il est déconnecté. ``expire_a`` (horloge du
    serveur) n'est défini que pendant une déconnexion : au-delà, le joueur est
    purgé et son jeton de reprise ne vaut plus rien.
    """

    joueur_id: str
    pseudo: str
    jeton: str
    expire_a: float | None = None
    websocket: ServerConnection | None = None
    connexion: Connexion | None = None


class ServeurWebSocket:
    """Serveur V1 de négociation, identification et opérations de salon."""

    def __init__(
        self,
        *,
        host: str = "0.0.0.0",
        port: int = 8765,
        triche_autorisee: bool = False,
        delai_reconnexion_s: int = 60,
        nom_serveur: str = "AieMaTour",
        horloge: Callable[[], float] | None = None,
        intervalle_expiration_s: float = 1.0,
    ) -> None:
        self.host, self.port = host, port
        self.triche_autorisee = triche_autorisee
        self.delai_reconnexion_s = delai_reconnexion_s
        self.nom_serveur = nom_serveur
        # Horloge injectable : les tests simulent l'écoulement des 60 s.
        self._horloge = horloge or time.monotonic
        self.intervalle_expiration_s = intervalle_expiration_s
        self._tache_expiration: asyncio.Task[None] | None = None
        self._taches_fermeture: set[asyncio.Task[None]] = set()
        self.connexions = GestionnaireConnexions()
        self.salons = GestionnaireSalons()
        self.joueurs: dict[str, Joueur] = {}
        self._jetons: dict[str, str] = {}
        self._server: Any = None

    async def demarrer(self) -> None:
        self._server = await serve(self._gerer_client, self.host, self.port, max_size=4096, ping_interval=20, ping_timeout=20)
        logger.info("Serveur %s à l'écoute sur %s:%s", self.nom_serveur, self.host, self.port)
        self._tache_expiration = asyncio.create_task(self._boucle_expiration())
        try:
            await self._server.serve_forever()
        finally:
            await self._arreter_expiration()

    async def fermer(self) -> None:
        await self._arreter_expiration()
        if self._server is not None:
            self._server.close()
            await self._server.wait_closed()

    async def _arreter_expiration(self) -> None:
        tache, self._tache_expiration = self._tache_expiration, None
        if tache is not None and not tache.done():
            tache.cancel()
            try:
                await tache
            except asyncio.CancelledError:
                pass

    async def _boucle_expiration(self) -> None:
        while True:
            await asyncio.sleep(self.intervalle_expiration_s)
            try:
                self.expirer_joueurs()
            except Exception:
                logger.exception("Échec de la purge des joueurs expirés")

    def expirer_joueurs(self) -> list[str]:
        """Purge les joueurs dont le délai de reprise est écoulé.

        Un joueur expiré est retiré de son salon en attente (qui se ferme s'il
        devient vide, ou passe la propriété à l'autre joueur), et son jeton de
        reprise est révoqué. Retourne les identifiants des joueurs purgés.

        Un joueur d'un salon ``en_cours`` n'est pas purgé ici : l'abandon de la
        partie relève de ``GestionnaireParties`` (défaite par abandon).
        """
        maintenant = self._horloge()
        purges: list[str] = []
        for joueur in list(self.joueurs.values()):
            if joueur.expire_a is None or maintenant < joueur.expire_a:
                continue
            salon = self.salons.salon_du_joueur(joueur.joueur_id)
            if salon is not None and salon.statut == "en_cours":
                continue
            self.salons.quitter(joueur.joueur_id)
            self._jetons.pop(joueur.jeton, None)
            del self.joueurs[joueur.joueur_id]
            purges.append(joueur.joueur_id)
            logger.info("Joueur %s expiré (reprise non effectuée)", joueur.joueur_id)
        return purges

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
                if joueur is not None and joueur.connexion is not connexion:
                    # Remplacée par une reprise de session : plus aucune commande
                    # ne doit passer par cette connexion, même avant sa fermeture.
                    break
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
                    remplacee: ServerConnection | None = None
                    if token:
                        # Les expirations échues sont appliquées ici même : la
                        # validité d'un jeton ne dépend pas du passage de la boucle.
                        self.expirer_joueurs()
                        candidat = self.joueurs.get(self._jetons.get(token, ""))
                        if candidat is None or (candidat.expire_a is not None and self._horloge() >= candidat.expire_a):
                            await self._refus(ws, connexion, typ, "jeton_invalide", "Jeton de reprise invalide ou expiré.")
                            await ws.close(code=1008, reason="Jeton invalide")
                            break
                        # Prise de possession atomique (aucun await jusqu'à la fin de
                        # ce bloc) : le jeton présenté est consommé et renouvelé, et la
                        # connexion précédente cesse d'être celle du joueur. Deux
                        # tentatives simultanées avec le même jeton : une seule passe.
                        joueur = candidat
                        self._jetons.pop(token, None)
                        joueur.jeton = secrets.token_urlsafe(32)
                        joueur.expire_a = None
                        remplacee = joueur.websocket
                    else:
                        jid = uuid.uuid4().hex
                        joueur = Joueur(jid, payload["pseudo"], secrets.token_urlsafe(32))
                        self.joueurs[jid] = joueur
                    joueur.websocket = ws
                    joueur.connexion = connexion
                    connexion.associer_joueur(joueur.joueur_id)
                    self._jetons[joueur.jeton] = joueur.joueur_id
                    if remplacee is not None and remplacee is not ws:
                        self._fermer_en_fond(remplacee, CODE_CONNEXION_REMPLACEE, "Connexion remplacée")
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
            # Seule la connexion *actuelle* du joueur le met en déconnexion : une
            # connexion déjà remplacée par une reprise ne doit ni l'effacer ni
            # relancer son délai d'expiration.
            if joueur is not None and joueur.connexion is connexion:
                joueur.websocket = None
                joueur.connexion = None
                joueur.expire_a = self._horloge() + self.delai_reconnexion_s
                # Un joueur absent n'est plus disponible : son « prêt » ne tient plus.
                self.salons.annuler_pret(joueur.joueur_id)
            self.connexions.fermer(connexion.connexion_id)

    def _fermer_en_fond(self, ws: ServerConnection, code: int, raison: str) -> None:
        """Ferme ``ws`` sans bloquer l'appelant.

        L'ancienne connexion d'un joueur qui reprend sa session est souvent à
        moitié morte (changement de réseau) : sa poignée de main de fermeture
        peut durer jusqu'à ``close_timeout`` et ne doit pas retarder la nouvelle.
        """
        tache = asyncio.create_task(self._fermer_silencieusement(ws, code, raison))
        self._taches_fermeture.add(tache)
        tache.add_done_callback(self._taches_fermeture.discard)

    @staticmethod
    async def _fermer_silencieusement(ws: ServerConnection, code: int, raison: str) -> None:
        try:
            await ws.close(code=code, reason=raison)
        except Exception:
            logger.debug("Fermeture de la connexion remplacée en erreur", exc_info=True)

    async def _refus(self, ws: ServerConnection, connexion: Connexion, demande: str, code: str, message: str) -> None:
        await self._envoyer(ws, connexion, "refus", {"code": code[:128], "message": message[:256], "type_demande": demande})
