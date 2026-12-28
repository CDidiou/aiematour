"""Transport WebSocket asyncio et handshake V1.0."""

from __future__ import annotations

import asyncio
import logging
import secrets
import time
import uuid
from collections import deque
from collections.abc import Awaitable, Callable, Coroutine
from contextlib import suppress
from dataclasses import dataclass, field
from typing import Any

from websockets.asyncio.server import ServerConnection, serve
from websockets.exceptions import ConnectionClosed

from aiematour.common.messages import VERSION_CONTRAT, VERSION_PROTOCOLE
from aiematour.common.protocol import (
    ErreurProtocole,
    decoder_json,
    decoder_message,
    encoder_message,
)
from aiematour.server.connection_manager import (
    Connexion,
    GestionnaireConnexions,
    preparer_enveloppe_serveur,
)
from aiematour.server.decouverte import ServiceDecouverte
from aiematour.server.engine.rules import ResultatAction
from aiematour.server.game_loop import BoucleServeur
from aiematour.server.game_manager import (
    AccesRefuse,
    GestionnaireParties,
    PartieInconnue,
    SessionPartie,
)
from aiematour.server.lobby_manager import (
    GestionnaireSalons,
    SalonErreur,
    SalonInterne,
)
from aiematour.server.protection import ControleAcces, Limiteur, origine
from aiematour.server.serializer import parametres_partie_vers_dict
from aiematour.version import VERSION_SERVEUR

logger = logging.getLogger(__name__)

# Temps laissé à un client refusé pour lire le motif et fermer lui-même.
DELAI_AVANT_FERMETURE_S = 1.0

RAISON_INACTIVITE = "inactivite"
RAISON_DUREE_MAX = "duree_max"

# Code de fermeture (plage privée 4000-4999) envoyé à une connexion remplacée par
# une reprise de session : le client sait qu'il ne doit pas se reconnecter en boucle.
CODE_CONNEXION_REMPLACEE = 4001

# Capacité d'un salon : deux joueurs ; les spectateurs sont comptés à part.
CAPACITE_SALON = 2


def _oublier_echec(futur: asyncio.Future[None]) -> None:
    """Consomme le résultat d'un envoi en fond : seul l'inattendu est journalisé."""
    if futur.cancelled():
        return
    erreur = futur.exception()
    if erreur is not None and not isinstance(erreur, ConnectionClosed):
        logger.error("Échec d'un envoi en fond", exc_info=erreur)


@dataclass(eq=False)
class CanalClient:
    """Point unique d'émission vers une connexion WebSocket.

    Tout message serveur → client passe par ce canal, dans une file unique :
    l'ordre d'émission est l'ordre *de la demande*, quelle que soit la façon
    dont elle est faite. ``envoyer`` attend que le message soit parti ;
    ``envoyer_en_fond`` rend la main aussitôt (notification à un autre
    joueur). Le ``seq`` est attribué au moment de l'écriture sur la socket,
    seul moment où l'ordre ne peut plus changer : l'ordre d'arrivée suit
    exactement celui des ``seq`` (decisions.md §6 : toute rupture de ``seq``
    déclenche une resync) *et* celui des changements d'état qu'ils annoncent.
    """

    ws: ServerConnection
    connexion: Connexion
    # Joueur identifié sur ce canal ; ``None`` tant que ``connexion`` n'a pas abouti.
    joueur: Joueur | None = None
    # --- Diffusion de partie (voir ``ServeurWebSocket._servir``) -------------
    # ``True`` dès que la partie a été présentée à ce canal (début ou reprise) :
    # avant cela, la diffusion périodique ne lui envoie rien.
    presente: bool = False
    # Tick du dernier snapshot envoyé sur ce canal.
    dernier_tick_envoye: int | None = None
    # Un snapshot plus récent est attendu ; plusieurs demandes se fondent en une.
    snapshot_demande: bool = False
    tache_service: asyncio.Task[None] | None = field(default=None, repr=False)
    # Spectateur : partie déjà présentée (``debut_partie`` parti) sur ce canal.
    partie_regardee: str | None = None
    spectacle_demande: bool = False
    tache_spectacle: asyncio.Task[None] | None = field(default=None, repr=False)
    _file: deque[tuple[Callable[[], Awaitable[None]], asyncio.Future[None]]] = field(
        default_factory=deque, init=False, repr=False
    )
    _pompe: asyncio.Task[None] | None = field(default=None, init=False, repr=False)

    def _poster(self, ecrire: Callable[[], Awaitable[None]]) -> asyncio.Future[None]:
        """Met une écriture en file ; démarre la pompe si elle est au repos."""
        futur: asyncio.Future[None] = asyncio.get_running_loop().create_future()
        self._file.append((ecrire, futur))
        if self._pompe is None or self._pompe.done():
            self._pompe = asyncio.create_task(self._vider())
        return futur

    async def _vider(self) -> None:
        while self._file:
            ecrire, futur = self._file.popleft()
            if futur.done():  # l'appelant a renoncé (annulation)
                continue
            try:
                await ecrire()
            except asyncio.CancelledError:
                futur.cancel()  # pompe arrêtée : personne ne doit attendre indéfiniment
                raise
            except Exception as exc:  # noqa: BLE001  (l'échec est transmis à l'appelant)
                if not futur.done():
                    futur.set_exception(exc)
            else:
                if not futur.done():
                    futur.set_result(None)

    def fermer(self) -> None:
        """Abandonne les envois en attente : la connexion est terminée."""
        if self._pompe is not None and not self._pompe.done():
            self._pompe.cancel()
        while self._file:
            self._file.popleft()[1].cancel()

    async def _ecrire(
        self,
        type_message: str,
        payload: dict[str, Any],
        partie_id: str | None,
        tick: int | None,
    ) -> None:
        message = preparer_enveloppe_serveur(
            type_message,
            payload,
            connexion=self.connexion,
            partie_id=partie_id,
            tick=tick,
        )
        await self.ws.send(encoder_message(message, direction="serveur"))

    async def envoyer(
        self,
        type_message: str,
        payload: dict[str, Any],
        *,
        partie_id: str | None = None,
        tick: int | None = None,
    ) -> None:
        """Envoie un message et attend qu'il soit écrit ; propage l'échec d'écriture."""
        await self._poster(lambda: self._ecrire(type_message, payload, partie_id, tick))

    def envoyer_en_fond(
        self,
        type_message: str,
        payload: dict[str, Any],
        *,
        partie_id: str | None = None,
        tick: int | None = None,
    ) -> None:
        """Met un message en file sans attendre (le destinataire n'est pas l'appelant).

        Un destinataire parti n'est pas une erreur : il se resynchronisera à
        son retour. Tout autre échec est journalisé.
        """
        futur = self._poster(
            lambda: self._ecrire(type_message, payload, partie_id, tick)
        )
        futur.add_done_callback(_oublier_echec)

    async def envoyer_snapshot(
        self, construire: Callable[[int], dict[str, Any]]
    ) -> int:
        """Envoie un snapshot construit *au moment de l'écriture*, et renvoie son tick.

        ``construire(seq)`` est appelée quand vient le tour du message : l'état
        envoyé est donc le plus récent possible. Le ``seq`` n'est consommé que
        si la construction réussit (un échec ne laisse pas de trou).
        """
        ticks: list[int] = []

        async def ecrire() -> None:
            message = construire(self.connexion.dernier_seq_emis + 1)
            self.connexion.prochain_seq()
            await self.ws.send(encoder_message(message, direction="serveur"))
            ticks.append(message["tick"])

        await self._poster(ecrire)
        return ticks[0]

    async def refuser(self, demande: str, code: str, message: str) -> None:
        await self.envoyer(
            "refus",
            {"code": code[:128], "message": message[:256], "type_demande": demande},
        )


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


@dataclass
class PartieReseau:
    """Ce que la couche réseau sait d'une partie en cours : qui la joue.

    ``jetons`` associe à chaque joueur le jeton secret que ``GestionnaireParties``
    lui a attribué ; il ne quitte jamais le serveur. Une fois la partie
    terminée, l'objet subsiste tant qu'un joueur n'a pas reçu sa fin
    (``fin_a_livrer``), par exemple parce qu'il était déconnecté.
    """

    partie_id: str
    salon_id: str
    joueurs: list[str]
    jetons: dict[str, str] = field(repr=False)
    terminee: bool = False
    fin_a_livrer: set[str] = field(default_factory=set)


HandlerSalon = Callable[[CanalClient, Joueur, dict[str, Any]], Awaitable[None]]
HandlerPartie = Callable[
    [CanalClient, Joueur, PartieReseau, dict[str, Any]], Awaitable[None]
]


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
        parties: GestionnaireParties | None = None,
        inactivite_max_s: float | None = None,
        duree_vie_max_s: float | None = None,
        port_decouverte: int | None = None,
        acces: ControleAcces | None = None,
        messages_max_par_s: int | None = None,
        parties_max: int | None = None,
        connexions_max: int | None = None,
        spectateurs_max: int = 8,
    ) -> None:
        self.host, self.port = host, port
        # ``None`` : pas de réponse aux recherches ; 0 : port libre (tests).
        self.port_decouverte = port_decouverte
        self._decouverte: ServiceDecouverte | None = None
        # Par défaut : réseau local libre, extérieur refusé. ``None`` : pas de limite.
        self.acces = acces or ControleAcces()
        self.messages_max_par_s = messages_max_par_s
        self.parties_max = parties_max
        self.connexions_max = connexions_max
        self._joueurs_admis = 0
        self.triche_autorisee = triche_autorisee
        self.delai_reconnexion_s = delai_reconnexion_s
        self.nom_serveur = nom_serveur
        # Horloge injectable : les tests simulent l'écoulement des 60 s.
        self._horloge = horloge or time.monotonic
        self.intervalle_expiration_s = intervalle_expiration_s
        # Arrêt automatique (désactivé par défaut) : voir ``raison_d_arret``.
        self.inactivite_max_s = inactivite_max_s
        self.duree_vie_max_s = duree_vie_max_s
        self.raison_arret: str | None = None
        self._connexions_ouvertes = 0
        self._demarre_a = self._horloge()
        self._vide_depuis: float | None = self._demarre_a
        self._evenement_arret: asyncio.Event | None = None
        self._tache_expiration: asyncio.Task[None] | None = None
        # Tâches détachées (fermetures, notifications) : on garde une référence
        # pour qu'elles ne soient pas ramassées avant la fin.
        self._taches_fond: set[asyncio.Task[None]] = set()
        self.connexions = GestionnaireConnexions()
        self.salons = GestionnaireSalons(spectateurs_max=spectateurs_max)
        # Parties : la simulation tourne dans le thread de ``boucle`` ; ce thread
        # ne touche jamais une socket, il prévient la boucle asyncio (§ sur_tick).
        self.parties = parties or GestionnaireParties(
            delai_reconnexion_secondes=float(delai_reconnexion_s), horloge=self._horloge
        )
        self.boucle = BoucleServeur(self.parties, sur_tick=self._sur_tick)
        self._loop: asyncio.AbstractEventLoop | None = None
        self._parties_reseau: dict[str, PartieReseau] = {}
        self._partie_du_joueur: dict[str, str] = {}
        self.joueurs: dict[str, Joueur] = {}
        self._dernieres_reactions: dict[str, float] = {}
        self._jetons: dict[str, str] = {}
        self._server: Any = None
        # Opérations réservées aux joueurs identifiés, par type de message.
        self._handlers: dict[str, HandlerSalon] = {
            "lister_salons": self._lister_salons,
            "creer_salon": self._creer_salon,
            "rejoindre_salon": self._rejoindre_salon,
            "regarder_salon": self._regarder_salon,
            "pret": self._pret,
            "quitter_salon": self._quitter_salon,
        }
        # Opérations de jeu : le joueur doit être dans la partie désignée.
        self._handlers_partie: dict[str, HandlerPartie] = {
            "action": self._action,
            "reaction": self._reaction,
            "resync_request": self._resync_request,
            "abandonner": self._abandonner,
        }

    # ------------------------------------------------------------------
    # Cycle de vie du serveur
    # ------------------------------------------------------------------

    @property
    def port_effectif(self) -> int:
        """Port réellement écouté : celui du système si le port demandé est 0."""
        if self._server is None:
            return self.port
        return int(self._server.sockets[0].getsockname()[1])

    @property
    def port_decouverte_effectif(self) -> int | None:
        """Port UDP ouvert pour la découverte, ``None`` si elle est inactive."""
        return None if self._decouverte is None else self._decouverte.port

    async def demarrer(self, *, pret: Callable[[str, int], None] | None = None) -> None:
        """Écoute jusqu'à l'arrêt (``demander_arret``, arrêt automatique ou annulation).

        ``pret(adresse, port)`` est appelé une fois la socket ouverte, avec le port
        réellement utilisé.
        """
        self._server = await serve(
            self._gerer_client,
            self.host,
            self.port,
            max_size=4096,
            ping_interval=20,
            ping_timeout=20,
        )
        self._evenement_arret = asyncio.Event()
        self._demarre_a = self._horloge()
        self._vide_depuis = self._demarre_a if self._connexions_ouvertes == 0 else None
        self.raison_arret = None
        logger.info(
            "Serveur %s à l'écoute sur %s:%s",
            self.nom_serveur,
            self.host,
            self.port_effectif,
        )
        self._loop = asyncio.get_running_loop()
        self._tache_expiration = asyncio.create_task(self._boucle_expiration())
        self.boucle.demarrer()
        if self.port_decouverte is not None:
            self._decouverte = await ServiceDecouverte.ouvrir(
                hote_serveur=self.host,
                port_serveur=self.port_effectif,
                nom=self.nom_serveur,
                port=self.port_decouverte,
            )
        if pret is not None:
            pret(self.host, self.port_effectif)
        try:
            await self._evenement_arret.wait()
        finally:
            self._fermer_decouverte()
            await self._arreter_taches()
            await asyncio.to_thread(self.boucle.arreter)
            self._server.close()
            await self._server.wait_closed()

    def _fermer_decouverte(self) -> None:
        if self._decouverte is not None:
            self._decouverte.fermer()
            self._decouverte = None

    def raison_d_arret(self) -> str | None:
        """Raison pour laquelle le serveur doit s'arrêter maintenant, sinon ``None``.

        L'inactivité se mesure en absence de **toute connexion** : un serveur que
        personne n'a jamais rejoint s'arrête aussi, un joueur connecté mais
        inactif le maintient. Les deux limites sont désactivées par défaut.
        """
        maintenant = self._horloge()
        if (
            self.duree_vie_max_s is not None
            and maintenant - self._demarre_a >= self.duree_vie_max_s
        ):
            return RAISON_DUREE_MAX
        if (
            self.inactivite_max_s is not None
            and self._connexions_ouvertes == 0
            and self._vide_depuis is not None
            and maintenant - self._vide_depuis >= self.inactivite_max_s
        ):
            return RAISON_INACTIVITE
        return None

    def demander_arret(self, raison: str) -> None:
        """Demande l'arrêt propre du serveur ; ``demarrer`` rend alors la main."""
        if self.raison_arret is None:
            self.raison_arret = raison
            logger.info("Arrêt du serveur demandé : %s", raison)
        if self._evenement_arret is not None:
            self._evenement_arret.set()

    async def fermer(self) -> None:
        if self._evenement_arret is not None:
            self._evenement_arret.set()  # ``demarrer`` en cours rend la main
        self._fermer_decouverte()
        await self._arreter_taches()
        await asyncio.to_thread(self.boucle.arreter)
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
            raison = self.raison_d_arret()
            if raison is not None:
                self.demander_arret(raison)
                return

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
            self._oublier_joueur(joueur.joueur_id)
            if salon_quitte is not None:
                self._diffuser_salon(salon_quitte)
        return purges

    # ------------------------------------------------------------------
    # Une connexion : handshake, boucle de réception, déconnexion
    # ------------------------------------------------------------------

    async def _gerer_client(self, ws: ServerConnection) -> None:
        self._loop = asyncio.get_running_loop()
        canal = CanalClient(ws, self.connexions.creer())
        self._connexions_ouvertes += 1
        self._vide_depuis = None
        admis = False
        try:
            if not await self._handshake(canal):
                return
            admis = True
            self._joueurs_admis += 1
            limiteur = (
                None
                if self.messages_max_par_s is None
                else Limiteur(self.messages_max_par_s)
            )
            async for brut in ws:
                if self._est_remplace(canal):
                    # Remplacée par une reprise de session : plus aucune commande
                    # ne doit passer par cette connexion, même avant sa fermeture.
                    break
                if limiteur is not None and not limiteur.autoriser():
                    logger.warning("Trop de messages : connexion fermée")
                    await self._exclure(
                        canal, "trop_de_messages", "Trop de messages envoyés."
                    )
                    break
                try:
                    msg = decoder_message(brut, direction="client")
                except ErreurProtocole as exc:
                    await canal.envoyer(
                        "error", {"code": "message_invalide", "message": str(exc)[:256]}
                    )
                    await ws.close(code=1002, reason="Message invalide")
                    break
                if not await self._traiter(
                    canal, msg["type"], msg["payload"], msg.get("partie_id")
                ):
                    break
        except (TimeoutError, ErreurProtocole) as exc:
            logger.info("Handshake interrompu : %s", exc)
        except ConnectionClosed:
            pass
        finally:
            self._deconnecter(canal)
            canal.fermer()
            self._connexions_ouvertes -= 1
            if admis:
                self._joueurs_admis -= 1
            if self._connexions_ouvertes == 0:
                self._vide_depuis = self._horloge()

    async def _handshake(self, canal: CanalClient) -> bool:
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
            hello = decoder_message(
                brut, direction="client"
            )  # valide le hello (ErreurProtocole sinon)
            if not await self._admettre(canal, hello["payload"].get("code_acces")):
                return False
        await canal.envoyer(
            "welcome",
            {
                "version_serveur": VERSION_SERVEUR,
                "version_acceptee": acceptee,
                "triche_autorisee": self.triche_autorisee,
                "version_contrat": VERSION_CONTRAT,
            },
        )
        if not acceptee:
            await canal.ws.close(code=1002, reason="Version de protocole incompatible")
            return False
        return True

    async def _admettre(self, canal: CanalClient, code: str | None) -> bool:
        """Contrôle d'accès puis place disponible ; ``False`` : connexion fermée."""
        requete = canal.ws.request
        adresse, relaye = origine(
            str(canal.ws.remote_address[0]),
            [] if requete is None else requete.headers.get_all("X-Forwarded-For"),
        )
        if not self.acces.autoriser(adresse, relaye=relaye, code=code):
            logger.warning("Accès refusé à %s", adresse)
            await self._exclure(
                canal, "acces_refuse", "Accès refusé : code d'accès absent ou faux."
            )
            return False
        if (
            self.connexions_max is not None
            and self._joueurs_admis >= self.connexions_max
        ):
            await self._exclure(canal, "serveur_complet", "Le serveur est complet.")
            return False
        return True

    async def _exclure(self, canal: CanalClient, code: str, message: str) -> None:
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
            self._suspendre_partie(joueur)
        self.connexions.fermer(canal.connexion.connexion_id)

    # ------------------------------------------------------------------
    # Aiguillage des messages
    # ------------------------------------------------------------------

    async def _traiter(
        self,
        canal: CanalClient,
        typ: str,
        payload: dict[str, Any],
        partie_id: str | None = None,
    ) -> bool:
        """Traite un message ; ``False`` si la connexion doit être fermée ensuite."""
        if typ == "connexion":
            return await self._connexion(canal, payload)
        if typ == "ping":
            await canal.envoyer("pong", payload)
            return True
        joueur = canal.joueur
        if joueur is None:
            await canal.refuser(
                typ, "non_identifie", "Identifiez-vous avant cette opération."
            )
            return True
        handler = self._handlers.get(typ)
        if handler is not None:
            await handler(canal, joueur, payload)
        elif typ in self._handlers_partie:
            partie = self._partie_du(joueur.joueur_id)
            regardee = self._partie_regardee(joueur.joueur_id)
            if typ == "resync_request" and partie is None and regardee is not None:
                partie = regardee
            if partie is None:
                await canal.refuser(
                    typ, "partie_non_demarree", "Vous n'êtes dans aucune partie."
                )
            elif partie_id != partie.partie_id:
                await canal.refuser(
                    typ, "partie_inconnue", "Cette partie n'est pas la vôtre."
                )
            else:
                await self._handlers_partie[typ](canal, joueur, partie, payload)
        else:
            await canal.refuser(
                typ, "operation_non_supportee", "Opération non prise en charge."
            )
        return True

    async def _connexion(self, canal: CanalClient, payload: dict[str, Any]) -> bool:
        """Identification d'un nouveau joueur, ou reprise de session avec jeton."""
        if canal.joueur is not None:
            await canal.refuser(
                "connexion", "deja_identifie", "Cette connexion est déjà identifiée."
            )
            return True
        token = payload.get("jeton_reprise")
        remplacee: ServerConnection | None = None
        if token:
            # Les expirations échues sont appliquées ici même : la validité d'un
            # jeton ne dépend pas du passage de la boucle.
            self.expirer_joueurs()
            candidat = self.joueurs.get(self._jetons.get(token, ""))
            if candidat is None or (
                candidat.expire_a is not None and self._horloge() >= candidat.expire_a
            ):
                await canal.refuser(
                    "connexion",
                    "jeton_invalide",
                    "Jeton de reprise invalide ou expiré.",
                )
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
            self._fermer_en_fond(
                remplacee, CODE_CONNEXION_REMPLACEE, "Connexion remplacée"
            )
        await canal.envoyer(
            "connecte",
            {
                "profil": {"pseudo": joueur.pseudo, "joueur_id": joueur.joueur_id},
                "jeton_reprise": joueur.jeton,
            },
        )
        if token:
            partie = self._partie_du(joueur.joueur_id)
            if partie is not None:
                # Joueur en partie : snapshot complet avant que la simulation
                # reprenne. Son salon lui sera annoncé à la fin de la partie.
                self._servir(canal, partie, joueur.joueur_id, reprise=True)
            else:
                # Joueur au salon : il retrouve le sien tel qu'il est maintenant,
                # il n'a pas vu ce qui a changé pendant son absence.
                salon = self.salons.salon_du_joueur(
                    joueur.joueur_id
                ) or self.salons.salon_regarde(joueur.joueur_id)
                if salon is not None:
                    await canal.envoyer("salon", {"salon": self.salons.public(salon)})
                    self._servir_spectateur(canal, joueur.joueur_id)
        return True

    # ------------------------------------------------------------------
    # Salons : réponse au demandeur, notification des autres participants
    # ------------------------------------------------------------------

    async def _lister_salons(
        self, canal: CanalClient, joueur: Joueur, payload: dict[str, Any]
    ) -> None:
        salons = [
            self.salons.public(s)
            for s in self.salons.lister(
                avec_regardables=payload.get("avec_regardables", False)
            )
        ]
        await canal.envoyer("salons", {"salons": salons})

    async def _creer_salon(
        self, canal: CanalClient, joueur: Joueur, payload: dict[str, Any]
    ) -> None:
        if payload.get("capacite_max", CAPACITE_SALON) != CAPACITE_SALON:
            # Le modèle accepte 1 à 16 (évolution possible), le serveur n'héberge que
            # des duels et des solos : deux joueurs au plus (decisions.md §11.1).
            await canal.refuser(
                "creer_salon",
                "capacite_non_supportee",
                "Un salon accueille exactement deux joueurs au plus.",
            )
            return
        if (
            payload["mode"] == "solo"
            and payload.get("difficulte") == "cheat"
            and not self.triche_autorisee
        ):
            await canal.refuser(
                "creer_salon",
                "triche_interdite",
                "Le mode triche n'est pas autorisé sur ce serveur.",
            )
            return
        try:
            salon = self.salons.creer(
                joueur.joueur_id,
                joueur.pseudo,
                payload["mode"],
                payload.get("difficulte"),
            )
        except SalonErreur as exc:
            await canal.refuser("creer_salon", str(exc), "Création du salon refusée.")
            return
        await canal.envoyer("salon", {"salon": self.salons.public(salon)})

    async def _rejoindre_salon(
        self, canal: CanalClient, joueur: Joueur, payload: dict[str, Any]
    ) -> None:
        try:
            salon = self.salons.rejoindre(
                joueur.joueur_id, joueur.pseudo, payload["salon_id"]
            )
        except SalonErreur as exc:
            await canal.refuser(
                "rejoindre_salon", str(exc), "Impossible de rejoindre ce salon."
            )
            return
        self._diffuser_salon(salon, sauf=joueur.joueur_id)
        await canal.envoyer("salon", {"salon": self.salons.public(salon)})

    async def _regarder_salon(
        self, canal: CanalClient, joueur: Joueur, payload: dict[str, Any]
    ) -> None:
        try:
            salon = self.salons.regarder(joueur.joueur_id, payload["salon_id"])
        except SalonErreur as exc:
            await canal.refuser(
                "regarder_salon", str(exc), "Impossible de regarder ce salon."
            )
            return
        canal.partie_regardee = None
        self._diffuser_salon(salon, sauf=joueur.joueur_id)
        await canal.envoyer("salon", {"salon": self.salons.public(salon)})
        # Partie déjà commencée : elle est présentée aussitôt.
        self._servir_spectateur(canal, joueur.joueur_id)

    async def _pret(
        self, canal: CanalClient, joueur: Joueur, payload: dict[str, Any]
    ) -> None:
        if self.parties_max is not None and self.parties_max <= sum(
            not partie.terminee for partie in self._parties_reseau.values()
        ):
            await canal.refuser(
                "pret",
                "serveur_complet",
                "Le serveur héberge déjà le maximum de parties.",
            )
            return
        try:
            salon = self.salons.definir_pret(joueur.joueur_id)
        except SalonErreur as exc:
            await canal.refuser("pret", str(exc), "Impossible de modifier l'état prêt.")
            return
        # Dernier joueur prêt : la partie est créée tout de suite, de sorte que
        # le salon annoncé à tous est déjà « en_cours ».
        partie = self._creer_partie(salon) if self.salons.peut_demarrer(salon) else None
        self._diffuser_salon(salon, sauf=joueur.joueur_id)
        await canal.envoyer("salon", {"salon": self.salons.public(salon)})
        if partie is not None:
            self._lancer_partie(partie)

    async def _quitter_salon(
        self, canal: CanalClient, joueur: Joueur, payload: dict[str, Any]
    ) -> None:
        actuel = self.salons.salon_du_joueur(joueur.joueur_id)
        if actuel is not None and actuel.statut == "en_cours":
            # Quitter n'est pas abandonner : l'adversaire ne doit pas perdre sa partie
            # par un message ambigu. L'abandon est un acte explicite.
            await canal.refuser(
                "quitter_salon",
                "partie_en_cours",
                "Une partie est en cours : utilisez abandonner.",
            )
            return
        salon = self.salons.quitter(joueur.joueur_id)
        canal.partie_regardee = None
        if salon is None:
            await canal.refuser(
                "quitter_salon", "pas_dans_un_salon", "Vous n'êtes dans aucun salon."
            )
            return
        self._diffuser_salon(salon, sauf=joueur.joueur_id)
        await canal.envoyer("salon", {"salon": self.salons.public(salon)})

    def _diffuser_salon(self, salon: SalonInterne, *, sauf: str | None = None) -> None:
        """Notifie l'état courant du salon à ses joueurs et spectateurs connectés.

        ``sauf`` écarte l'auteur du changement, qui reçoit déjà sa réponse. L'état
        est figé à l'instant du changement ; l'envoi, lui, ne bloque personne :
        un client lent ne retarde ni l'auteur ni les autres participants.
        """
        presents = [p.joueur_id for p in salon.participants] + salon.spectateurs
        for joueur_id in presents:
            if joueur_id == sauf:
                continue
            joueur = self.joueurs.get(joueur_id)
            if joueur is not None and joueur.canal is not None:
                joueur.canal.envoyer_en_fond(
                    "salon", {"salon": self.salons.public(salon)}
                )

    # ------------------------------------------------------------------
    # Parties : démarrage, échanges de jeu, fin
    # ------------------------------------------------------------------

    def _partie_du(self, joueur_id: str) -> PartieReseau | None:
        partie_id = self._partie_du_joueur.get(joueur_id)
        return self._parties_reseau.get(partie_id) if partie_id else None

    def _creer_partie(self, salon: SalonInterne) -> PartieReseau:
        """Crée la partie d'un salon prêt et passe le salon à ``en_cours``.

        Duel : le joueur du camp A du salon prend le camp A. Solo : le joueur
        affronte l'IA, à la difficulté du salon (``normal`` par défaut).
        """
        participants = sorted(salon.participants, key=lambda p: p.camp)
        if salon.mode == "solo":
            session = self.parties.creer(
                salon.difficulte or "normal", joueur_id=participants[0].joueur_id
            )
        else:
            session = self.parties.creer_duel(
                participants[0].joueur_id, participants[1].joueur_id
            )
        try:
            self.salons.demarrer(salon.salon_id, session.partie_id)
        except SalonErreur:
            self.parties.detruire(session.partie_id)
            raise
        partie = PartieReseau(
            session.partie_id,
            salon.salon_id,
            [p.joueur_id for p in session.participants],
            {p.joueur_id: p.token for p in session.participants},
        )
        self._parties_reseau[partie.partie_id] = partie
        for joueur_id in partie.joueurs:
            self._partie_du_joueur[joueur_id] = partie.partie_id
        return partie

    def _lancer_partie(self, partie: PartieReseau) -> None:
        """Présente la partie à chaque joueur : ``debut_partie`` puis snapshot."""
        for joueur_id in partie.joueurs:
            joueur = self.joueurs.get(joueur_id)
            if joueur is not None and joueur.canal is not None:
                self._servir(joueur.canal, partie, joueur_id, debut=True)
            elif joueur is not None:
                self._suspendre_partie(joueur)
        for joueur_id, canal in self._spectateurs(partie.salon_id):
            self._servir_spectateur(canal, joueur_id)

    # --- Spectateurs ----------------------------------------------------

    def _spectateurs(self, salon_id: str) -> list[tuple[str, CanalClient]]:
        """Spectateurs connectés d'un salon."""
        try:
            salon = self.salons.obtenir(salon_id)
        except SalonErreur:
            return []
        return [
            (joueur_id, joueur.canal)
            for joueur_id in salon.spectateurs
            if (joueur := self.joueurs.get(joueur_id)) is not None
            and joueur.canal is not None
        ]

    def _partie_regardee(self, joueur_id: str) -> PartieReseau | None:
        """Partie en cours du salon que ce joueur regarde, s'il y en a une."""
        salon = self.salons.salon_regarde(joueur_id)
        if salon is None or salon.partie_id is None:
            return None
        partie = self._parties_reseau.get(salon.partie_id)
        return None if partie is None or partie.terminee else partie

    def _servir_spectateur(self, canal: CanalClient, joueur_id: str) -> None:
        """Comme ``_servir`` : des demandes rapprochées se fondent en une seule."""
        canal.spectacle_demande = True
        if canal.tache_spectacle is None or canal.tache_spectacle.done():
            canal.tache_spectacle = self._lancer_en_fond(
                self._servir_canal_spectateur(canal, joueur_id)
            )

    async def _servir_canal_spectateur(
        self, canal: CanalClient, joueur_id: str
    ) -> None:
        try:
            while canal.spectacle_demande:
                canal.spectacle_demande = False
                # Relu à chaque tour : le spectateur a pu partir ou changer de salon.
                partie = self._partie_regardee(joueur_id)
                if partie is None:
                    continue
                if canal.partie_regardee != partie.partie_id:
                    canal.partie_regardee = partie.partie_id
                    await canal.envoyer(
                        "debut_partie",
                        self._payload_debut_spectateur(partie),
                        partie_id=partie.partie_id,
                    )
                    if self._partie_regardee(joueur_id) is not partie:
                        continue

                def construire(
                    seq: int, partie_id: str = partie.partie_id
                ) -> dict[str, Any]:
                    return self.parties.snapshot_spectateur(partie_id, seq=seq)

                canal.dernier_tick_envoye = await canal.envoyer_snapshot(construire)
        except ConnectionClosed:
            pass
        except PartieInconnue:
            pass  # ``_verifier_parties`` clôt le suivi
        except Exception:
            logger.exception("Échec du service d'un spectateur")
        finally:
            if canal.tache_spectacle is asyncio.current_task():
                canal.tache_spectacle = None

    def _payload_debut_spectateur(self, partie: PartieReseau) -> dict[str, Any]:
        session = self.parties.obtenir(partie.partie_id)
        premier = session.participants[0].joueur_id
        return {**self._payload_debut(partie, session, premier), "spectateur": True}

    def _finir_spectacle(self, partie: PartieReseau, session: SessionPartie) -> None:
        """État final puis résultat, pour ceux à qui la partie a été présentée."""
        for _, canal in self._spectateurs(partie.salon_id):
            if canal.partie_regardee != partie.partie_id:
                continue
            etat = self.parties.snapshot_spectateur(partie.partie_id, seq=1)
            canal.envoyer_en_fond(
                "snapshot",
                etat["payload"],
                partie_id=partie.partie_id,
                tick=etat["tick"],
            )
            canal.envoyer_en_fond(
                "partie_finished",
                self._payload_fin(session),
                partie_id=partie.partie_id,
                tick=session.tick,
            )
            canal.partie_regardee = None
            salon = self.salons.obtenir(partie.salon_id)
            canal.envoyer_en_fond("salon", {"salon": self.salons.public(salon)})

    @staticmethod
    def _payload_debut(
        partie: PartieReseau, session: SessionPartie, joueur_id: str
    ) -> dict[str, Any]:
        participant = session.participant(joueur_id)
        assert participant is not None
        camp = participant.camp
        return {
            "salon_id": partie.salon_id,
            "camp": camp.value,
            **parametres_partie_vers_dict(session.partie, camp),
            "graine": session.partie.seed,
            "difficulte": session.difficulte,
        }

    @staticmethod
    def _payload_fin(session: SessionPartie) -> dict[str, Any]:
        vainqueur = session.partie.vainqueur
        return {
            "vainqueur": vainqueur.value if vainqueur is not None else None,
            "egalite": vainqueur is None,
            "statistiques": {"ticks": session.tick},
            "raison": session.raison_fin or "tours_detruites",
        }

    def _servir(
        self,
        canal: CanalClient,
        partie: PartieReseau,
        joueur_id: str,
        *,
        debut: bool = False,
        reprise: bool = False,
    ) -> None:
        """Demande l'envoi à ``canal`` de ce que la partie lui doit.

        Un seul service tourne par canal. Pendant qu'il envoie (client lent),
        les demandes suivantes se fondent en une seule : le client reçoit
        ensuite l'état *le plus récent*, jamais une file de snapshots périmés.
        """
        if debut or reprise:
            canal.presente = True
        canal.snapshot_demande = True
        if canal.tache_service is None or canal.tache_service.done():
            canal.tache_service = self._lancer_en_fond(
                self._servir_canal(
                    canal, partie, joueur_id, debut=debut, reprise=reprise
                )
            )

    async def _servir_canal(
        self,
        canal: CanalClient,
        partie: PartieReseau,
        joueur_id: str,
        *,
        debut: bool,
        reprise: bool,
    ) -> None:
        try:
            if debut:
                session = self.parties.obtenir(partie.partie_id)
                await canal.envoyer(
                    "debut_partie",
                    self._payload_debut(partie, session, joueur_id),
                    partie_id=partie.partie_id,
                )
            while canal.snapshot_demande:
                canal.snapshot_demande = False
                session = await self._envoyer_snapshot(
                    canal, partie, joueur_id, reprise=reprise
                )
                reprise = False
                self._constater_fin(partie, session, sauf=canal)
                if partie.terminee and joueur_id in partie.fin_a_livrer:
                    await canal.envoyer(
                        "partie_finished",
                        self._payload_fin(session),
                        partie_id=partie.partie_id,
                        tick=session.tick,
                    )
                    self._fin_livree(partie, joueur_id)
                    self._annoncer_salon(canal, joueur_id)
        except ConnectionClosed:
            pass  # il se resynchronisera à son retour
        except (PartieInconnue, AccesRefuse):
            logger.warning("Partie %s introuvable pendant un envoi", partie.partie_id)
            self._clore_suivi(partie)
        except Exception:
            logger.exception("Échec du service de la partie %s", partie.partie_id)
        finally:
            if canal.tache_service is asyncio.current_task():
                canal.tache_service = None

    async def _envoyer_snapshot(
        self, canal: CanalClient, partie: PartieReseau, joueur_id: str, *, reprise: bool
    ) -> SessionPartie:
        token = partie.jetons[joueur_id]

        def construire(seq: int) -> dict[str, Any]:
            if reprise:
                return self.parties.reconnecter(partie.partie_id, token, seq=seq)
            return self.parties.snapshot(partie.partie_id, token, seq=seq)

        canal.dernier_tick_envoye = await canal.envoyer_snapshot(construire)
        return self.parties.obtenir(partie.partie_id)

    def _constater_fin(
        self,
        partie: PartieReseau,
        session: SessionPartie,
        *,
        sauf: CanalClient | None = None,
    ) -> None:
        """Si la partie vient de se terminer : conclut le salon et prévient les joueurs.

        Un duel comme un solo garde son salon (retour en attente, chacun doit se
        redéclarer prêt) et ses joueurs en sont informés.
        """
        if partie.terminee or session.partie.etat == "en_cours":
            return
        partie.terminee = True
        partie.fin_a_livrer = set(partie.joueurs)
        self.salons.conclure(partie.salon_id)
        self._finir_spectacle(partie, session)
        for joueur_id in partie.joueurs:
            joueur = self.joueurs.get(joueur_id)
            canal = joueur.canal if joueur is not None else None
            if canal is not None and canal is not sauf and canal.presente:
                self._servir(canal, partie, joueur_id)

    def _fin_livree(self, partie: PartieReseau, joueur_id: str) -> None:
        partie.fin_a_livrer.discard(joueur_id)
        if self._partie_du_joueur.get(joueur_id) == partie.partie_id:
            del self._partie_du_joueur[joueur_id]
        if not partie.fin_a_livrer:
            self._parties_reseau.pop(partie.partie_id, None)

    def _annoncer_salon(self, canal: CanalClient, joueur_id: str) -> None:
        """Après la fin de sa partie, un joueur apprend que son salon l'attend.

        Il le sait ainsi à l'instant où il lit le résultat, même s'il était
        déconnecté à la fin et ne revient que plus tard.
        """
        salon = self.salons.salon_du_joueur(joueur_id)
        if salon is not None and salon.statut == "attente":
            canal.envoyer_en_fond("salon", {"salon": self.salons.public(salon)})

    def _clore_suivi(self, partie: PartieReseau) -> None:
        """La session a disparu du gestionnaire : on oublie la partie et on conclut le salon."""
        self._parties_reseau.pop(partie.partie_id, None)
        for joueur_id in partie.joueurs:
            if self._partie_du_joueur.get(joueur_id) == partie.partie_id:
                del self._partie_du_joueur[joueur_id]
        if not partie.terminee:
            partie.terminee = True
            salon = self.salons.conclure(partie.salon_id)
            if salon.statut == "attente":  # aucune fin ne sera livrée : on prévient
                self._diffuser_salon(salon)

    def _oublier_joueur(self, joueur_id: str) -> None:
        """Un joueur est purgé : plus rien à lui livrer."""
        partie = self._partie_du(joueur_id)
        if partie is not None:
            partie.fin_a_livrer.discard(joueur_id)
            self._fin_livree(partie, joueur_id)

    def _suspendre_partie(self, joueur: Joueur) -> None:
        """Le joueur n'est plus joignable : sa partie est suspendue aussitôt."""
        partie = self._partie_du(joueur.joueur_id)
        if partie is None or partie.terminee:
            return
        try:
            self.parties.marquer_connecte(
                partie.partie_id, partie.jetons[joueur.joueur_id], False
            )
        except (PartieInconnue, AccesRefuse):
            logger.warning(
                "Suspension impossible : partie %s introuvable", partie.partie_id
            )

    # --- Pont thread de simulation -> boucle asyncio -------------------

    def _sur_tick(self, _gestionnaire: GestionnaireParties) -> None:
        """Appelé par le thread de simulation après chaque pas : ne fait que prévenir.

        Aucune socket n'est touchée ici (elles appartiennent à la boucle
        asyncio) et rien n'attend les clients : un client lent ne ralentit
        pas la simulation.
        """
        loop = self._loop
        if loop is None:
            return
        try:
            loop.call_soon_threadsafe(self._verifier_parties)
        except RuntimeError:  # boucle fermée : le serveur s'arrête
            pass

    def _verifier_parties(self) -> None:
        """Dans la boucle asyncio : diffuse les nouveaux états, constate les fins."""
        for partie in list(self._parties_reseau.values()):
            try:
                session = self.parties.obtenir(partie.partie_id)
            except PartieInconnue:
                self._clore_suivi(partie)
                continue
            # Avant le snapshot du tick : un client apprend l'issue de sa pose
            # avant de voir son effet.
            self._livrer_resultats_poses(partie, session)
            self._constater_fin(partie, session)
            if partie.terminee:
                continue
            for joueur_id, ecran in self._spectateurs(partie.salon_id):
                if (
                    ecran.partie_regardee != partie.partie_id
                    or ecran.dernier_tick_envoye != session.tick
                ):
                    self._servir_spectateur(ecran, joueur_id)
            for joueur_id in partie.joueurs:
                joueur = self.joueurs.get(joueur_id)
                canal = joueur.canal if joueur is not None else None
                if (
                    canal is not None
                    and canal.presente
                    and canal.dernier_tick_envoye != session.tick
                ):
                    self._servir(canal, partie, joueur_id)

    # --- Messages de jeu ------------------------------------------------

    @staticmethod
    def _corps_action_result(
        action_id: str, resultat: ResultatAction, applied_tick: int | None
    ) -> dict[str, Any]:
        corps: dict[str, Any] = {
            "action_id": action_id,
            "status": "accepted" if resultat.acceptee else "rejected",
        }
        if applied_tick is not None:
            corps["applied_tick"] = applied_tick
        if not resultat.acceptee:
            corps["reason"] = resultat.code[:128]
        return corps

    async def _action(
        self,
        canal: CanalClient,
        joueur: Joueur,
        partie: PartieReseau,
        payload: dict[str, Any],
    ) -> None:
        """Soumet la pose : elle est appliquée au prochain tick, son résultat part ensuite.

        Réponse immédiate seulement pour ce que le serveur sait déjà : refus de
        protocole (partie suspendue), rejeu d'une action déjà exécutée, conflit
        d'identifiant. Sinon ``action_result`` est envoyé par
        ``_livrer_resultats_poses`` après l'exécution au tick.
        """
        try:
            reponse = self.parties.programmer_poser(
                partie.partie_id,
                partie.jetons[joueur.joueur_id],
                payload["personnage"],
                payload["x"],
                payload["y"],
                client_action_id=payload["action_id"],
            )
        except (PartieInconnue, AccesRefuse):
            await canal.refuser(
                "action", "partie_inconnue", "Cette partie n'existe plus."
            )
            return
        if reponse.conflit:
            # Refus métier : la connexion reste ouverte, rien n'a été exécuté.
            await canal.refuser(
                "action",
                "action_id_reutilise",
                "Cet action_id a déjà servi pour une autre action.",
            )
            return
        if reponse.en_attente or reponse.resultat is None:
            return  # l'action_result partira après le prochain tick
        corps = self._corps_action_result(
            payload["action_id"], reponse.resultat, reponse.applied_tick
        )
        await canal.envoyer(
            "action_result",
            corps,
            partie_id=partie.partie_id,
            tick=reponse.applied_tick,
        )

    def _livrer_resultats_poses(
        self, partie: PartieReseau, session: SessionPartie
    ) -> None:
        """Envoie à chaque joueur l'issue de ses poses exécutées au dernier tick.

        Un joueur absent (déconnecté) ne reçoit rien : à son retour, renvoyer
        son ``action_id`` redonne le résultat mémorisé. Les poses sans
        identifiant (client local) ne passent jamais par le réseau.
        """
        for pose in session.retirer_poses_executees():
            if pose.client_action_id is None:
                continue
            joueur = self.joueurs.get(pose.joueur_id)
            canal = joueur.canal if joueur is not None else None
            if canal is None:
                continue
            canal.envoyer_en_fond(
                "action_result",
                self._corps_action_result(
                    pose.client_action_id, pose.resultat, pose.applied_tick
                ),
                partie_id=partie.partie_id,
                tick=pose.applied_tick,
            )

    async def _reaction(
        self,
        canal: CanalClient,
        joueur: Joueur,
        partie: PartieReseau,
        payload: dict[str, Any],
    ) -> None:
        """Diffuse une réaction non intrusive à l'autre participant, avec délai anti-spam."""
        maintenant = time.monotonic()
        precedente = self._dernieres_reactions.get(joueur.joueur_id, -10.0)
        if maintenant - precedente < 1.0:
            return
        self._dernieres_reactions[joueur.joueur_id] = maintenant
        pseudo = joueur.pseudo
        for identifiant in partie.joueurs:
            if identifiant == joueur.joueur_id:
                continue
            destinataire = self.joueurs.get(identifiant)
            if destinataire is None or destinataire.canal is None:
                continue
            destinataire.canal.envoyer_en_fond(
                "game_event",
                {
                    "event_type": "reaction",
                    "data": {"reaction": payload["reaction"], "pseudo": pseudo},
                },
                partie_id=partie.partie_id,
                tick=0,
            )

    async def _resync_request(
        self,
        canal: CanalClient,
        joueur: Joueur,
        partie: PartieReseau,
        payload: dict[str, Any],
    ) -> None:
        # Les valeurs du client sont informatives : la réponse est un snapshot complet ordinaire.
        self._servir(canal, partie, joueur.joueur_id)

    async def _abandonner(
        self,
        canal: CanalClient,
        joueur: Joueur,
        partie: PartieReseau,
        payload: dict[str, Any],
    ) -> None:
        try:
            self.parties.abandonner(partie.partie_id, partie.jetons[joueur.joueur_id])
        except (PartieInconnue, AccesRefuse):
            await canal.refuser(
                "abandonner", "partie_inconnue", "Cette partie n'existe plus."
            )
            return
        self._verifier_parties()  # fin immédiate : snapshot final et partie_finished

    # ------------------------------------------------------------------
    # Tâches détachées
    # ------------------------------------------------------------------

    def _lancer_en_fond(
        self, coroutine: Coroutine[Any, Any, None]
    ) -> asyncio.Task[None] | None:
        try:
            asyncio.get_running_loop()
        except RuntimeError:  # aucune boucle : aucune connexion à servir
            coroutine.close()
            return None
        tache = asyncio.create_task(coroutine)
        self._taches_fond.add(tache)
        tache.add_done_callback(self._taches_fond.discard)
        return tache

    def _fermer_en_fond(self, ws: ServerConnection, code: int, raison: str) -> None:
        """Ferme ``ws`` sans bloquer l'appelant.

        L'ancienne connexion d'un joueur qui reprend sa session est souvent à
        moitié morte (changement de réseau) : sa poignée de main de fermeture
        peut durer jusqu'à ``close_timeout`` et ne doit pas retarder la nouvelle.
        """
        self._lancer_en_fond(self._fermer_silencieusement(ws, code, raison))

    @staticmethod
    async def _fermer_silencieusement(
        ws: ServerConnection, code: int, raison: str
    ) -> None:
        try:
            await ws.close(code=code, reason=raison)
        except Exception:
            logger.debug("Fermeture de la connexion remplacée en erreur", exc_info=True)
