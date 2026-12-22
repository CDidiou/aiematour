"""Session réseau côté client : solo et duel, salon, partie et retour.

Une ``SessionDuel`` porte tout le parcours d'un joueur, d'un bout à l'autre, avec
**une seule** liaison au serveur et donc une seule identité. Le client n'héberge
rien : il se connecte à un serveur déjà lancé (adresse et port saisis). Trois
parcours, qui diffèrent seulement par ce qui suit la connexion :

* *solo* : créer le salon solo et se déclarer prêt à la première entrée ;
* *créer* (duel) : créer le salon, dont le serveur donne le code, et attendre le
  second joueur ;
* *rejoindre* (duel) : entrer dans le salon dont on connaît le code, ou, sans
  code, choisir dans la liste des salons ouverts du serveur.

Pour *solo* et *créer*, un serveur qui ne répond pas encore n'est pas une erreur :
la session attend (``attend_serveur``) et réessaie jusqu'à ce que le joueur lance
son serveur ou annule. Pour *rejoindre*, l'adresse a été saisie à la main : un
serveur injoignable est une erreur à corriger.

Ensuite : au salon, on se déclare prêt et le serveur démarre la partie quand tous
le sont ; en partie, un ``PartieClient`` (``PartieReseau``) joue sur la même
liaison ; à la fin, le salon est conservé et on y revient (« quitter la partie »)
pour rejouer ; « quitter le salon » ferme la session. Le serveur continue
d'écouter : le client ne le lance ni ne l'arrête jamais.

Comme ``PartieClient``, la session ne bloque jamais : la boucle graphique appelle
``mettre_a_jour`` à chaque image et lit l'état (``phase``, ``salon``, ``message``…).
Elle seule consomme la liaison ; la partie n'y voit que les messages de jeu.

Elle ne sait rien de Pygame.
"""

from __future__ import annotations

import logging
from collections import deque
from collections.abc import Callable
from dataclasses import dataclass
from enum import Enum
from typing import Any, Protocol

from aiematour.client.game_client import (
    EtatConnexion,
    PartieClient,
    StatutConnexion,
)
from aiematour.client.link import (
    Evenement,
    LiaisonReprise,
    LiaisonServeur,
    MessageRecu,
    ParametresLiaison,
    RuptureSequence,
)
from aiematour.client.network_game import PartieReseau
from aiematour.common.reactions import REACTIONS

log = logging.getLogger(__name__)

DELAI_REPONSE_S = 8.0  # le serveur doit répondre à une demande de salon dans ce délai
DELAI_NOUVEL_ESSAI_SERVEUR_S = 2.0  # entre deux tentatives quand le serveur manque
INTERVALLE_LISTE_SALONS_S = 2.0  # actualisation de la liste des salons à choisir
PARCOURS_SOLO = "solo"
PARCOURS_CREER = "creer"
PARCOURS_REJOINDRE = "rejoindre"
DUREE_NOTICE_S = 4.0
SILENCE_PARTIE_SUSPENDUE_S = 1.5  # sans snapshot, la simulation est suspendue

# Le serveur n'envoie qu'un code ; le texte affiché au joueur est ici.
MESSAGES_REFUS = {
    "deja_dans_un_salon": "Vous êtes déjà dans un salon.",
    "triche_interdite": "Le mode triche n'est pas autorisé sur ce serveur.",
    "salon_complet": "Ce salon est complet : deux joueurs y sont déjà.",
    "salon_introuvable": "Ce salon n'existe plus.",
    "salon_solo_prive": "Ce salon est réservé à un seul joueur.",
    "salon_non_disponible": "Le salon n'accepte plus de changement (partie en cours).",
    "salon_non_pret": "Le salon n'est pas prêt à démarrer.",
    "pas_dans_un_salon": "Vous n'êtes dans aucun salon.",
    "partie_en_cours": "Une partie est en cours.",
    "capacite_non_supportee": "Ce serveur n'accueille que des duels à deux joueurs.",
    "mode_invalide": "Mode de partie non pris en charge par le serveur.",
    "non_identifie": "Connexion non identifiée.",
}


def texte_refus(code: str) -> str:
    return MESSAGES_REFUS.get(code, f"Demande refusée par le serveur ({code}).")


class Phase(Enum):
    CONNEXION = "connexion"  # liaison à établir, salon à créer ou à rejoindre
    CHOIX = "choix"  # rejoindre sans code : choisir dans la liste des salons ouverts
    SALON = "salon"  # au salon : attente, prêt
    PARTIE = "partie"  # une partie est en cours (ou vient de finir)
    FERMEE = "fermee"  # session terminée : ``message`` dit pourquoi


@dataclass(frozen=True, slots=True)
class JoueurSalon:
    pseudo: str
    pret: bool
    moi: bool
    camp: str | None = None


@dataclass(frozen=True, slots=True)
class SalonOuvert:
    """Un salon de duel ouvert, tel que la liste de choix l'affiche."""

    salon_id: str
    createur: str


@dataclass(frozen=True, slots=True)
class VueSalon:
    """Le salon tel que l'écran l'affiche."""

    statut: str  # "attente" | "en_cours" | "ferme"
    joueurs: tuple[JoueurSalon, ...]
    mode: str = "duel"
    salon_id: str = ""

    @property
    def complet(self) -> bool:
        attendus = 1 if self.mode == "solo" else 2
        return len(self.joueurs) >= attendus

    @property
    def moi(self) -> JoueurSalon | None:
        return next((j for j in self.joueurs if j.moi), None)

    @property
    def adversaire(self) -> JoueurSalon | None:
        return next((j for j in self.joueurs if not j.moi), None)

    @property
    def peut_se_declarer_pret(self) -> bool:
        moi = self.moi
        return (
            self.statut == "attente"
            and self.complet
            and moi is not None
            and not moi.pret
        )

    @property
    def consigne(self) -> str:
        """Ce que le joueur doit savoir ou faire maintenant."""
        moi, adversaire = self.moi, self.adversaire
        if self.statut == "en_cours":
            return "La partie démarre…"
        if self.mode == "solo":
            if moi is not None and moi.pret:
                return "Démarrage de votre partie contre l'IA…"
            return "Salon prêt. Cliquez sur « Jouer » pour lancer une partie."
        if adversaire is None:
            return "En attente d'un second joueur…"
        if moi is not None and not moi.pret:
            return "Cliquez sur « Prêt » quand vous voulez commencer."
        if not adversaire.pret:
            return f"En attente de {adversaire.pseudo}…"
        return "La partie démarre…"


def vue_salon(salon: dict[str, Any], mon_id: str | None) -> VueSalon:
    """``VueSalon`` d'un salon public reçu du serveur."""
    return VueSalon(
        statut=salon["statut"],
        mode=salon.get("mode", "duel"),
        salon_id=salon.get("salon_id", ""),
        joueurs=tuple(
            JoueurSalon(
                pseudo=p["pseudo"],
                pret=p["pret"],
                moi=mon_id is not None and p.get("joueur_id") == mon_id,
                camp=p.get("camp"),
            )
            for p in salon["participants"]
        ),
    )


class LiaisonSession(Protocol):
    """Ce que la session demande à la liaison (``LiaisonServeur`` le fournit)."""

    @property
    def statut(self) -> StatutConnexion: ...

    def envoyer(
        self,
        type_message: str,
        payload: dict[str, Any] | None = None,
        **enveloppe: Any,
    ) -> bool: ...

    def recevoir(self) -> list[Evenement]: ...

    def fermer(self) -> None: ...


class _LiaisonDePartie:
    """La liaison telle que la voit ``PartieReseau`` : seulement les messages de jeu.

    La session reste seule lectrice de la vraie liaison et range ici ce qui
    concerne la partie. ``fermer()`` ne ferme rien : la liaison survit à la
    partie, on retourne au salon.
    """

    def __init__(self, liaison: LiaisonSession) -> None:
        self._liaison = liaison
        self._evenements: deque[Evenement] = deque()

    def pousser(self, evenement: Evenement) -> None:
        self._evenements.append(evenement)

    def recevoir(self) -> list[Evenement]:
        evenements = list(self._evenements)
        self._evenements.clear()
        return evenements

    @property
    def statut(self) -> StatutConnexion:
        return self._liaison.statut

    def envoyer(
        self,
        type_message: str,
        payload: dict[str, Any] | None = None,
        **enveloppe: Any,
    ) -> bool:
        return self._liaison.envoyer(type_message, payload, **enveloppe)

    def fermer(self) -> None:
        return None


TYPES_DE_JEU = frozenset(
    {"debut_partie", "snapshot", "action_result", "game_event", "partie_finished"}
)


class SessionDuel:
    def __init__(
        self,
        *,
        pseudo: str,
        hote: str,
        port: int,
        fabrique_liaison: Callable[
            [ParametresLiaison], LiaisonSession
        ] = LiaisonServeur,
        fabrique_partie: Callable[[Any], PartieClient] = PartieReseau,
        delai_reponse_s: float = DELAI_REPONSE_S,
        parcours: str = PARCOURS_CREER,
        salon_cible: str | None = None,
        delai_nouvel_essai_serveur_s: float = DELAI_NOUVEL_ESSAI_SERVEUR_S,
        difficulte: str = "normal",
        sur_resultat: Callable[[dict[str, Any]], None] | None = None,
    ) -> None:
        """Voir ``solo``, ``creer`` et ``rejoindre``, les constructeurs à utiliser."""
        self.pseudo = pseudo
        self._hote, self._port = hote, port
        self.parcours = parcours
        self._salon_cible = salon_cible  # code connu (rejoindre), sinon liste
        self._delai_nouvel_essai_s = delai_nouvel_essai_serveur_s
        self.attend_serveur = False  # solo, créer : le serveur n'est pas encore là
        self.salons_ouverts: tuple[SalonOuvert, ...] = ()
        self.difficulte = difficulte
        self.resultat_fin: dict[str, Any] | None = None
        self._sur_resultat = sur_resultat  # solo : appelé à la fin de chaque partie
        self.triche_autorisee: bool | None = None
        self._fabrique_liaison = fabrique_liaison
        self._fabrique_partie = fabrique_partie
        self._delai_reponse_s = delai_reponse_s

        self.phase = Phase.CONNEXION
        self.message: str | None = None  # progression, ou raison de la fin
        self.erreur = False  # la session s'est terminée sur un échec
        self.salon: VueSalon | None = None
        self.notice: str | None = None  # information brève (reprise, refus)
        self.raison_fin: str | None = None  # raison de fin de la dernière partie
        self.reaction_adverse: dict[str, Any] | None = None

        self._liaison: LiaisonSession | None = None
        self._partie: PartieClient | None = None
        self._facette: _LiaisonDePartie | None = None
        self._partie_id: str | None = None
        self._fin_recue = False
        self._joueur_id: str | None = None
        self._demande_envoyee = False
        self._prochain_essai = 0.0  # attente avant de réessayer un serveur absent
        self._depuis_liste = 0.0  # depuis la dernière demande de la liste des salons
        self._attente = 0.0  # depuis la demande de salon, en secondes
        self._temps_notice = 0.0
        self._pret_envoye = False

        self.message = f"Connexion à {hote}:{port}…"
        self._ouvrir_liaison(hote, port)

    # -- Constructeurs ------------------------------------------------------------

    @classmethod
    def creer(cls, pseudo: str, hote: str, port: int, **options: Any) -> SessionDuel:
        """Duel : crée un salon sur le serveur ``hote:port`` et y attend l'adversaire."""
        return cls(
            pseudo=pseudo, hote=hote, port=port, parcours=PARCOURS_CREER, **options
        )

    @classmethod
    def rejoindre(
        cls,
        pseudo: str,
        hote: str,
        port: int,
        salon: str | None = None,
        **options: Any,
    ) -> SessionDuel:
        """Duel : rejoint le salon ``salon``, ou propose les salons ouverts si absent."""
        return cls(
            pseudo=pseudo,
            hote=hote,
            port=port,
            parcours=PARCOURS_REJOINDRE,
            salon_cible=salon or None,
            **options,
        )

    @classmethod
    def solo(
        cls,
        pseudo: str,
        hote: str = "127.0.0.1",
        port: int = 8766,
        difficulte: str = "normal",
        **options: Any,
    ) -> SessionDuel:
        """Crée automatiquement un salon solo sur un serveur déjà démarré."""
        return cls(
            pseudo=pseudo,
            hote=hote,
            port=port,
            parcours=PARCOURS_SOLO,
            difficulte=difficulte,
            **options,
        )

    # -- État lisible par l'interface --------------------------------------------

    @property
    def mode_solo(self) -> bool:
        return self.parcours == PARCOURS_SOLO

    @property
    def adresse(self) -> str:
        """Adresse du serveur (``hôte:port``), à communiquer à l'adversaire."""
        return f"{self._hote}:{self._port}"

    @property
    def connexion(self) -> StatutConnexion:
        """État de la liaison (``RECONNEXION`` : coupure en cours de reprise)."""
        if self._liaison is None:
            return StatutConnexion(EtatConnexion.CONNEXION, self.message)
        return self._liaison.statut

    @property
    def partie(self) -> PartieClient | None:
        """La partie en cours (ou finie, tant qu'on n'est pas revenu au salon)."""
        return self._partie

    @property
    def partie_terminee(self) -> bool:
        vue = self._partie.vue() if self._partie is not None else None
        return self._fin_recue or (vue is not None and vue.issue != "en_cours")

    @property
    def partie_suspendue(self) -> bool:
        """Vrai si le serveur n'envoie plus rien alors que la liaison est bonne.

        La simulation est suspendue quand l'autre joueur se déconnecte : plus de
        tick, donc plus de snapshot.
        """
        silence = getattr(self._partie, "secondes_sans_snapshot", 0.0)
        return (
            self.phase is Phase.PARTIE
            and not self.partie_terminee
            and self.connexion.etat is EtatConnexion.CONNECTEE
            and silence >= SILENCE_PARTIE_SUSPENDUE_S
        )

    # -- Actions du joueur --------------------------------------------------------

    def pret(self) -> None:
        """Se déclare prêt ; le serveur démarre la partie quand les deux le sont."""
        if (
            self.phase is not Phase.SALON
            or self.salon is None
            or not self.salon.peut_se_declarer_pret
            or self._pret_envoye
        ):
            return
        if self._envoyer("pret"):
            self._pret_envoye = True

    def choisir_salon(self, salon_id: str) -> None:
        """Rejoint un salon de la liste proposée (parcours *rejoindre* sans code)."""
        if self.phase is not Phase.CHOIX:
            return
        if self._envoyer("rejoindre_salon", {"salon_id": salon_id}):
            self.phase = Phase.CONNEXION
            self.message = "Entrée dans le salon…"
            self._attente = 0.0

    def envoyer_reaction(self, reaction: str) -> bool:
        """Envoie une réaction à l'adversaire pendant une partie réseau."""
        if (
            self.phase is not Phase.PARTIE
            or self._partie_id is None
            or reaction not in REACTIONS
        ):
            return False
        if self.mode_solo:
            return True
        return self._envoyer(
            "reaction", {"reaction": reaction}, partie_id=self._partie_id
        )

    def quitter_partie(self) -> None:
        """Quitte la partie et revient au salon.

        Une partie en cours est abandonnée (défaite) ; une partie finie est
        simplement laissée.
        """
        if self.phase is not Phase.PARTIE:
            return
        terminee = self.partie_terminee
        if not terminee and self._partie_id is not None:
            self._envoyer("abandonner", partie_id=self._partie_id)
        self._fermer_partie()
        # Solo comme duel : le salon est conservé, on peut relancer une partie
        # sans repasser par le menu. Seul « quitter le salon » ferme la session.
        self.phase = Phase.SALON
        self.message = None

    def quitter_salon(self) -> None:
        """Quitte le salon : la session se ferme ; le serveur continue d'écouter."""
        if self.phase is Phase.FERMEE:
            return
        if self.phase is Phase.PARTIE:
            self.quitter_partie()  # abandon explicite d'une partie en cours
        if self.phase is Phase.SALON and self.salon and self.salon.statut == "attente":
            self._envoyer("quitter_salon")
        self._cloturer("Salon quitté.")

    def fermer(self) -> None:
        """Ferme la session (fermeture de l'application). Idempotent."""
        self._cloturer("Session fermée.")

    # -- Boucle -------------------------------------------------------------------

    def mettre_a_jour(self, ecoule: float) -> None:
        """Fait vivre la session de ``ecoule`` secondes, sans jamais bloquer."""
        if self.phase is Phase.FERMEE:
            return
        ecoule = max(ecoule, 0.0)
        self._vieillir_notice(ecoule)
        if self._liaison is not None and self.phase is not Phase.FERMEE:
            self._lire_liaison()
        if self._partie is not None and self.phase is not Phase.FERMEE:
            self._partie.mettre_a_jour(ecoule)
        if self.phase is Phase.CONNEXION:
            self._avancer_connexion(ecoule)
        elif self.phase is Phase.CHOIX:
            self._actualiser_liste(ecoule)
        self._surveiller_liaison()

    # -- Connexion -------------------------------------------------------------------

    def _ouvrir_liaison(self, hote: str, port: int) -> None:
        self._liaison = self._fabrique_liaison(
            ParametresLiaison(hote=hote, port=port, pseudo=self.pseudo)
        )

    def _avancer_connexion(self, ecoule: float) -> None:
        """Une fois connecté : créer le salon, ou entrer dans celui qu'on vise."""
        if self._liaison is None:  # serveur absent : on réessaie après un délai
            self._prochain_essai -= ecoule
            if self._prochain_essai <= 0:
                self._ouvrir_liaison(self._hote, self._port)
            return
        if self._liaison.statut.etat is not EtatConnexion.CONNECTEE:
            return
        self.attend_serveur = False
        if not self._demande_envoyee:
            if self._demander_salon():
                self._demande_envoyee = True
                self._attente = 0.0
            return
        self._attente += ecoule
        if self._attente > self._delai_reponse_s:
            self._cloturer("Le serveur ne répond pas.", erreur=True)

    def _demander_salon(self) -> bool:
        """Premier message après la connexion, selon le parcours."""
        if self.parcours == PARCOURS_SOLO:
            envoye = self._envoyer(
                "creer_salon", {"mode": "solo", "difficulte": self.difficulte}
            )
            texte = "Création du salon…"
        elif self.parcours == PARCOURS_CREER:
            envoye = self._envoyer("creer_salon", {"mode": "duel"})
            texte = "Création du salon…"
        elif self._salon_cible is not None:
            envoye = self._envoyer("rejoindre_salon", {"salon_id": self._salon_cible})
            texte = "Entrée dans le salon…"
        else:
            envoye = self._envoyer("lister_salons")
            texte = "Recherche des salons ouverts…"
        if envoye:
            self.message = texte
        return envoye

    # -- Messages ------------------------------------------------------------------

    def _lire_liaison(self) -> None:
        assert self._liaison is not None
        for evenement in self._liaison.recevoir():
            if self.phase is Phase.FERMEE:
                return
            if isinstance(evenement, MessageRecu):
                self._message_recu(evenement.message)
            elif isinstance(evenement, LiaisonReprise):
                self.notice, self._temps_notice = "Connexion rétablie.", 0.0
                self._vers_partie(evenement)
            elif isinstance(evenement, RuptureSequence):
                self._vers_partie(evenement)

    def _vers_partie(self, evenement: Evenement) -> None:
        if self._facette is not None:
            self._facette.pousser(evenement)

    def _message_recu(self, message: dict[str, Any]) -> None:
        type_message = message["type"]
        payload = message["payload"]
        if type_message == "welcome":
            self.triche_autorisee = payload.get("triche_autorisee", False)
            if (
                self.mode_solo
                and self.difficulte == "cheat"
                and not self.triche_autorisee
            ):
                self._cloturer(
                    "Le mode triche n'est pas autorisé sur ce serveur.", erreur=True
                )
        elif type_message == "connecte":
            self._joueur_id = payload["profil"]["joueur_id"]
        elif type_message == "salon":
            self._salon_recu(payload["salon"])
        elif type_message == "salons":
            self._salons_recus(payload["salons"])
        elif type_message == "refus":
            self._refus_recu(payload)
        elif type_message == "debut_partie":
            self._debut_partie(message)
        elif type_message in TYPES_DE_JEU:
            if type_message == "game_event" and payload.get("event_type") == "reaction":
                self.reaction_adverse = dict(payload.get("data", {}))
            if type_message == "partie_finished":
                premiere_fois = not self._fin_recue
                self._fin_recue = True
                self.raison_fin = payload.get("raison")
                if self.mode_solo:
                    self.resultat_fin = dict(payload)
                    if premiere_fois:
                        self._notifier_resultat(self.resultat_fin)
            if self._facette is not None:
                self._facette.pousser(MessageRecu(message))
        elif type_message == "error":
            log.warning("Erreur du serveur : %s", payload)

    def _salon_recu(self, salon: dict[str, Any]) -> None:
        vue = vue_salon(salon, self._joueur_id)
        if vue.statut == "ferme":
            self._cloturer("Le salon a été fermé.", erreur=True)
            return
        if self._joueur_id is not None and vue.moi is None:
            self._cloturer("Vous n'êtes plus dans le salon.", erreur=True)
            return
        self.salon = vue
        if vue.moi is not None and not vue.moi.pret:
            self._pret_envoye = False
        entree = self.phase in (Phase.CONNEXION, Phase.CHOIX)
        if entree:
            self.phase = Phase.SALON
            self.message = None
        if entree and self.mode_solo and vue.statut == "attente":
            # Première entrée dans le salon solo (serveur joignable, salon créé) :
            # le joueur est déclaré prêt et le serveur démarre la partie. Aux
            # retours de partie, il relance lui-même (« Jouer »).
            self.pret()

    def _notifier_resultat(self, resultat: dict[str, Any]) -> None:
        if self._sur_resultat is None:
            return
        try:
            self._sur_resultat(resultat)
        except Exception:
            log.exception("Traitement du résultat de partie impossible")

    def _salons_recus(self, salons: list[dict[str, Any]]) -> None:
        """Parcours *rejoindre* sans code : la liste des duels ouverts à choisir."""
        if self.parcours != PARCOURS_REJOINDRE or self.phase not in (
            Phase.CONNEXION,
            Phase.CHOIX,
        ):
            return
        self.salons_ouverts = tuple(
            SalonOuvert(
                s["salon_id"], (s["participants"] or [{"pseudo": "?"}])[0]["pseudo"]
            )
            for s in sorted(salons, key=lambda s: s["salon_id"])
            if s["mode"] == "duel"
            and s["statut"] == "attente"
            and len(s["participants"]) < 2
        )
        self._depuis_liste = 0.0
        if self.phase is Phase.CONNEXION and self._salon_cible is None:
            self.phase = Phase.CHOIX
            self.message = None

    def _actualiser_liste(self, ecoule: float) -> None:
        """Pendant le choix, relit la liste des salons à intervalle régulier."""
        self._depuis_liste += ecoule
        if self._depuis_liste >= INTERVALLE_LISTE_SALONS_S:
            self._depuis_liste = 0.0
            self._envoyer("lister_salons")

    def _refus_recu(self, payload: dict[str, Any]) -> None:
        demande, code = payload.get("type_demande"), payload["code"]
        if demande in (None, "connexion"):
            return  # refus d'identification : la liaison le traduit dans son statut
        if demande == "action":
            if self._facette is not None:
                self._facette.pousser(
                    MessageRecu({"type": "refus", "payload": payload})
                )
            return
        texte = texte_refus(code)
        if self.phase is Phase.CONNEXION:
            if demande == "rejoindre_salon" and self._salon_cible is None:
                # Choix dans la liste : le salon s'est rempli ou fermé entre-temps.
                self.phase = Phase.CHOIX
                self.message = None
                self.notice, self._temps_notice = texte, 0.0
                self._envoyer("lister_salons")
                return
            self._cloturer(texte, erreur=True)
        else:
            self.notice, self._temps_notice = texte, 0.0

    def _debut_partie(self, message: dict[str, Any]) -> None:
        if self._liaison is None or self.phase is Phase.FERMEE:
            return
        self._fermer_partie()
        self._facette = _LiaisonDePartie(self._liaison)
        self._partie = self._fabrique_partie(self._facette)
        self._partie_id = message.get("partie_id")
        self._fin_recue = False
        self.raison_fin = None
        self._facette.pousser(MessageRecu(message))
        self.phase = Phase.PARTIE
        self.message = None
        self._pret_envoye = False

    # -- Fin et libération ---------------------------------------------------------

    def _surveiller_liaison(self) -> None:
        if (
            self._liaison is None
            or self.phase is Phase.FERMEE
            or self._liaison.statut.etat is not EtatConnexion.FERMEE
        ):
            return
        statut = self._liaison.statut
        if (
            statut.injoignable
            and self.phase is Phase.CONNEXION
            and self.parcours in (PARCOURS_SOLO, PARCOURS_CREER)
        ):
            self._attendre_serveur()
            return
        raison = statut.message or "Connexion fermée."
        if self.phase is Phase.CONNEXION:
            raison += (
                " Vérifiez l'adresse et le port, que le serveur"
                " (aiematour-serveur) est lancé et que son pare-feu autorise"
                " la connexion."
            )
        self._cloturer(raison, erreur=True)

    def _attendre_serveur(self) -> None:
        """Serveur pas encore lancé : on l'explique et on réessaie, sans fermer."""
        if self._liaison is not None:
            self._liaison.fermer()
        self._liaison = None
        self._demande_envoyee = False
        self.attend_serveur = True
        self._prochain_essai = self._delai_nouvel_essai_s
        if self.parcours == PARCOURS_SOLO:
            self.message = (
                f"Aucun serveur solo ne répond sur {self.adresse}. Lancez-le "
                "(aiematour-serveur-solo) : la partie démarrera dès qu'il sera prêt."
            )
        else:
            self.message = (
                f"Aucun serveur ne répond sur {self.adresse}. Lancez-le "
                "(aiematour-serveur) : le salon sera créé dès qu'il sera prêt."
            )

    def _fermer_partie(self) -> None:
        partie, self._partie = self._partie, None
        self._facette = None
        self._partie_id = None
        if partie is not None:
            partie.fermer()

    def _cloturer(self, message: str | None, *, erreur: bool = False) -> None:
        """Termine la session : partie puis liaison. Idempotent."""
        if self.phase is Phase.FERMEE:
            return
        self.phase = Phase.FERMEE
        self.message = message
        self.erreur = erreur
        self._fermer_partie()
        if self._liaison is not None:
            self._liaison.fermer()  # envoie d'abord ce qui est déposé (quitter_salon)

    def _envoyer(
        self, type_message: str, payload: dict[str, Any] | None = None, **enveloppe: Any
    ) -> bool:
        if self._liaison is None:
            return False
        return self._liaison.envoyer(type_message, payload, **enveloppe)

    def _vieillir_notice(self, ecoule: float) -> None:
        if self.notice is None:
            return
        self._temps_notice += ecoule
        if self._temps_notice >= DUREE_NOTICE_S:
            self.notice = None


__all__ = [
    "JoueurSalon",
    "LiaisonSession",
    "Phase",
    "SalonOuvert",
    "SessionDuel",
    "VueSalon",
    "texte_refus",
    "vue_salon",
]
