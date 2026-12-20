"""Duel de bout en bout : deux ``SessionDuel`` réelles, un vrai serveur en sous-processus.

Boucle locale seulement (127.0.0.1) : cela valide l'enchaînement logiciel, pas le
réseau d'un vrai LAN (essai à faire sur deux machines). Le serveur est lancé
comme le fera l'utilisateur, indépendamment des clients.
"""

import time

import pytest

pytest.importorskip("pygame")

from tests.support.network.serveur_processus import ServeurProcessus, port_joignable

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


@pytest.fixture
def serveur():
    serveur = ServeurProcessus(ouvert_au_lan=False)
    serveur.demarrer()
    yield serveur
    serveur.arreter()


def test_un_duel_complet_avec_salon_conserve(serveur, sessions):
    adresse = serveur.adresse
    alice = SessionDuel.duel("Alice", adresse.hote, adresse.port)
    sessions.append(alice)
    attendre(lambda: alice.phase is Phase.SALON, alice)  # aucun duel : elle le crée
    assert not alice.salon.complet

    bob = SessionDuel.duel("Bob", adresse.hote, adresse.port)
    sessions.append(bob)  # un duel est ouvert : il le rejoint
    attendre(lambda: bob.phase is Phase.SALON and alice.salon.complet, alice, bob)

    alice.pret()
    bob.pret()
    attendre(
        lambda: alice.phase is Phase.PARTIE and bob.phase is Phase.PARTIE, alice, bob
    )

    bob.quitter_partie()  # abandon : Alice gagne, le salon survit
    attendre(lambda: alice.partie_terminee, alice, bob)
    alice.quitter_partie()
    attendre(
        lambda: (
            alice.phase is Phase.SALON
            and bob.phase is Phase.SALON
            and alice.salon.complet
            and alice.salon.peut_se_declarer_pret
        ),
        alice,
        bob,
    )

    bob.quitter_salon()
    alice.quitter_salon()
    assert alice.phase is Phase.FERMEE and bob.phase is Phase.FERMEE
    assert port_joignable(adresse.hote, adresse.port)  # le serveur, lui, continue


def test_deux_joueurs_qui_cherchent_en_meme_temps_finissent_dans_le_meme_salon(
    serveur, sessions
):
    adresse = serveur.adresse
    alice = SessionDuel.duel("Alice", adresse.hote, adresse.port)
    bob = SessionDuel.duel("Bob", adresse.hote, adresse.port)
    sessions.extend([alice, bob])

    attendre(
        lambda: (
            alice.phase is Phase.SALON
            and bob.phase is Phase.SALON
            and alice.salon.complet
            and bob.salon.complet
            and alice.salon.salon_id == bob.salon.salon_id
        ),
        alice,
        bob,
        delai=20.0,
    )
