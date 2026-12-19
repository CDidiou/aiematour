"""Duel de bout en bout : deux ``SessionDuel`` réelles, un vrai serveur en sous-processus.

Boucle locale seulement (127.0.0.1) : cela valide l'enchaînement logiciel, pas le
réseau d'un vrai LAN (essai 2.6, à faire sur deux machines).
"""

import time

import pytest

pytest.importorskip("pygame")

from aiematour.client.local_server import port_joignable
from aiematour.client.session_duel import Phase, SessionDuel


def attendre(condition, *sessions, delai=15.0):
    fin = time.monotonic() + delai
    while time.monotonic() < fin:
        for session in sessions:
            session.mettre_a_jour(0.02)
        if condition():
            return
        time.sleep(0.02)
    raise AssertionError(
        "condition non atteinte : "
        + ", ".join(f"{s.phase} {s.message!r}" for s in sessions)
    )


@pytest.fixture
def sessions():
    ouvertes: list[SessionDuel] = []
    yield ouvertes
    for session in ouvertes:
        session.fermer()


def test_un_duel_complet_salon_conserve_puis_arret_du_serveur(sessions):
    hote = SessionDuel.heberger("Alice", None)
    sessions.append(hote)
    attendre(lambda: hote.phase is Phase.SALON, hote)
    port = int(hote.adresse_partage.rsplit(":", 1)[1])
    assert port_joignable("127.0.0.1", port)

    invite = SessionDuel.rejoindre("Bob", "127.0.0.1", port)
    sessions.append(invite)
    attendre(lambda: invite.phase is Phase.SALON and hote.salon.complet, hote, invite)

    hote.pret()
    invite.pret()
    attendre(
        lambda: hote.phase is Phase.PARTIE and invite.phase is Phase.PARTIE,
        hote,
        invite,
    )

    invite.quitter_partie()  # abandon : l'hôte gagne, le salon survit
    attendre(lambda: hote.partie_terminee, hote, invite)
    hote.quitter_partie()
    attendre(
        lambda: (
            hote.phase is Phase.SALON
            and invite.phase is Phase.SALON
            and hote.salon.complet
            and hote.salon.peut_se_declarer_pret
        ),
        hote,
        invite,
    )

    invite.quitter_salon()
    hote.quitter_salon()
    assert hote.phase is Phase.FERMEE
    attendre(lambda: not port_joignable("127.0.0.1", port, 0.1), hote, delai=5.0)
