"""Transport WebSocket asyncio et handshake V1.0."""
from __future__ import annotations

import asyncio
import logging
import secrets
import time
import uuid
from collections.abc import Awaitable, Callable, Coroutine
from dataclasses import dataclass, field
from typing import Any

from websockets.asyncio.server import ServerConnection, serve
from websockets.exceptions import ConnectionClosed

from aiematour.commun.messages import VERSION_PROTOCOLE
from aiematour.commun.protocole import (
    ErreurProtocole,
    decoder_json,
    decoder_message,
    encoder_message,
)
from aiematour.server.gestionnaire_connexions import (
    Connexion,
    GestionnaireConnexions,
    preparer_enveloppe_serveur,
)
from aiematour.server.gestionnaire_salons import (
    GestionnaireSalons,
    SalonErreur,
    SalonInterne,
)

logger = logging.getLogger(__name__)

# Code de fermeture (plage privée 4000-4999) envoyé à une connexion remplacée par
# une reprise de session : le client sait qu'il ne doit pas se reconnecter en boucle.
CODE_CONNEXION_REMPLACEE = 4001


@dataclass(eq=False)
class CanalClient:
    """Point unique d'émission vers une connexion WebSocket.

    Tout message serveur → client passe par ``envoyer``. Le verrou rend
    indissociables l'attribution du ``seq`` et l'écriture sur la socket : même
    si plusieurs tâches émettent en même temps vers le même client (réponse à
    sa requête, notification déclenchée par l'autre joueur, plus tard les
    snapshots), l'ordre d'arrivée des messages suit exactement l'ordre des
    ``seq`` (decisions.md §6 : toute rupture de ``seq`` déclenche une resync).
    """

    ws: ServerConnection
    connexion: Connexion
    # Joueur identifié sur ce canal ; ``None`` tant que ``connexion`` n'a pas abouti.
    joueur: Joueur | None = None
    _verrou: asyncio.Lock = field(default_factory=asyncio.Lock, init=False, repr=False)

    async def envoyer(self, type_message: str, payload: dict[str, Any], *, partie_id: str | None = None) -> None:
        async with self._verrou:
            message = preparer_enveloppe_serveur(type_message, payload, connexion=self.connexion, partie_id=partie_id)
            await self.ws.send(encoder_message(message, direction="serveur"))

    async def refuser(self, demande: str, code: str, message: str) -> None:
        await self.envoyer("refus", {"code": code[:128], "message": message[:256], "type_demande": demande})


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
    expire_a: float | None = None
    canal: CanalClient | None = None

    @property
    def websocket(self) -> ServerConnection | None:
        return self.canal.ws if self.canal is not None else None

    @property
    def connexion(self) -> Connexion | None:
        return self.canal.connexion if self.canal is not None else None


HandlerSalon = Callable[[CanalClient, Joueur, dict[str, Any]], Awaitable[None]]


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
        # Tâches détachées (fermetures, notifications) : on garde une référence
        # pour qu'elles ne soient pas ramassées avant la fin.
        self._taches_fond: set[asyncio.Task[None]] = set()
        self.connexions = GestionnaireConnexions()
        self.salons = GestionnaireSalons()
        self.joueurs: dict[str, Joueur] = {}
        self._jetons: dict[str, str] = {}
        self._server: Any = None
        # Opérations réservées aux joueurs identifiés, par type de message.
        self._handlers: dict[str, HandlerSalon] = {
            "lister_salons": self._lister_salons,
            "creer_salon": self._creer_salon,
            "rejoindre_salon": self._rejoindre_salon,
            "pret": self._pret,
            "quitter_salon": self._quitter_salon,
        }

    # ------------------------------------------------------------------
    # Cycle de vie du serveur
    # ------------------------------------------------------------------

    async def demarrer(self) -> None:
        self._server = await serve(self._gerer_client, self.host, self.port, max_size=4096, ping_interval=20, ping_timeout=20)
        logger.info("Serveur %s à l'écoute sur %s:%s", self.nom_serveur, self.host, self.port)
        self._tache_expiration = asyncio.create_task(self._boucle_expiration())
        try:
            await self._server.serve_forever()
        finally:
            await self._arreter_taches()

    async def fermer(self) -> None:
        await self._arreter_taches()
        if self._server is not None:
            self._server.close()
            await self._server.wait_closed()

    async def _arreter_taches(self) -> None:
        """Arrête la boucle d'expiration et abandonne les envois en cours."""
        tache, self._tache_expiration = self._tache_expiration, None
        taches = list(self._taches_fond) + ([tache] if tache is not None else [])
        for t in taches:
            if not t.done():
                t.cancel()
        await asyncio.gather(*taches, return_exceptions=True)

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
        devient vide, ou passe la propriété à l'autre joueur, prévenu), et son
        jeton de reprise est révoqué. Retourne les identifiants des joueurs purgés.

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
            salon_quitte = self.salons.quitter(joueur.joueur_id)
            self._jetons.pop(joueur.jeton, None)
            del self.joueurs[joueur.joueur_id]
            purges.append(joueur.joueur_id)
            logger.info("Joueur %s expiré (reprise non effectuée)", joueur.joueur_id)
            if salon_quitte is not None:
                self._diffuser_salon(salon_quitte)
        return purges

    # ------------------------------------------------------------------
    # Une connexion : handshake, boucle de réception, déconnexion
    # ------------------------------------------------------------------

    async def _gerer_client(self, ws: ServerConnection) -> None:
        canal = CanalClient(ws, self.connexions.creer())
        try:
            if not await self._handshake(canal):
                return
            async for brut in ws:
                if self._est_remplace(canal):
                    # Remplacée par une reprise de session : plus aucune commande
                    # ne doit passer par cette connexion, même avant sa fermeture.
                    break
                try:
                    msg = decoder_message(brut, direction="client")
                except ErreurProtocole as exc:
                    await canal.envoyer("error", {"code": "message_invalide", "message": str(exc)[:256]})
                    await ws.close(code=1002, reason="Message invalide")
                    break
                if not await self._traiter(canal, msg["type"], msg["payload"]):
                    break
        except (TimeoutError, ErreurProtocole) as exc:
            logger.info("Handshake interrompu : %s", exc)
        except ConnectionClosed:
            pass
        finally:
            self._deconnecter(canal)

    async def _handshake(self, canal: CanalClient) -> bool:
        """Attend le ``hello`` et répond ``welcome`` ; ``False`` si la connexion doit se terminer."""
        brut = await asyncio.wait_for(canal.ws.recv(), timeout=10)
        brut_dict = decoder_json(brut)
        if brut_dict.get("type") != "hello":
            await canal.envoyer("error", {"code": "hello_requis", "message": "Le premier message doit être hello."})
            return False
        acceptee = brut_dict.get("version_protocole") == VERSION_PROTOCOLE
        if acceptee:
            decoder_message(brut, direction="client")  # valide le hello (ErreurProtocole sinon)
        await canal.envoyer("welcome", {"version_serveur": "1.0.0", "version_acceptee": acceptee, "triche_autorisee": self.triche_autorisee})
        if not acceptee:
            await canal.ws.close(code=1002, reason="Version de protocole incompatible")
            return False
        return True

    @staticmethod
    def _est_remplace(canal: CanalClient) -> bool:
        return canal.joueur is not None and canal.joueur.canal is not canal

    def _deconnecter(self, canal: CanalClient) -> None:
        """Fin d'une connexion.

        Seule la connexion *actuelle* du joueur le met en déconnexion : une
        connexion déjà remplacée par une reprise ne doit ni l'effacer ni
        relancer son délai d'expiration.
        """
        joueur = canal.joueur
        if joueur is not None and joueur.canal is canal:
            joueur.canal = None
            joueur.expire_a = self._horloge() + self.delai_reconnexion_s
            # Un joueur absent n'est plus disponible : son « prêt » ne tient plus,
            # et l'autre joueur doit le savoir.
            salon = self.salons.annuler_pret(joueur.joueur_id)
            if salon is not None:
                self._diffuser_salon(salon)
        self.connexions.fermer(canal.connexion.connexion_id)

    # ------------------------------------------------------------------
    # Aiguillage des messages
    # ------------------------------------------------------------------

    async def _traiter(self, canal: CanalClient, typ: str, payload: dict[str, Any]) -> bool:
        """Traite un message ; ``False`` si la connexion doit être fermée ensuite."""
        if typ == "connexion":
            return await self._connexion(canal, payload)
        if typ == "ping":
            await canal.envoyer("pong", payload)
            return True
        joueur = canal.joueur
        if joueur is None:
            await canal.refuser(typ, "non_identifie", "Identifiez-vous avant cette opération.")
            return True
        handler = self._handlers.get(typ)
        if handler is not None:
            await handler(canal, joueur, payload)
        elif typ in {"action", "resync_request", "abandonner"}:
            await canal.refuser(typ, "partie_non_demarree", "Le transport de partie sera activé avec le démarrage des parties.")
        else:
            await canal.refuser(typ, "operation_non_supportee", "Opération non prise en charge.")
        return True

    async def _connexion(self, canal: CanalClient, payload: dict[str, Any]) -> bool:
        """Identification d'un nouveau joueur, ou reprise de session avec jeton."""
        if canal.joueur is not None:
            await canal.refuser("connexion", "deja_identifie", "Cette connexion est déjà identifiée.")
            return True
        token = payload.get("jeton_reprise")
        remplacee: ServerConnection | None = None
        if token:
            # Les expirations échues sont appliquées ici même : la validité d'un
            # jeton ne dépend pas du passage de la boucle.
            self.expirer_joueurs()
            candidat = self.joueurs.get(self._jetons.get(token, ""))
            if candidat is None or (candidat.expire_a is not None and self._horloge() >= candidat.expire_a):
                await canal.refuser("connexion", "jeton_invalide", "Jeton de reprise invalide ou expiré.")
                await canal.ws.close(code=1008, reason="Jeton invalide")
                return False
            # Prise de possession atomique (aucun await jusqu'à la fin de ce bloc) :
            # le jeton présenté est consommé et renouvelé, et la connexion précédente
            # cesse d'être celle du joueur. Deux tentatives simultanées avec le même
            # jeton : une seule passe.
            joueur = candidat
            self._jetons.pop(token, None)
            joueur.jeton = secrets.token_urlsafe(32)
            joueur.expire_a = None
            remplacee = joueur.websocket
        else:
            jid = uuid.uuid4().hex
            joueur = Joueur(jid, payload["pseudo"], secrets.token_urlsafe(32))
            self.joueurs[jid] = joueur
        joueur.canal = canal
        canal.joueur = joueur
        canal.connexion.associer_joueur(joueur.joueur_id)
        self._jetons[joueur.jeton] = joueur.joueur_id
        if remplacee is not None and remplacee is not canal.ws:
            self._fermer_en_fond(remplacee, CODE_CONNEXION_REMPLACEE, "Connexion remplacée")
        await canal.envoyer("connecte", {"profil": {"pseudo": joueur.pseudo, "joueur_id": joueur.joueur_id}, "jeton_reprise": joueur.jeton})
        return True

    # ------------------------------------------------------------------
    # Salons : réponse au demandeur, notification des autres participants
    # ------------------------------------------------------------------

    async def _lister_salons(self, canal: CanalClient, joueur: Joueur, payload: dict[str, Any]) -> None:
        salons = [self.salons.public(s) for s in self.salons.lister()]
        await canal.envoyer("salons", {"salons": salons})

    async def _creer_salon(self, canal: CanalClient, joueur: Joueur, payload: dict[str, Any]) -> None:
        try:
            salon = self.salons.creer(joueur.joueur_id, joueur.pseudo, payload["mode"], payload.get("difficulte"))
        except SalonErreur as exc:
            await canal.refuser("creer_salon", str(exc), "Création du salon refusée.")
            return
        await canal.envoyer("salon", {"salon": self.salons.public(salon)})

    async def _rejoindre_salon(self, canal: CanalClient, joueur: Joueur, payload: dict[str, Any]) -> None:
        try:
            salon = self.salons.rejoindre(joueur.joueur_id, joueur.pseudo, payload["salon_id"])
        except SalonErreur as exc:
            await canal.refuser("rejoindre_salon", str(exc), "Impossible de rejoindre ce salon.")
            return
        self._diffuser_salon(salon, sauf=joueur.joueur_id)
        await canal.envoyer("salon", {"salon": self.salons.public(salon)})

    async def _pret(self, canal: CanalClient, joueur: Joueur, payload: dict[str, Any]) -> None:
        try:
            salon = self.salons.definir_pret(joueur.joueur_id)
        except SalonErreur as exc:
            await canal.refuser("pret", str(exc), "Impossible de modifier l'état prêt.")
            return
        self._diffuser_salon(salon, sauf=joueur.joueur_id)
        await canal.envoyer("salon", {"salon": self.salons.public(salon)})

    async def _quitter_salon(self, canal: CanalClient, joueur: Joueur, payload: dict[str, Any]) -> None:
        salon = self.salons.quitter(joueur.joueur_id)
        if salon is None:
            await canal.refuser("quitter_salon", "pas_dans_un_salon", "Vous n'êtes dans aucun salon.")
            return
        self._diffuser_salon(salon, sauf=joueur.joueur_id)
        await canal.envoyer("salon", {"salon": self.salons.public(salon)})

    def _diffuser_salon(self, salon: SalonInterne, *, sauf: str | None = None) -> None:
        """Notifie l'état courant du salon à ses participants connectés.

        ``sauf`` écarte l'auteur du changement, qui reçoit déjà sa réponse. L'état
        est figé à l'instant du changement ; l'envoi, lui, ne bloque personne :
        un client lent ne retarde ni l'auteur ni les autres participants.
        """
        for participant in salon.participants:
            if participant.joueur_id == sauf:
                continue
            joueur = self.joueurs.get(participant.joueur_id)
            if joueur is not None and joueur.canal is not None:
                self._envoyer_en_fond(joueur.canal, "salon", {"salon": self.salons.public(salon)})

    # ------------------------------------------------------------------
    # Tâches détachées
    # ------------------------------------------------------------------

    def _lancer_en_fond(self, coroutine: Coroutine[Any, Any, None]) -> None:
        try:
            asyncio.get_running_loop()
        except RuntimeError:  # aucune boucle : aucune connexion à servir
            coroutine.close()
            return
        tache = asyncio.create_task(coroutine)
        self._taches_fond.add(tache)
        tache.add_done_callback(self._taches_fond.discard)

    def _envoyer_en_fond(self, canal: CanalClient, type_message: str, payload: dict[str, Any]) -> None:
        """Envoie sans attendre ; l'ordre des ``seq`` reste garanti par le canal."""
        self._lancer_en_fond(self._envoyer_silencieusement(canal, type_message, payload))

    @staticmethod
    async def _envoyer_silencieusement(canal: CanalClient, type_message: str, payload: dict[str, Any]) -> None:
        try:
            await canal.envoyer(type_message, payload)
        except ConnectionClosed:
            pass  # le destinataire est parti : il se resynchronisera à son retour
        except Exception:
            logger.exception("Échec d'envoi de %s", type_message)

    def _fermer_en_fond(self, ws: ServerConnection, code: int, raison: str) -> None:
        """Ferme ``ws`` sans bloquer l'appelant.

        L'ancienne connexion d'un joueur qui reprend sa session est souvent à
        moitié morte (changement de réseau) : sa poignée de main de fermeture
        peut durer jusqu'à ``close_timeout`` et ne doit pas retarder la nouvelle.
        """
        self._lancer_en_fond(self._fermer_silencieusement(ws, code, raison))

    @staticmethod
    async def _fermer_silencieusement(ws: ServerConnection, code: int, raison: str) -> None:
        try:
            await ws.close(code=code, reason=raison)
        except Exception:
            logger.debug("Fermeture de la connexion remplacée en erreur", exc_info=True)
