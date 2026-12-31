"""Transport WebSocket asyncio : cycle de vie du serveur, connexions, aiguillage."""

from __future__ import annotations

import asyncio
import logging
import time
from collections.abc import Callable
from contextlib import suppress
from typing import Any

from websockets.asyncio.server import ServerConnection, serve
from websockets.exceptions import ConnectionClosed

from aiematour.common.protocol import ErreurProtocole, decoder_message
from aiematour.server.connection_manager import GestionnaireConnexions
from aiematour.server.game_loop import BoucleServeur
from aiematour.server.game_manager import GestionnaireParties
from aiematour.server.lobby_manager import GestionnaireSalons
from aiematour.server.protection import ControleAcces, Limiteur
from aiematour.server.reseau.admission import Admission
from aiematour.server.reseau.canal import CanalClient
from aiematour.server.reseau.identification import (
    CODE_CONNEXION_REMPLACEE,
    Identification,
)
from aiematour.server.reseau.joueurs import Joueur, RegistreJoueurs
from aiematour.server.reseau.parties import DiffusionParties, PartieReseau
from aiematour.server.reseau.salons import DiffuseurSalons, OperationsSalons
from aiematour.server.reseau.taches import TachesDeFond
from aiematour.server.reseau.tickets import VerificateurTickets
from aiematour.server.resultats import EnvoiResultats
from aiematour.version import VERSION_SERVEUR

__all__ = [
    "CODE_CONNEXION_REMPLACEE",
    "RAISON_DUREE_MAX",
    "RAISON_INACTIVITE",
    "CanalClient",
    "Joueur",
    "PartieReseau",
    "ServeurWebSocket",
]

logger = logging.getLogger(__name__)

RAISON_INACTIVITE = "inactivite"
RAISON_DUREE_MAX = "duree_max"

# Temps laissé après ``welcome`` pour présenter un ticket ou un jeton de reprise.
DELAI_CONNEXION_S = 10.0


def verificateur_par_defaut() -> VerificateurTickets:
    """Sans clé publique, aucun ticket n'est accepté."""
    return VerificateurTickets("maison", {})


class ServeurWebSocket:
    """Serveur V1 : écoute, fait vivre les connexions et confie chaque message."""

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
        tickets: VerificateurTickets | None = None,
        delai_connexion_s: float = DELAI_CONNEXION_S,
        acces: ControleAcces | None = None,
        messages_max_par_s: int | None = None,
        parties_max: int | None = None,
        connexions_max: int | None = None,
        spectateurs_max: int = 8,
        invites_acceptes: bool = True,
        connexions_invitees_max: int = 4,
        resultats: EnvoiResultats | None = None,
    ) -> None:
        self.host, self.port = host, port
        self.delai_connexion_s = delai_connexion_s
        self.messages_max_par_s = messages_max_par_s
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
        self.connexions = GestionnaireConnexions()
        self.salons = GestionnaireSalons(spectateurs_max=spectateurs_max)
        # Parties : la simulation tourne dans le thread de ``boucle`` ; ce thread
        # ne touche jamais une socket, il prévient la boucle asyncio (§ sur_tick).
        self.parties = parties or GestionnaireParties(
            delai_reconnexion_secondes=float(delai_reconnexion_s), horloge=self._horloge
        )
        self.boucle = BoucleServeur(self.parties, sur_tick=self._sur_tick)
        self._loop: asyncio.AbstractEventLoop | None = None
        self._server: Any = None

        # Les réglages que l'on peut changer après la construction sont lus à
        # travers une fonction, pour que chaque composant voie la valeur courante.
        def triche() -> bool:
            return self.triche_autorisee

        self._taches = TachesDeFond()
        self._admission = Admission(
            # Par défaut : réseau local libre, extérieur refusé.
            acces=acces or ControleAcces(),
            connexions_max=connexions_max,
            triche_autorisee=triche,
            invites_acceptes=invites_acceptes,
            connexions_invitees_max=connexions_invitees_max,
        )
        registre = RegistreJoueurs()
        diffuseur = DiffuseurSalons(self.salons, registre)
        self._diffusion = DiffusionParties(
            parties=self.parties,
            salons=self.salons,
            registre=registre,
            diffuseur=diffuseur,
            lancer_en_fond=self._taches.lancer,
            resultats=resultats,
        )
        self.resultats = resultats
        self._operations_salons = OperationsSalons(
            salons=self.salons,
            diffuseur=diffuseur,
            diffusion=self._diffusion,
            parties_max=parties_max,
            triche_autorisee=triche,
        )
        self._identification = Identification(
            registre=registre,
            salons=self.salons,
            diffuseur=diffuseur,
            diffusion=self._diffusion,
            horloge=self._horloge,
            delai_reconnexion_s=delai_reconnexion_s,
            fermer_en_fond=lambda ws, code, raison: self._fermer_en_fond(
                ws, code, raison
            ),
            tickets=tickets or verificateur_par_defaut(),
            admission=self._admission,
        )
        # Vues en lecture sur l'état des composants (mêmes objets).
        self.joueurs = registre.joueurs
        self._jetons = registre.jetons
        self._parties_reseau = self._diffusion.parties_reseau
        self._partie_du_joueur = self._diffusion.partie_du_joueur
        self._taches_fond = self._taches.en_cours

    # ------------------------------------------------------------------
    # Cycle de vie du serveur
    # ------------------------------------------------------------------

    @property
    def port_effectif(self) -> int:
        """Port réellement écouté : celui du système si le port demandé est 0."""
        if self._server is None:
            return self.port
        return int(self._server.sockets[0].getsockname()[1])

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
            "Serveur %s version %s à l'écoute sur %s:%s",
            self.nom_serveur,
            VERSION_SERVEUR,
            self.host,
            self.port_effectif,
        )
        self._loop = asyncio.get_running_loop()
        self._tache_expiration = asyncio.create_task(self._boucle_expiration())
        self.boucle.demarrer()
        if self.resultats is not None:
            # Annulée avec les autres tâches de fond ; la file reste sur disque.
            self._taches.lancer(self.resultats.envoyer_sans_fin())
        if pret is not None:
            pret(self.host, self.port_effectif)
        try:
            await self._evenement_arret.wait()
        finally:
            await self._arreter_taches()
            await asyncio.to_thread(self.boucle.arreter)
            self._server.close()
            await self._server.wait_closed()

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
        return self._identification.expirer_joueurs()

    # ------------------------------------------------------------------
    # Une connexion : handshake, boucle de réception, déconnexion
    # ------------------------------------------------------------------

    async def _gerer_client(self, ws: ServerConnection) -> None:
        self._loop = asyncio.get_running_loop()
        canal = CanalClient(ws, self.connexions.creer())
        self._connexions_ouvertes += 1
        self._vide_depuis = None
        admis = False
        garde: asyncio.Task[None] | None = None
        try:
            if not await self._admission.handshake(canal):
                return
            admis = True
            self._admission.joueurs_admis += 1
            garde = asyncio.create_task(self._exiger_connexion(canal))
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
                    await self._admission.exclure(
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
            if garde is not None:
                garde.cancel()
            self._deconnecter(canal)
            canal.fermer()
            self._connexions_ouvertes -= 1
            if admis:
                self._admission.joueurs_admis -= 1
            if self._connexions_ouvertes == 0:
                self._vide_depuis = self._horloge()

    async def _exiger_connexion(self, canal: CanalClient) -> None:
        """Libère la place d'un client qui ne se présente pas."""
        await asyncio.sleep(self.delai_connexion_s)
        if canal.joueur is not None:
            return
        with suppress(ConnectionClosed):
            await canal.envoyer(
                "error",
                {
                    "code": "delai_connexion_depasse",
                    "message": "Aucune connexion reçue à temps.",
                },
            )
            # Le temps de recevoir le motif ; annulé si le client ferme avant.
            await asyncio.sleep(1.0)
            await canal.ws.close(code=1008, reason="delai_connexion_depasse")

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
            self._identification.liaison_perdue(joueur)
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
            return await self._identification.connexion(canal, payload)
        if typ == "ping":
            await canal.envoyer("pong", payload)
            return True
        joueur = canal.joueur
        if joueur is None:
            await canal.refuser(
                typ, "non_identifie", "Identifiez-vous avant cette opération."
            )
            return True
        handler = self._operations_salons.handlers.get(typ)
        if handler is not None:
            await handler(canal, joueur, payload)
        elif typ in self._diffusion.handlers:
            partie = self._diffusion.partie_du(joueur.joueur_id)
            regardee = self._diffusion.partie_regardee(joueur.joueur_id)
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
                await self._diffusion.handlers[typ](canal, joueur, partie, payload)
        else:
            await canal.refuser(
                typ, "operation_non_supportee", "Opération non prise en charge."
            )
        return True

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
        self._diffusion.verifier_parties()

    def _fermer_en_fond(self, ws: ServerConnection, code: int, raison: str) -> None:
        self._taches.fermer_en_fond(ws, code, raison)
