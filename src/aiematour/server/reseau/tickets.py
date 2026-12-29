"""Vérification des tickets du serveur de joueurs (``contracts/joueurs/``)."""

from __future__ import annotations

import logging
import math
import re
import time
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from pathlib import Path

import jwt
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
from cryptography.hazmat.primitives.serialization import load_pem_public_key

logger = logging.getLogger(__name__)

EMETTEUR = "aiematour-joueurs"
TOLERANCE_S = 30
_CHAMPS = {"iss", "aud", "sub", "type", "iat", "exp", "jti"}
_HEXA_32 = re.compile(r"[0-9a-f]{32}")
_INSTANCE = re.compile(r"[a-z0-9-]{3,32}")


class TicketRefuse(Exception):
    """``code`` est le code d'erreur du protocole."""

    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code


@dataclass(frozen=True)
class Ticket:
    sujet: str
    compte: bool
    pseudo: str | None
    jti: str
    expire_a: int


class VerificateurTickets:
    """Vérifie un ticket, puis le consomme quand la connexion est acceptée."""

    def __init__(
        self,
        instance_id: str,
        cles: Mapping[str, Ed25519PublicKey],
        *,
        horloge: Callable[[], float] = time.time,
        demarre_a: float | None = None,
    ) -> None:
        self.instance_id = instance_id
        self._cles = dict(cles)
        self._horloge = horloge
        # Les tickets émis avant ce démarrage ont pu servir : on les refuse.
        self._demarre_a = math.floor(horloge() if demarre_a is None else demarre_a)
        self._utilises: dict[str, int] = {}

    def verifier(self, jeton: str) -> Ticket:
        """Lève ``TicketRefuse`` ; ne consomme rien."""
        try:
            cle = self._cles.get(jwt.get_unverified_header(jeton).get("kid", ""))
            if cle is None:
                raise TicketRefuse("ticket_invalide")
            # Les dates et le destinataire sont contrôlés ci-dessous, avec nos codes.
            champs = jwt.decode(
                jeton,
                cle,
                algorithms=["EdDSA"],
                options={
                    "verify_exp": False,
                    "verify_iat": False,
                    "verify_nbf": False,
                    "verify_aud": False,
                },
            )
        except (jwt.PyJWTError, TypeError) as erreur:
            raise TicketRefuse("ticket_invalide") from erreur
        if not _contenu_conforme(champs):
            raise TicketRefuse("ticket_invalide")
        if champs["aud"] != self.instance_id:
            raise TicketRefuse("ticket_autre_instance")
        maintenant = self._horloge()
        if (
            maintenant > champs["exp"] + TOLERANCE_S
            or champs["iat"] > maintenant + TOLERANCE_S
            or champs["iat"] < self._demarre_a
        ):
            raise TicketRefuse("ticket_expire")
        if champs["jti"] in self._utilises:
            raise TicketRefuse("ticket_deja_utilise")
        return Ticket(
            sujet=champs["sub"],
            compte=champs["type"] == "compte",
            pseudo=champs.get("pseudo"),
            jti=champs["jti"],
            expire_a=champs["exp"],
        )

    def consommer(self, ticket: Ticket) -> None:
        limite = self._horloge() - TOLERANCE_S
        self._utilises = {j: e for j, e in self._utilises.items() if e >= limite}
        self._utilises[ticket.jti] = ticket.expire_a


def _contenu_conforme(champs: dict) -> bool:
    """Équivalent de ``ticket.schema.json``."""
    compte = champs.get("type") == "compte"
    if set(champs) != _CHAMPS | ({"pseudo"} if compte else set()):
        return False
    textes = (champs["aud"], champs["sub"], champs["jti"])
    if not all(isinstance(t, str) for t in textes):
        return False
    pseudo = champs.get("pseudo")
    return (
        champs["iss"] == EMETTEUR
        and champs["type"] in ("compte", "invite")
        and _INSTANCE.fullmatch(champs["aud"]) is not None
        and _HEXA_32.fullmatch(champs["sub"]) is not None
        and _HEXA_32.fullmatch(champs["jti"]) is not None
        and type(champs["iat"]) is int
        and type(champs["exp"]) is int
        and (not compte or (isinstance(pseudo, str) and 1 <= len(pseudo) <= 32))
    )


def charger_cles(dossier: Path) -> dict[str, Ed25519PublicKey]:
    """Les clés publiques ``<kid>.pem`` d'un dossier."""
    cles: dict[str, Ed25519PublicKey] = {}
    for fichier in sorted(dossier.glob("*.pem")):
        cle = load_pem_public_key(fichier.read_bytes())
        if not isinstance(cle, Ed25519PublicKey):
            raise ValueError(  # noqa: TRY004 - erreur de configuration
                f"{fichier} n'est pas une clé publique Ed25519."
            )
        cles[fichier.stem] = cle
    return cles
