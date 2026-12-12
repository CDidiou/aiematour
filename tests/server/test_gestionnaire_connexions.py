"""Tests de l'attribution de seq par connexion."""

import threading

import pytest

from aiematour.server.gestionnaire_connexions import (
    Connexion,
    EtatConnexion,
    GestionnaireConnexions,
    preparer_enveloppe_serveur,
)


def test_premier_seq_vaut_1():
    c = Connexion()
    assert c.dernier_seq_emis == 0
    assert c.prochain_seq() == 1
    assert c.dernier_seq_emis == 1


def test_seq_incremente_strictement():
    c = Connexion()
    assert c.prochain_seq() == 1
    assert c.prochain_seq() == 2
    assert c.prochain_seq() == 3
    assert c.dernier_seq_emis == 3


def test_chaque_connexion_a_son_propre_flux():
    c1 = Connexion()
    c2 = Connexion()
    assert c1.prochain_seq() == 1
    assert c1.prochain_seq() == 2
    assert c2.prochain_seq() == 1  # flux indépendant
    assert c1.prochain_seq() == 3
    assert c2.prochain_seq() == 2


def test_nouvelle_connexion_repart_a_1():
    """Simule une reconnexion : nouveau flux seq même si le joueur est le même."""
    gestionnaire = GestionnaireConnexions()
    c1 = gestionnaire.creer()
    assert gestionnaire.prochain_seq(c1.connexion_id) == 1
    assert gestionnaire.prochain_seq(c1.connexion_id) == 2
    gestionnaire.fermer(c1.connexion_id)

    c2 = gestionnaire.creer()  # reconnexion
    assert c2.connexion_id != c1.connexion_id
    assert gestionnaire.prochain_seq(c2.connexion_id) == 1


def test_preparer_enveloppe_attribue_seq():
    c = Connexion()
    msg1 = preparer_enveloppe_serveur(
        "welcome",
        {"version_serveur": "1.0", "version_acceptee": True},
        connexion=c,
    )
    assert msg1["seq"] == 1
    assert msg1["type"] == "welcome"
    assert msg1["version_protocole"] == "1.0"
    assert "partie_id" not in msg1
    assert "tick" not in msg1

    msg2 = preparer_enveloppe_serveur(
        "snapshot",
        {"etat": "en_cours"},
        connexion=c,
        partie_id="partie-abc",
        tick=42,
    )
    assert msg2["seq"] == 2
    assert msg2["partie_id"] == "partie-abc"
    assert msg2["tick"] == 42


def test_seq_thread_safe():
    """Plusieurs threads qui demandent des seq n'obtiennent pas de doublons."""
    c = Connexion()
    resultats: list[int] = []
    verrou = threading.Lock()

    def worker():
        for _ in range(50):
            s = c.prochain_seq()
            with verrou:
                resultats.append(s)

    threads = [threading.Thread(target=worker) for _ in range(4)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    assert sorted(resultats) == list(range(1, 201))
    assert len(set(resultats)) == 200


def test_refus_seq_sur_connexion_fermee():
    """Une connexion fermée n'est plus utilisable pour attribuer un seq."""
    # Cas objet encore référencé
    c = Connexion()
    c.fermer()
    # Le gestionnaire retire la connexion ; l'appel direct sur l'objet
    # reste possible mais l'état FERMEE est détecté par le raccourci.
    gestionnaire = GestionnaireConnexions()
    c2 = gestionnaire.creer()
    gestionnaire.fermer(c2.connexion_id)
    with pytest.raises(KeyError):
        gestionnaire.prochain_seq(c2.connexion_id)


def test_cycle_etats_handshake():
    c = Connexion()
    assert c.etat == EtatConnexion.EN_ATTENTE
    c.accepter_protocole()
    assert c.etat == EtatConnexion.PROTOCOLE_ACCEPTE
    c.associer_joueur("joueur-42")
    assert c.etat == EtatConnexion.IDENTIFIEE
    assert c.joueur_id == "joueur-42"
    c.fermer()
    assert c.etat == EtatConnexion.FERMEE
    assert c.joueur_id is None
