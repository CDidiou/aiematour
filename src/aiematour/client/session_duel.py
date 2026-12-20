"""Session réseau côté client : solo et duel, salon, partie et retour.

Une ``SessionDuel`` porte tout le parcours d'un joueur, d'un bout à l'autre, avec
**une seule** liaison au serveur et donc une seule identité :

1. *héberger* : démarrer le serveur local, s'y connecter, créer le salon ;
   *rejoindre* : se connecter à l'adresse saisie, entrer dans le salon ouvert ;
2. au salon : se déclarer prêt ; le serveur démarre la partie quand les deux le sont ;
3. en partie : un ``PartieClient`` (``PartieReseau``) joue sur la même liaison ;
4. fin de partie : le salon est conservé, on y revient (« quitter la partie ») pour
   rejouer ; « quitter le salon » ferme la session et, côté hébergeur, arrête le
   serveur local.

Comme ``PartieClient``, la session ne bloque jamais : la boucle graphique appelle
``mettre_a_jour`` à chaque image et lit l'état (``phase``, ``salon``, ``message``…).
Elle seule consomme la liaison ; la partie n'y voit que les messages de jeu.

Elle ne sait rien de Pygame ni de Tkinter.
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
from aiematour.client.hebergement import (
    DemarrageServeur,
    EtatDemarrage,
    ServeurHebergeable,
    adresse_lan,
)
from aiematour.client.link import (
    Evenement,
    LiaisonReprise,
    LiaisonServeur,
    MessageRecu,
    ParametresLiaison,
    RuptureSequence,
)
from aiematour.client.local_server import HOTE_LOCAL, ServeurLocal
from aiematour.client.network_game import PartieReseau
from aiematour.client.parametres_duel import PORT_PAR_DEFAUT

log = logging.getLogger(__name__)

DELAI_REPONSE_S = 8.0  # le serveur doit répondre à une demande de salon dans ce délai
DELAI_NOUVELLE_RECHERCHE_S = 1.0  # entre deux recherches de salon (invité)
RECHERCHES_MAX = 3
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
    DEMARRAGE = "demarrage"  # hôte : le serveur local démarre
    CONNEXION = "connexion"  # liaison à établir, salon à créer ou à trouver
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
class VueSalon:
    """Le salon tel que l'écran l'affiche."""

    statut: str  # "attente" | "en_cours" | "ferme"
    joueurs: tuple[JoueurSalon, ...]
    mode: str = "duel"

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
        serveur: ServeurHebergeable | None = None,
        fabrique_liaison: Callable[
            [ParametresLiaison], LiaisonSession
        ] = LiaisonServeur,
        fabrique_partie: Callable[[Any], PartieClient] = PartieReseau,
        adresse_lan_hote: Callable[[], str | None] = adresse_lan,
        delai_reponse_s: float = DELAI_REPONSE_S,
        mode_solo: bool = False,
        difficulte: str = "normal",
        sur_resultat: Callable[[dict[str, Any]], None] | None = None,
    ) -> None:
        """Voir ``heberger`` et ``rejoindre``, qui sont les constructeurs à utiliser."""
        self.pseudo = pseudo
        self._hote, self._port = hote, port
        self._serveur = serveur
        self.mode_solo = mode_solo
        self.difficulte = difficulte
        self.resultat_fin: dict[str, Any] | None = None
        self._sur_resultat = sur_resultat  # solo : appelé à la fin de chaque partie
        self.triche_autorisee: bool | None = None
        self._fabrique_liaison = fabrique_liaison
        self._fabrique_partie = fabrique_partie
        self._adresse_lan = adresse_lan_hote
        self._delai_reponse_s = delai_reponse_s

        self.phase = Phase.DEMARRAGE if serveur is not None else Phase.CONNEXION
        self.message: str | None = None  # progression, ou raison de la fin
        self.erreur = False  # la session s'est terminée sur un échec
        self.salon: VueSalon | None = None
        self.adresse_partage: str | None = None  # à communiquer à l'autre joueur
        self.notice: str | None = None  # information brève (reprise, refus)
        self.raison_fin: str | None = None  # raison de fin de la dernière partie

        self._liaison: LiaisonSession | None = None
        self._demarrage: DemarrageServeur | None = None
        self._partie: PartieClient | None = None
        self._facette: _LiaisonDePartie | None = None
        self._partie_id: str | None = None
        self._fin_recue = False
        self._joueur_id: str | None = None
        self._demande_envoyee = False
        self._recherches = 0
        self._prochaine_recherche = 0.0
        self._attente = 0.0  # depuis la demande de salon, en secondes
        self._temps_notice = 0.0
        self._pret_envoye = False

        if serveur is not None:
            self.message = "Démarrage du serveur local…"
            self._demarrage = DemarrageServeur(serveur)
            self._demarrage.lancer()
        else:
            self.message = f"Connexion à {hote}:{port}…"
            self._ouvrir_liaison(hote, port)

    # -- Constructeurs ------------------------------------------------------------

    @classmethod
    def heberger(
        cls, pseudo: str, port: int | None = PORT_PAR_DEFAUT, **options: Any
    ) -> SessionDuel:
        """Héberge un duel : serveur local ouvert au LAN, puis salon créé.

        ``port=None`` (ou 0) laisse le système choisir un port libre. ``options`` permet
        d'injecter un autre serveur ou d'autres fabriques (tests).
        """
        port = port or None  # 0 = « automatique » : port libre au choix du système
        serveur = options.pop("serveur", None) or ServeurLocal(
            ouvert_au_lan=True, port=port
        )
        return cls(
            pseudo=pseudo,
            hote=HOTE_LOCAL,
            port=port or 0,
            serveur=serveur,
            **options,
        )

    @classmethod
    def rejoindre(
        cls, pseudo: str, hote: str, port: int = PORT_PAR_DEFAUT, **options: Any
    ) -> SessionDuel:
        """Rejoint le duel ouvert sur le serveur ``hote:port`` (saisis par le joueur)."""
        return cls(pseudo=pseudo, hote=hote, port=port, **options)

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
            mode_solo=True,
            difficulte=difficulte,
            **options,
        )

    # -- État lisible par l'interface --------------------------------------------

    @property
    def est_hote(self) -> bool:
        return self._serveur is not None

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
        """Quitte le salon : la session se ferme, et le serveur local avec elle (hôte)."""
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
        if self.phase is Phase.DEMARRAGE:
            self._suivre_demarrage()
        if self._liaison is not None and self.phase is not Phase.FERMEE:
            self._lire_liaison()
        if self._partie is not None and self.phase is not Phase.FERMEE:
            self._partie.mettre_a_jour(ecoule)
        if self.phase is Phase.CONNEXION:
            self._avancer_connexion(ecoule)
        self._surveiller_liaison()

    # -- Démarrage et connexion ---------------------------------------------------

    def _suivre_demarrage(self) -> None:
        assert self._demarrage is not None
        etat = self._demarrage.etat
        if etat is EtatDemarrage.EN_COURS:
            return
        if etat is EtatDemarrage.ECHEC:
            self._cloturer(
                self._demarrage.message or "Le serveur local n'a pas pu démarrer.",
                erreur=True,
            )
            return
        adresse = self._demarrage.adresse
        assert adresse is not None
        self._hote, self._port = adresse.hote, adresse.port
        lan = self._adresse_lan()
        self.adresse_partage = f"{lan or adresse.hote}:{adresse.port}"
        self.phase = Phase.CONNEXION
        self.message = "Connexion au serveur local…"
        self._ouvrir_liaison(adresse.hote, adresse.port)

    def _ouvrir_liaison(self, hote: str, port: int) -> None:
        self._liaison = self._fabrique_liaison(
            ParametresLiaison(hote=hote, port=port, pseudo=self.pseudo)
        )

    def _avancer_connexion(self, ecoule: float) -> None:
        """Une fois connecté : créer le salon (hôte) ou chercher celui de l'hôte (invité)."""
        assert self._liaison is not None
        if self._liaison.statut.etat is not EtatConnexion.CONNECTEE:
            return
        if not self._demande_envoyee:
            if self._demander_salon():
                self._demande_envoyee = True
                self._attente = 0.0
                self.message = (
                    "Création du salon…"
                    if self.est_hote or self.mode_solo
                    else "Recherche du salon…"
                )
            return
        self._attente += ecoule
        if self._recherches and self._prochaine_recherche > 0:
            self._prochaine_recherche -= ecoule
            if self._prochaine_recherche <= 0:
                self._prochaine_recherche = 0.0
                self._attente = 0.0
                self._demander_salon()
            return
        if self._attente > self._delai_reponse_s:
            self._cloturer("Le serveur ne répond pas.", erreur=True)

    def _demander_salon(self) -> bool:
        if self.mode_solo:
            return self._envoyer(
                "creer_salon", {"mode": "solo", "difficulte": self.difficulte}
            )
        if self.est_hote:
            return self._envoyer("creer_salon", {"mode": "duel"})
        return self._envoyer("lister_salons")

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
        entree = self.phase is Phase.CONNEXION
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
        """Invité : choisit le duel ouvert, ou réessaie un peu avant de renoncer."""
        if self.phase is not Phase.CONNEXION or self.est_hote:
            return
        ouverts = [
            s
            for s in salons
            if s["mode"] == "duel"
            and s["statut"] == "attente"
            and len(s["participants"]) < 2
        ]
        if ouverts:
            self._envoyer("rejoindre_salon", {"salon_id": ouverts[0]["salon_id"]})
            self.message = "Entrée dans le salon…"
            self._attente = 0.0
            return
        self._recherches += 1
        if self._recherches >= RECHERCHES_MAX:
            self._cloturer(
                "Aucun salon ouvert sur ce serveur : l'hôte doit d'abord créer le sien.",
                erreur=True,
            )
            return
        self._prochaine_recherche = DELAI_NOUVELLE_RECHERCHE_S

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
            self._liaison is not None
            and self.phase is not Phase.FERMEE
            and self._liaison.statut.etat is EtatConnexion.FERMEE
        ):
            raison = self._liaison.statut.message or "Connexion fermée."
            if self.phase is Phase.CONNEXION and self.mode_solo:
                raison += (
                    " Lancez le serveur solo (aiematour-serveur-solo), puis vérifiez"
                    " l'adresse et le port affichés dans sa console."
                )
            elif self.phase is Phase.CONNEXION and not self.est_hote:
                raison += (
                    " Vérifiez l'adresse et le port, que l'hôte a créé son salon"
                    " et que son pare-feu autorise la connexion."
                )
            self._cloturer(raison, erreur=True)

    def _fermer_partie(self) -> None:
        partie, self._partie = self._partie, None
        self._facette = None
        self._partie_id = None
        if partie is not None:
            partie.fermer()

    def _cloturer(self, message: str | None, *, erreur: bool = False) -> None:
        """Termine la session : partie, liaison, puis serveur local (hôte). Idempotent."""
        if self.phase is Phase.FERMEE:
            return
        self.phase = Phase.FERMEE
        self.message = message
        self.erreur = erreur
        self._fermer_partie()
        if self._liaison is not None:
            self._liaison.fermer()  # envoie d'abord ce qui est déposé (quitter_salon)
        if (
            self._demarrage is not None
        ):  # hôte : le serveur local s'arrête avec la session
            self._demarrage.annuler()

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
    "SessionDuel",
    "VueSalon",
    "texte_refus",
    "vue_salon",
]
