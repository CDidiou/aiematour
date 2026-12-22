"""Duel de bout en bout : deux ``SessionDuel`` réelles, un vrai serveur en sous-processus.

Boucle locale seulement (127.0.0.1) : cela valide l'enchaînement logiciel, pas le
réseau d'un vrai LAN (essai à faire sur deux machines). Le serveur est lancé
comme le fera l'utilisateur, indépendamment des clients.
"""

import time

import pytest

pytest.importorskip("pygame")

from tests.support.network.serveur_processus import (
    ServeurProcessus,
    port_joignable,
    port_libre,
)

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
    alice = SessionDuel.creer("Alice", adresse.hote, adresse.port)
    sessions.append(alice)
    attendre(lambda: alice.phase is Phase.SALON, alice)
    code = alice.salon.salon_id
    assert len(code) == 5 and not alice.salon.complet  # code court, salon en attente

    bob = SessionDuel.rejoindre("Bob", adresse.hote, adresse.port, code)
    sessions.append(bob)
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


def test_un_serveur_heberge_plusieurs_salons_et_le_code_designe_le_bon(
    serveur, sessions
):
    adresse = serveur.adresse
    alice = SessionDuel.creer("Alice", adresse.hote, adresse.port)
    carol = SessionDuel.creer("Carol", adresse.hote, adresse.port)
    sessions.extend([alice, carol])
    attendre(
        lambda: alice.phase is Phase.SALON and carol.phase is Phase.SALON, alice, carol
    )
    assert alice.salon.salon_id != carol.salon.salon_id

    bob = SessionDuel.rejoindre("Bob", adresse.hote, adresse.port, carol.salon.salon_id)
    sessions.append(bob)
    attendre(
        lambda: bob.phase is Phase.SALON and carol.salon.complet, alice, bob, carol
    )

    assert bob.salon.adversaire.pseudo == "Carol"
    assert not alice.salon.complet  # le salon d'Alice n'a pas bougé


def test_sans_code_bob_choisit_dans_la_liste_des_salons_ouverts(serveur, sessions):
    adresse = serveur.adresse
    alice = SessionDuel.creer("Alice", adresse.hote, adresse.port)
    sessions.append(alice)
    attendre(lambda: alice.phase is Phase.SALON, alice)

    bob = SessionDuel.rejoindre("Bob", adresse.hote, adresse.port)
    sessions.append(bob)
    attendre(lambda: bob.phase is Phase.CHOIX and bob.salons_ouverts, alice, bob)
    assert [(s.salon_id, s.createur) for s in bob.salons_ouverts] == [
        (alice.salon.salon_id, "Alice")
    ]

    bob.choisir_salon(bob.salons_ouverts[0].salon_id)
    attendre(lambda: bob.phase is Phase.SALON and alice.salon.complet, alice, bob)


def test_un_code_inconnu_est_refuse_sans_toucher_aux_autres_salons(serveur, sessions):
    adresse = serveur.adresse
    alice = SessionDuel.creer("Alice", adresse.hote, adresse.port)
    sessions.append(alice)
    attendre(lambda: alice.phase is Phase.SALON, alice)

    bob = SessionDuel.rejoindre("Bob", adresse.hote, adresse.port, "ZZZZZ")
    sessions.append(bob)
    attendre(lambda: bob.phase is Phase.FERMEE, alice, bob)

    assert bob.erreur and "n'existe plus" in bob.message
    assert not alice.salon.complet


def test_le_serveur_lance_apres_le_client_enchaine_sur_le_salon(sessions):
    port = port_libre()
    alice = SessionDuel.creer(
        "Alice", "127.0.0.1", port, delai_nouvel_essai_serveur_s=0.3
    )
    sessions.append(alice)
    attendre(lambda: alice.attend_serveur, alice)
    assert alice.phase is Phase.CONNEXION and not alice.erreur

    with ServeurProcessus(ouvert_au_lan=False, port=port):
        attendre(lambda: alice.phase is Phase.SALON, alice, delai=20.0)
        assert not alice.attend_serveur
        assert alice.salon.salon_id
