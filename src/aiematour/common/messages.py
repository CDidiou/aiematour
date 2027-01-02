"""Modèles stricts des messages du protocole réseau V1.0.

Ce module définit le contrat commun client/serveur. Il ne contient aucune
compatibilité avec les anciens messages à champs de premier niveau.
La validation porte sur la structure ; les règles métier restent au serveur.
"""

from __future__ import annotations

from typing import Annotated, Any, Generic, Literal, Self, TypeVar, get_args

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StrictBool,
    StrictFloat,
    StrictInt,
    StringConstraints,
    ValidationError,
    model_validator,
)

from aiematour.common.reactions import EmojiReaction


class MessageInvalide(ValueError):
    """Message absent, inconnu ou invalide."""

    def __init__(self, message: str, *, type_message: str | None = None):
        super().__init__(message)
        self.type_message = type_message


VERSION_PROTOCOLE = "2.0"

# Numéro du contrat statique publié dans ``contracts/`` (constantes du terrain,
# table des ressources). Le serveur l'annonce dans ``welcome`` : un client le
# compare à la copie qu'il embarque. À incrémenter quand le sens ou la valeur
# d'une constante ou d'un identifiant publié change.
VERSION_CONTRAT = 5

Identifiant = Annotated[
    str, StringConstraints(min_length=1, max_length=64, strip_whitespace=True)
]
Pseudo = Annotated[
    str, StringConstraints(min_length=1, max_length=32, strip_whitespace=True)
]
NomPersonnage = Annotated[
    str, StringConstraints(min_length=1, max_length=32, strip_whitespace=True)
]
TexteCourt = Annotated[
    str, StringConstraints(min_length=1, max_length=128, strip_whitespace=True)
]
NombreFini = StrictInt | Annotated[StrictFloat, Field(allow_inf_nan=False)]
# Nombre fini positif ou nul (coûts, portées) : entier ou flottant strict.
NombrePositifOuNul = (
    Annotated[StrictInt, Field(ge=0)]
    | Annotated[StrictFloat, Field(ge=0, allow_inf_nan=False)]
)
Tick = Annotated[StrictInt, Field(ge=0)]
Seq = Annotated[StrictInt, Field(ge=1)]


PayloadT = TypeVar("PayloadT")


class ModeleStrict(BaseModel):
    """Base stricte des structures du protocole V1.0."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class Enveloppe(ModeleStrict, Generic[PayloadT]):
    """Enveloppe commune. Les champs contextuels sont présents si applicables."""

    version_protocole: Literal["2.0"]
    type: str
    payload: PayloadT
    partie_id: Identifiant | None = None
    tick: Tick | None = None
    seq: Seq | None = None


class EnveloppeClient(Enveloppe[PayloadT], Generic[PayloadT]):
    """Enveloppe client ; seq est interdit, même lorsqu'il vaut null."""

    seq: None = None

    @model_validator(mode="before")
    @classmethod
    def interdire_seq_client(cls, valeur: Any) -> Any:
        if isinstance(valeur, dict) and "seq" in valeur:
            raise ValueError("seq est réservé aux messages serveur")
        return valeur


class EnveloppeServeur(Enveloppe[PayloadT], Generic[PayloadT]):
    """Enveloppe serveur ; seq est obligatoire et commence à 1."""

    seq: Seq


# --- Structures métier partagées -----------------------------------------


class Vide(ModeleStrict):
    """Payload explicitement vide."""


class ProfilJoueur(ModeleStrict):
    pseudo: Pseudo
    joueur_id: Identifiant
    compte: StrictBool  # faux pour un invité


class ParticipantSalon(ModeleStrict):
    pseudo: Pseudo
    pret: StrictBool
    camp: Literal["A", "B"] | None = None
    # Identifiant public du joueur (celui de ``connecte.profil``) : il permet à un
    # client de se reconnaître dans le salon, deux joueurs pouvant avoir le même pseudo.
    joueur_id: Identifiant | None = None
    compte: StrictBool = False


class SalonPublic(ModeleStrict):
    salon_id: Identifiant
    mode: TexteCourt
    statut: Literal["attente", "en_cours", "ferme"]
    participants: list[ParticipantSalon]
    capacite_max: Annotated[StrictInt, Field(ge=1, le=16)]
    difficulte: TexteCourt | None = None
    spectateurs: Annotated[StrictInt, Field(ge=0)] = 0


class TourEtat(ModeleStrict):
    id: Annotated[StrictInt, Field(ge=0)]
    camp: Literal["A", "B"]
    x: NombreFini
    y: NombreFini
    pv: NombreFini
    pv_max: NombreFini
    vivant: StrictBool
    rayon: NombreFini
    portee: NombreFini  # portée de tir de cette tour
    centrale: StrictBool  # la perdre fait perdre la partie


class SoldatEtat(ModeleStrict):
    id: Annotated[StrictInt, Field(ge=0)]
    camp: Literal["A", "B"]
    nom: NomPersonnage
    x: NombreFini
    y: NombreFini
    pv: NombreFini
    pv_max: NombreFini
    rayon: NombreFini


class TirEtat(ModeleStrict):
    id: Annotated[StrictInt, Field(ge=0)]
    depart: tuple[NombreFini, NombreFini]
    arrivee: tuple[NombreFini, NombreFini]
    duree: NombreFini
    camp: Literal["A", "B"]


class EtatPublic(ModeleStrict):
    etat: Literal["en_cours", "victoire", "defaite", "egalite"]
    mon_camp: Literal["A", "B"]
    energie: NombreFini
    energie_max: NombreFini
    tours: list[TourEtat]
    soldats: list[SoldatEtat]
    tirs: list[TirEtat]
    difficulte: TexteCourt | None = None
    raison_fin: TexteCourt | None = None
    temps_restant: NombreFini | None = None  # secondes ; absent sans limite
    prolongation: StrictBool | None = None  # présent pendant la prolongation
    # Spectateur seulement : ``energie`` est alors celle du camp ``mon_camp``.
    energie_adverse: NombreFini | None = None
    energie_max_adverse: NombreFini | None = None


# --- Client -> serveur -----------------------------------------------------


class HelloPayload(ModeleStrict):
    version_client: Annotated[str, StringConstraints(min_length=1, max_length=32)]


class Hello(EnveloppeClient[HelloPayload]):
    type: Literal["hello"]
    payload: HelloPayload


class ConnexionPayload(ModeleStrict):
    """Arrivée avec un ``ticket``, ou reprise avec un ``jeton_reprise``."""

    ticket: Annotated[str, StringConstraints(min_length=1, max_length=2048)] | None = (
        None
    )
    jeton_reprise: Identifiant | None = None
    # Invité seulement, quand l'instance en demande un.
    code_acces: Annotated[str, StringConstraints(max_length=128)] | None = None

    @model_validator(mode="after")
    def un_seul_moyen(self) -> Self:
        if (self.ticket is None) == (self.jeton_reprise is None):
            raise ValueError("connexion demande un ticket ou un jeton_reprise")
        return self


class Connexion(EnveloppeClient[ConnexionPayload]):
    type: Literal["connexion"]
    payload: ConnexionPayload


class ListerSalonsPayload(ModeleStrict):
    # Ajoute à la liste les duels complets, que l'on peut regarder.
    avec_regardables: StrictBool = False


class ListerSalons(EnveloppeClient[ListerSalonsPayload]):
    type: Literal["lister_salons"]
    payload: ListerSalonsPayload


class CreerSalonPayload(ModeleStrict):
    mode: TexteCourt
    difficulte: TexteCourt | None = None
    capacite_max: Annotated[StrictInt, Field(ge=1, le=16)] = 2


class CreerSalon(EnveloppeClient[CreerSalonPayload]):
    type: Literal["creer_salon"]
    payload: CreerSalonPayload


class RejoindreSalonPayload(ModeleStrict):
    salon_id: Identifiant


class RejoindreSalon(EnveloppeClient[RejoindreSalonPayload]):
    type: Literal["rejoindre_salon"]
    payload: RejoindreSalonPayload


class RegarderSalon(EnveloppeClient[RejoindreSalonPayload]):
    type: Literal["regarder_salon"]
    payload: RejoindreSalonPayload


class QuitterSalon(EnveloppeClient[Vide]):
    type: Literal["quitter_salon"]
    payload: Vide


class Pret(EnveloppeClient[Vide]):
    type: Literal["pret"]
    payload: Vide


class ActionPoserPersonnage(ModeleStrict):
    action_id: Identifiant
    action_type: Literal["poser_personnage"]
    personnage: NomPersonnage
    x: NombreFini
    y: NombreFini


# ActionPayload = ActionPoserPersonnage
ActionPayload = Annotated[ActionPoserPersonnage, Field(discriminator="action_type")]


class Action(EnveloppeClient[ActionPayload]):
    type: Literal["action"]
    partie_id: Identifiant
    payload: ActionPayload


class ReactionPayload(ModeleStrict):
    reaction: EmojiReaction


class Reaction(EnveloppeClient[ReactionPayload]):
    type: Literal["reaction"]
    partie_id: Identifiant
    payload: ReactionPayload


class ResyncRequestPayload(ModeleStrict):
    dernier_tick_recu: StrictInt | None = None
    derniere_seq_recue: StrictInt | None = None


class ResyncRequest(EnveloppeClient[ResyncRequestPayload]):
    type: Literal["resync_request"]
    partie_id: Identifiant
    payload: ResyncRequestPayload


class PingPayload(ModeleStrict):
    horodatage_client: NombreFini


class Ping(EnveloppeClient[PingPayload]):
    type: Literal["ping"]
    payload: PingPayload


class Abandonner(EnveloppeClient[Vide]):
    type: Literal["abandonner"]
    partie_id: Identifiant
    payload: Vide


# --- Serveur -> client ----------------------------------------------------


class WelcomePayload(ModeleStrict):
    version_serveur: Annotated[str, StringConstraints(min_length=1, max_length=32)]
    version_acceptee: StrictBool
    triche_autorisee: StrictBool = False
    # Absent chez un serveur antérieur à l'introduction du champ.
    version_contrat: Annotated[StrictInt, Field(ge=1)] | None = None


class Welcome(EnveloppeServeur[WelcomePayload]):
    type: Literal["welcome"]
    payload: WelcomePayload


# Liste fermée des motifs de refus d'une demande valide (message ``refus``).
# Un client peut s'y fier pour choisir son message ; un test garantit que le
# serveur n'en émet aucun autre.
CodeRefus = Literal[
    # identité et connexion
    "non_identifie",
    "deja_identifie",
    "jeton_invalide",
    "operation_non_supportee",
    # salons
    "mode_invalide",
    "capacite_non_supportee",
    "triche_interdite",
    "deja_dans_un_salon",
    "pas_dans_un_salon",
    "salon_introuvable",
    "salon_complet",
    "salon_solo_prive",
    "spectateurs_complet",
    "salon_non_disponible",
    "salon_non_pret",
    "partie_en_cours",
    "serveur_complet",
    # parties et actions
    "partie_non_demarree",
    "partie_inconnue",
    "action_id_reutilise",
]
CODES_REFUS: tuple[str, ...] = get_args(CodeRefus)


class RefusPayload(ModeleStrict):
    code: CodeRefus
    message: Annotated[str, StringConstraints(min_length=1, max_length=256)]
    type_demande: TexteCourt | None = None


class Refus(EnveloppeServeur[RefusPayload]):
    type: Literal["refus"]
    payload: RefusPayload


class ErrorPayload(ModeleStrict):
    code: TexteCourt
    message: Annotated[str, StringConstraints(min_length=1, max_length=256)]
    champ: Annotated[str, StringConstraints(max_length=64)] | None = None
    type_demande: TexteCourt | None = None


class Error(EnveloppeServeur[ErrorPayload]):
    type: Literal["error"]
    payload: ErrorPayload


class ConnectePayload(ModeleStrict):
    profil: ProfilJoueur
    jeton_reprise: Identifiant


class Connecte(EnveloppeServeur[ConnectePayload]):
    type: Literal["connecte"]
    payload: ConnectePayload


class SalonsPayload(ModeleStrict):
    salons: list[SalonPublic]


class Salons(EnveloppeServeur[SalonsPayload]):
    type: Literal["salons"]
    payload: SalonsPayload


class SalonPayload(ModeleStrict):
    salon: SalonPublic


class Salon(EnveloppeServeur[SalonPayload]):
    type: Literal["salon"]
    payload: SalonPayload


class EntreeCatalogue(ModeleStrict):
    nom: NomPersonnage
    # Coût réel pour le camp destinataire (peut être fractionnaire selon la difficulté).
    cout: NombrePositifOuNul
    pv: Annotated[StrictInt, Field(ge=1)]
    attaque: Annotated[StrictInt, Field(ge=0)]
    vitesse: Annotated[StrictInt, Field(ge=0)]
    portee: Annotated[StrictInt, Field(ge=0)]
    fort_contre: NomPersonnage
    faible_contre: NomPersonnage
    vole: StrictBool  # franchit la rivière sans pont


class DebutPartiePayload(ModeleStrict):
    salon_id: Identifiant
    camp: Literal["A", "B"]
    # terrain: dict[str, Any]  # Client et serveur importent tous les deux commun.terrain. Aucun besoin de l’envoyer dans debut_partie
    catalogue: list[EntreeCatalogue]
    # Portée de tir des tours latérales ; chaque tour a la sienne dans le snapshot.
    portee_tour: NombrePositifOuNul
    duree_max_s: NombrePositifOuNul | None = None  # absent sans limite
    graine: StrictInt
    difficulte: TexteCourt | None = None  # utile pour l’UI
    spectateur: StrictBool = False  # la partie est regardée, pas jouée


class DebutPartie(EnveloppeServeur[DebutPartiePayload]):
    type: Literal["debut_partie"]
    partie_id: Identifiant
    payload: DebutPartiePayload


class ActionResultPayload(ModeleStrict):
    action_id: Identifiant
    status: Literal["accepted", "rejected"]
    applied_tick: Tick | None = None
    reason: TexteCourt | None = None


class ActionResult(EnveloppeServeur[ActionResultPayload]):
    type: Literal["action_result"]
    partie_id: Identifiant
    payload: ActionResultPayload


class Snapshot(EnveloppeServeur[EtatPublic]):
    type: Literal["snapshot"]
    partie_id: Identifiant
    tick: Tick
    payload: EtatPublic


class GameEventPayload(ModeleStrict):
    event_type: TexteCourt
    data: dict[str, Any] = Field(default_factory=dict)


class GameEvent(EnveloppeServeur[GameEventPayload]):
    type: Literal["game_event"]
    partie_id: Identifiant
    tick: Tick
    payload: GameEventPayload


class PartieFinishedPayload(ModeleStrict):
    vainqueur: Literal["A", "B"] | None = None
    egalite: StrictBool = False
    statistiques: dict[str, Any] = Field(default_factory=dict)
    raison: (
        Literal["tours_detruites", "tour_centrale", "temps_ecoule", "abandon"] | None
    ) = None


class PartieFinished(EnveloppeServeur[PartieFinishedPayload]):
    type: Literal["partie_finished"]
    partie_id: Identifiant
    tick: Tick
    payload: PartieFinishedPayload


class Pong(EnveloppeServeur[PingPayload]):
    type: Literal["pong"]
    payload: PingPayload


MESSAGES_CLIENT: dict[str, type[EnveloppeClient[Any]]] = {
    "hello": Hello,
    "connexion": Connexion,
    "lister_salons": ListerSalons,
    "creer_salon": CreerSalon,
    "rejoindre_salon": RejoindreSalon,
    "regarder_salon": RegarderSalon,
    "quitter_salon": QuitterSalon,
    "pret": Pret,
    "action": Action,
    "reaction": Reaction,
    "resync_request": ResyncRequest,
    "ping": Ping,
    "abandonner": Abandonner,
}

MESSAGES_SERVEUR: dict[str, type[EnveloppeServeur[Any]]] = {
    "welcome": Welcome,
    "refus": Refus,
    "error": Error,
    "connecte": Connecte,
    "salons": Salons,
    "salon": Salon,
    "debut_partie": DebutPartie,
    "action_result": ActionResult,
    "snapshot": Snapshot,
    "game_event": GameEvent,
    "partie_finished": PartieFinished,
    "pong": Pong,
}

MESSAGES: dict[str, type[EnveloppeClient[Any] | EnveloppeServeur[Any]]] = {
    **MESSAGES_CLIENT,
    **MESSAGES_SERVEUR,
}


def valider_message(
    donnees: dict[str, Any],
    *,
    direction: Literal["client", "serveur"],
) -> EnveloppeClient | EnveloppeServeur:
    """Valide un message selon le contrat strict du protocole V1.0."""
    if not isinstance(donnees, dict):
        raise MessageInvalide("Un message doit être un objet JSON.")
    type_message = donnees.get("type")
    if not isinstance(type_message, str) or not type_message:
        raise MessageInvalide(
            "Le champ 'type' doit être une chaîne non vide.", type_message=None
        )
    modeles = MESSAGES_CLIENT if direction == "client" else MESSAGES_SERVEUR
    modele = modeles.get(type_message)
    if modele is None:
        raise MessageInvalide(
            f"Type de message inconnu ou interdit dans ce sens : {type_message}",
            type_message=type_message,
        )
    try:
        return modele.model_validate(donnees)
    except ValidationError as erreur:
        raise MessageInvalide(
            f"Message V1.0 '{type_message}' invalide : {erreur}",
            type_message=type_message,
        ) from erreur


def message_vers_dict(message: BaseModel) -> dict[str, Any]:
    """Retourne une représentation composée uniquement de valeurs JSON."""
    return message.model_dump(mode="json", exclude_none=True)


__all__ = [
    "CODES_REFUS",
    "MESSAGES",
    "MESSAGES_CLIENT",
    "MESSAGES_SERVEUR",
    "VERSION_CONTRAT",
    "VERSION_PROTOCOLE",
    "Abandonner",
    "Action",
    "ActionPayload",
    "ActionPoserPersonnage",
    "ActionResult",
    "ActionResultPayload",
    "Connecte",
    "ConnectePayload",
    "Connexion",
    "ConnexionPayload",
    "CreerSalon",
    "CreerSalonPayload",
    "DebutPartie",
    "DebutPartiePayload",
    "Enveloppe",
    "EnveloppeClient",
    "EnveloppeServeur",
    "Error",
    "ErrorPayload",
    "EtatPublic",
    "GameEvent",
    "GameEventPayload",
    "Hello",
    "HelloPayload",
    "Identifiant",
    "ListerSalons",
    "ListerSalonsPayload",
    "MessageInvalide",
    "ModeleStrict",
    "NomPersonnage",
    "NombreFini",
    "ParticipantSalon",
    "PartieFinished",
    "PartieFinishedPayload",
    "PayloadT",
    "Ping",
    "PingPayload",
    "Pong",
    "Pret",
    "ProfilJoueur",
    "Pseudo",
    "QuitterSalon",
    "Refus",
    "RefusPayload",
    "RegarderSalon",
    "RejoindreSalon",
    "RejoindreSalonPayload",
    "ResyncRequest",
    "ResyncRequestPayload",
    "Salon",
    "SalonPayload",
    "SalonPublic",
    "Salons",
    "SalonsPayload",
    "Seq",
    "Snapshot",
    "SoldatEtat",
    "TexteCourt",
    "Tick",
    "TirEtat",
    "TourEtat",
    "Vide",
    "Welcome",
    "WelcomePayload",
    "message_vers_dict",
    "valider_message",
]
