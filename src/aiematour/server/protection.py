"""Protection d'un serveur exposé : code d'accès et débit des messages."""

from __future__ import annotations

import hmac
import ipaddress
import time
from collections.abc import Callable, Sequence

# Essais de code erronés tolérés par adresse, sur la durée de la fenêtre.
ESSAIS_MAX = 5
FENETRE_ESSAIS_S = 60.0


class Limiteur:
    """Seau à jetons : ``debit`` messages par seconde, rafales de ``2 x debit``."""

    def __init__(
        self, debit: int, horloge: Callable[[], float] = time.monotonic
    ) -> None:
        self._debit = float(debit)
        self._capacite = 2.0 * debit
        self._jetons = self._capacite
        self._horloge = horloge
        self._dernier = horloge()

    def autoriser(self) -> bool:
        maintenant = self._horloge()
        gain = (maintenant - self._dernier) * self._debit
        self._dernier = maintenant
        self._jetons = min(self._capacite, self._jetons + gain)
        if self._jetons < 1.0:
            return False
        self._jetons -= 1.0
        return True


def origine(pair: str, transferes: Sequence[str]) -> tuple[str, bool]:
    """Adresse réelle du client et ``True`` s'il passe par un relais.

    ``pair`` est l'adresse de la connexion TCP, ``transferes`` les en-têtes
    ``X-Forwarded-For`` reçus. Seul un proxy sur cette machine (Caddy) est cru :
    la dernière adresse est celle qu'il a ajoutée lui-même. Venant d'ailleurs,
    l'en-tête ne change pas l'adresse mais fait perdre la dispense de code.
    """
    if not transferes:
        return pair, False
    if pair.startswith("127.") or pair == "::1":
        return transferes[-1].split(",")[-1].strip(), True
    return pair, True


class ControleAcces:
    """Qui peut jouer.

    Une connexion est « extérieure » si elle passe par un relais ou vient d'une
    adresse publique. Sans code configuré, elle est toujours refusée.
    """

    def __init__(
        self,
        code: str | None = None,
        *,
        local_sans_code: bool = True,
        horloge: Callable[[], float] = time.monotonic,
    ) -> None:
        self._code = None if code is None else code.encode()
        self._local_sans_code = local_sans_code
        self._horloge = horloge
        self._echecs: dict[str, list[float]] = {}

    def autoriser(self, adresse: str, *, relaye: bool, code: str | None) -> bool:
        exterieur = relaye or not _est_locale(adresse)
        if not exterieur and (self._code is None or self._local_sans_code):
            return True
        if self._code is None:
            return False
        self._oublier_les_anciens()
        if len(self._echecs.get(adresse, ())) >= ESSAIS_MAX:
            return False
        if code is not None and hmac.compare_digest(code.encode(), self._code):
            return True
        if code is not None:  # sans code : un oubli, pas un essai
            self._echecs.setdefault(adresse, []).append(self._horloge())
        return False

    def _oublier_les_anciens(self) -> None:
        limite = self._horloge() - FENETRE_ESSAIS_S
        self._echecs = {
            adresse: recents
            for adresse, dates in self._echecs.items()
            if (recents := [d for d in dates if d > limite])
        }


def _est_locale(adresse: str) -> bool:
    """Vrai pour une adresse privée ou locale."""
    try:
        ip = ipaddress.ip_address(adresse)
    except ValueError:  # en-tête illisible
        return False
    return ip.is_private or ip.is_loopback or ip.is_link_local
