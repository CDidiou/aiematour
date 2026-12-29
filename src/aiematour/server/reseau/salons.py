"""Opérations de salon et annonce de leur état."""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from typing import TYPE_CHECKING, Any

from aiematour.server.lobby_manager import (
    GestionnaireSalons,
    SalonErreur,
    SalonInterne,
)
from aiematour.server.reseau.canal import CanalClient
from aiematour.server.reseau.joueurs import Joueur, RegistreJoueurs

if TYPE_CHECKING:
    from aiematour.server.reseau.parties import DiffusionParties

# Capacité d'un salon : deux joueurs ; les spectateurs sont comptés à part.
CAPACITE_SALON = 2

HandlerSalon = Callable[[CanalClient, Joueur, dict[str, Any]], Awaitable[None]]


class DiffuseurSalons:
    """Annonce l'état d'un salon à ceux qui y sont."""

    def __init__(self, salons: GestionnaireSalons, registre: RegistreJoueurs) -> None:
        self.salons = salons
        self.registre = registre

    def diffuser(self, salon: SalonInterne, *, sauf: str | None = None) -> None:
        """Notifie l'état courant du salon à ses joueurs et spectateurs connectés.

        ``sauf`` écarte l'auteur du changement, qui reçoit déjà sa réponse. L'état
        est figé à l'instant du changement ; l'envoi, lui, ne bloque personne :
        un client lent ne retarde ni l'auteur ni les autres participants.
        """
        presents = [p.joueur_id for p in salon.participants] + salon.spectateurs
        for joueur_id in presents:
            if joueur_id == sauf:
                continue
            joueur = self.registre.joueurs.get(joueur_id)
            if joueur is not None and joueur.canal is not None:
                joueur.canal.envoyer_en_fond(
                    "salon", {"salon": self.salons.public(salon)}
                )


class OperationsSalons:
    """Messages de salon d'un joueur identifié."""

    def __init__(
        self,
        *,
        salons: GestionnaireSalons,
        diffuseur: DiffuseurSalons,
        diffusion: DiffusionParties,
        parties_max: int | None,
        triche_autorisee: Callable[[], bool],
    ) -> None:
        self.salons = salons
        self.diffuseur = diffuseur
        self.diffusion = diffusion
        self.parties_max = parties_max
        self._triche_autorisee = triche_autorisee
        self.handlers: dict[str, HandlerSalon] = {
            "lister_salons": self._lister_salons,
            "creer_salon": self._creer_salon,
            "rejoindre_salon": self._rejoindre_salon,
            "regarder_salon": self._regarder_salon,
            "pret": self._pret,
            "quitter_salon": self._quitter_salon,
        }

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
            and not self._triche_autorisee()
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
                compte=joueur.compte,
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
                joueur.joueur_id,
                joueur.pseudo,
                payload["salon_id"],
                compte=joueur.compte,
            )
        except SalonErreur as exc:
            await canal.refuser(
                "rejoindre_salon", str(exc), "Impossible de rejoindre ce salon."
            )
            return
        self.diffuseur.diffuser(salon, sauf=joueur.joueur_id)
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
        self.diffuseur.diffuser(salon, sauf=joueur.joueur_id)
        await canal.envoyer("salon", {"salon": self.salons.public(salon)})
        # Partie déjà commencée : elle est présentée aussitôt.
        self.diffusion.servir_spectateur(canal, joueur.joueur_id)

    async def _pret(
        self, canal: CanalClient, joueur: Joueur, payload: dict[str, Any]
    ) -> None:
        if self.parties_max is not None and self.parties_max <= sum(
            not partie.terminee for partie in self.diffusion.parties_reseau.values()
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
        partie = (
            self.diffusion.creer_partie(salon)
            if self.salons.peut_demarrer(salon)
            else None
        )
        self.diffuseur.diffuser(salon, sauf=joueur.joueur_id)
        await canal.envoyer("salon", {"salon": self.salons.public(salon)})
        if partie is not None:
            self.diffusion.lancer_partie(partie)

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
        self.diffuseur.diffuser(salon, sauf=joueur.joueur_id)
        await canal.envoyer("salon", {"salon": self.salons.public(salon)})
