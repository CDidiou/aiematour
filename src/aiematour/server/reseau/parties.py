"""Parties en réseau : démarrage, diffusion des états, actions, spectateurs, fin."""

from __future__ import annotations

import asyncio
import logging
import time
from collections.abc import Awaitable, Callable, Coroutine
from dataclasses import dataclass, field
from typing import Any

from websockets.exceptions import ConnectionClosed

from aiematour.server.engine.rules import ResultatAction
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
from aiematour.server.reseau.canal import CanalClient
from aiematour.server.reseau.joueurs import Joueur, RegistreJoueurs
from aiematour.server.reseau.salons import DiffuseurSalons
from aiematour.server.resultats import EnvoiResultats
from aiematour.server.serializer import parametres_partie_vers_dict

logger = logging.getLogger(__name__)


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
    # Comptes des joueurs, retenus au départ : un joueur peut être purgé ensuite.
    comptes: dict[str, str] = field(default_factory=dict)


HandlerPartie = Callable[
    [CanalClient, Joueur, PartieReseau, dict[str, Any]], Awaitable[None]
]
LanceurTache = Callable[[Coroutine[Any, Any, None]], "asyncio.Task[None] | None"]


class DiffusionParties:
    def __init__(
        self,
        *,
        parties: GestionnaireParties,
        salons: GestionnaireSalons,
        registre: RegistreJoueurs,
        diffuseur: DiffuseurSalons,
        lancer_en_fond: LanceurTache,
        resultats: EnvoiResultats | None = None,
    ) -> None:
        self.parties = parties
        self.salons = salons
        self.registre = registre
        self.diffuseur = diffuseur
        self._lancer_en_fond = lancer_en_fond
        self.resultats = resultats
        self.parties_reseau: dict[str, PartieReseau] = {}
        self.partie_du_joueur: dict[str, str] = {}
        self._dernieres_reactions: dict[str, float] = {}
        # Opérations de jeu : le joueur doit être dans la partie désignée.
        self.handlers: dict[str, HandlerPartie] = {
            "action": self._action,
            "reaction": self._reaction,
            "resync_request": self._resync_request,
            "abandonner": self._abandonner,
        }

    def partie_du(self, joueur_id: str) -> PartieReseau | None:
        partie_id = self.partie_du_joueur.get(joueur_id)
        return self.parties_reseau.get(partie_id) if partie_id else None

    def creer_partie(self, salon: SalonInterne) -> PartieReseau:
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
        for joueur_id in partie.joueurs:
            joueur = self.registre.joueurs.get(joueur_id)
            if joueur is not None and joueur.compte_id is not None:
                partie.comptes[joueur_id] = joueur.compte_id
        self.parties_reseau[partie.partie_id] = partie
        for joueur_id in partie.joueurs:
            self.partie_du_joueur[joueur_id] = partie.partie_id
        return partie

    def lancer_partie(self, partie: PartieReseau) -> None:
        """Présente la partie à chaque joueur : ``debut_partie`` puis snapshot."""
        for joueur_id in partie.joueurs:
            joueur = self.registre.joueurs.get(joueur_id)
            if joueur is not None and joueur.canal is not None:
                self.servir(joueur.canal, partie, joueur_id, debut=True)
            elif joueur is not None:
                self.suspendre_partie(joueur)
        for joueur_id, canal in self._spectateurs(partie.salon_id):
            self.servir_spectateur(canal, joueur_id)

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
            if (joueur := self.registre.joueurs.get(joueur_id)) is not None
            and joueur.canal is not None
        ]

    def partie_regardee(self, joueur_id: str) -> PartieReseau | None:
        """Partie en cours du salon que ce joueur regarde, s'il y en a une."""
        salon = self.salons.salon_regarde(joueur_id)
        if salon is None or salon.partie_id is None:
            return None
        partie = self.parties_reseau.get(salon.partie_id)
        return None if partie is None or partie.terminee else partie

    def servir_spectateur(self, canal: CanalClient, joueur_id: str) -> None:
        """Comme ``servir`` : des demandes rapprochées se fondent en une seule."""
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
                partie = self.partie_regardee(joueur_id)
                if partie is None:
                    continue
                if canal.partie_regardee != partie.partie_id:
                    canal.partie_regardee = partie.partie_id
                    await canal.envoyer(
                        "debut_partie",
                        self._payload_debut_spectateur(partie),
                        partie_id=partie.partie_id,
                    )
                    if self.partie_regardee(joueur_id) is not partie:
                        continue

                def construire(
                    seq: int, partie_id: str = partie.partie_id
                ) -> dict[str, Any]:
                    return self.parties.snapshot_spectateur(partie_id, seq=seq)

                canal.dernier_tick_envoye = await canal.envoyer_snapshot(construire)
        except ConnectionClosed:
            pass
        except PartieInconnue:
            pass  # ``verifier_parties`` clôt le suivi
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
            "raison": session.raison_fin
            or session.partie.raison_fin
            or "tours_detruites",
        }

    def servir(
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
        self._deposer_resultat(partie, session)
        self._finir_spectacle(partie, session)
        for joueur_id in partie.joueurs:
            joueur = self.registre.joueurs.get(joueur_id)
            canal = joueur.canal if joueur is not None else None
            if canal is not None and canal is not sauf and canal.presente:
                self.servir(canal, partie, joueur_id)

    def _deposer_resultat(self, partie: PartieReseau, session: SessionPartie) -> None:
        """Seuls les duels entre deux comptes différents comptent."""
        if self.resultats is None or session.mode != "duel":
            return
        comptes = {
            p.camp: partie.comptes.get(p.joueur_id) for p in session.participants
        }
        premier, second = comptes.values()
        if premier is None or second is None or premier == second:
            return
        vainqueur, interrompu = session.partie.vainqueur, None
        fin = "abandon" if session.raison_fin == "abandon" else "tours_detruites"
        if session.camp_interrompu is not None:
            fin, interrompu = "interruption", comptes[session.camp_interrompu]
            vainqueur = None
        try:
            self.resultats.deposer(
                partie_id=partie.partie_id,
                termine_a=int(time.time()),
                duree_ticks=session.tick,
                fin=fin,
                joueurs=(premier, second),
                vainqueur=None if vainqueur is None else comptes[vainqueur],
                interrompu=interrompu,
            )
        except OSError:
            # La partie se termine quand même pour les joueurs.
            logger.exception(
                "Résultat de la partie %s non enregistré", partie.partie_id
            )

    def _fin_livree(self, partie: PartieReseau, joueur_id: str) -> None:
        partie.fin_a_livrer.discard(joueur_id)
        if self.partie_du_joueur.get(joueur_id) == partie.partie_id:
            del self.partie_du_joueur[joueur_id]
        if not partie.fin_a_livrer:
            self.parties_reseau.pop(partie.partie_id, None)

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
        self.parties_reseau.pop(partie.partie_id, None)
        for joueur_id in partie.joueurs:
            if self.partie_du_joueur.get(joueur_id) == partie.partie_id:
                del self.partie_du_joueur[joueur_id]
        if not partie.terminee:
            partie.terminee = True
            salon = self.salons.conclure(partie.salon_id)
            if salon.statut == "attente":  # aucune fin ne sera livrée : on prévient
                self.diffuseur.diffuser(salon)

    def oublier_joueur(self, joueur_id: str) -> None:
        """Un joueur est purgé : plus rien à lui livrer."""
        partie = self.partie_du(joueur_id)
        if partie is not None:
            partie.fin_a_livrer.discard(joueur_id)
            self._fin_livree(partie, joueur_id)

    def suspendre_partie(self, joueur: Joueur) -> None:
        """Le joueur n'est plus joignable : sa partie est suspendue aussitôt."""
        partie = self.partie_du(joueur.joueur_id)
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

    def verifier_parties(self) -> None:
        """Dans la boucle asyncio : diffuse les nouveaux états, constate les fins."""
        for partie in list(self.parties_reseau.values()):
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
                    self.servir_spectateur(ecran, joueur_id)
            for joueur_id in partie.joueurs:
                joueur = self.registre.joueurs.get(joueur_id)
                canal = joueur.canal if joueur is not None else None
                if (
                    canal is not None
                    and canal.presente
                    and canal.dernier_tick_envoye != session.tick
                ):
                    self.servir(canal, partie, joueur_id)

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
            joueur = self.registre.joueurs.get(pose.joueur_id)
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
            destinataire = self.registre.joueurs.get(identifiant)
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
        self.servir(canal, partie, joueur.joueur_id)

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
        self.verifier_parties()  # fin immédiate : snapshot final et partie_finished
