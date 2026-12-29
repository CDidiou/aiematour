"""Identité d'un joueur : connexion, reprise, déconnexion, expiration."""

from __future__ import annotations

import logging
import secrets
import uuid
from collections.abc import Callable
from typing import Any

from websockets.asyncio.server import ServerConnection

from aiematour.server.lobby_manager import GestionnaireSalons
from aiematour.server.reseau.canal import CanalClient
from aiematour.server.reseau.joueurs import Joueur, RegistreJoueurs
from aiematour.server.reseau.parties import DiffusionParties
from aiematour.server.reseau.salons import DiffuseurSalons

logger = logging.getLogger(__name__)

# Code de fermeture (plage privée 4000-4999) envoyé à une connexion remplacée par
# une reprise de session : le client sait qu'il ne doit pas se reconnecter en boucle.
CODE_CONNEXION_REMPLACEE = 4001


class Identification:
    def __init__(
        self,
        *,
        registre: RegistreJoueurs,
        salons: GestionnaireSalons,
        diffuseur: DiffuseurSalons,
        diffusion: DiffusionParties,
        horloge: Callable[[], float],
        delai_reconnexion_s: int,
        fermer_en_fond: Callable[[ServerConnection, int, str], None],
    ) -> None:
        self.registre = registre
        self.salons = salons
        self.diffuseur = diffuseur
        self.diffusion = diffusion
        self._horloge = horloge
        self.delai_reconnexion_s = delai_reconnexion_s
        self._fermer_en_fond = fermer_en_fond

    async def connexion(self, canal: CanalClient, payload: dict[str, Any]) -> bool:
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
            candidat = self.registre.joueurs.get(self.registre.jetons.get(token, ""))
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
            self.registre.jetons.pop(token, None)
            joueur.jeton = secrets.token_urlsafe(32)
            joueur.expire_a = None
            remplacee = joueur.websocket
        else:
            jid = uuid.uuid4().hex
            joueur = Joueur(jid, payload["pseudo"], secrets.token_urlsafe(32))
            self.registre.joueurs[jid] = joueur
        joueur.canal = canal
        canal.joueur = joueur
        canal.connexion.associer_joueur(joueur.joueur_id)
        self.registre.jetons[joueur.jeton] = joueur.joueur_id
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
            partie = self.diffusion.partie_du(joueur.joueur_id)
            if partie is not None:
                # Joueur en partie : snapshot complet avant que la simulation
                # reprenne. Son salon lui sera annoncé à la fin de la partie.
                self.diffusion.servir(canal, partie, joueur.joueur_id, reprise=True)
            else:
                # Joueur au salon : il retrouve le sien tel qu'il est maintenant,
                # il n'a pas vu ce qui a changé pendant son absence.
                salon = self.salons.salon_du_joueur(
                    joueur.joueur_id
                ) or self.salons.salon_regarde(joueur.joueur_id)
                if salon is not None:
                    await canal.envoyer("salon", {"salon": self.salons.public(salon)})
                    self.diffusion.servir_spectateur(canal, joueur.joueur_id)
        return True

    def liaison_perdue(self, joueur: Joueur) -> None:
        """La connexion actuelle du joueur est fermée : le délai de reprise court."""
        joueur.canal = None
        joueur.expire_a = self._horloge() + self.delai_reconnexion_s
        # Un joueur absent n'est plus disponible : son « prêt » ne tient plus,
        # et l'autre joueur doit le savoir.
        salon = self.salons.annuler_pret(joueur.joueur_id)
        if salon is not None:
            self.diffuseur.diffuser(salon)
        self.diffusion.suspendre_partie(joueur)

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
        for joueur in list(self.registre.joueurs.values()):
            if joueur.expire_a is None or maintenant < joueur.expire_a:
                continue
            salon = self.salons.salon_du_joueur(joueur.joueur_id)
            if salon is not None and salon.statut == "en_cours":
                continue
            salon_quitte = self.salons.quitter(joueur.joueur_id)
            self.registre.jetons.pop(joueur.jeton, None)
            del self.registre.joueurs[joueur.joueur_id]
            purges.append(joueur.joueur_id)
            logger.info("Joueur %s expiré (reprise non effectuée)", joueur.joueur_id)
            self.diffusion.oublier_joueur(joueur.joueur_id)
            if salon_quitte is not None:
                self.diffuseur.diffuser(salon_quitte)
        return purges
