"""Tests de ``LiaisonServeur`` contre un serveur de scène : transport, séquence, reprise."""

from __future__ import annotations

import time

import pytest
from tests.support.client.scene_server import ServeurDeScene, attendre

from aiematour.client.game_client import EtatConnexion
from aiematour.client.link import (
    LiaisonReprise,
    LiaisonServeur,
    MessageRecu,
    ParametresLiaison,
    RuptureSequence,
)


def parametres(serveur_ou_port, **kw) -> ParametresLiaison:
    port = getattr(serveur_ou_port, "port", serveur_ou_port)
    base = {
        "hote": "127.0.0.1",
        "port": port,
        "pseudo": "Bob",
        "delai_reprise": 1.0,
        "delais_nouvel_essai": (0.02, 0.05),
        "delai_ouverture": 2.0,
    }
    return ParametresLiaison(**{**base, **kw})


@pytest.fixture
def serveur():
    s = ServeurDeScene()
    yield s
    s.arreter()


@pytest.fixture
def ouvrir():
    liaisons: list[LiaisonServeur] = []

    def _ouvrir(serveur_ou_port, **kw) -> LiaisonServeur:
        liaison = LiaisonServeur(parametres(serveur_ou_port, **kw))
        liaisons.append(liaison)
        return liaison

    yield _ouvrir
    for liaison in liaisons:
        liaison.fermer()


def collecter(liaison, jusqu_a) -> list:
    """Événements reçus jusqu'à ce que ``jusqu_a(evenements)`` soit vrai."""
    recus: list = []

    def pret() -> bool:
        recus.extend(liaison.recevoir())
        return jusqu_a(recus)

    assert attendre(pret), f"événements reçus : {recus}"
    return recus


def types(evenements) -> list[str]:
    return [e.message["type"] for e in evenements if isinstance(e, MessageRecu)]


def test_transmet_les_messages_dans_l_ordre(serveur, ouvrir):
    liaison = ouvrir(serveur)

    recus = collecter(liaison, lambda e: "snapshot" in types(e))

    assert types(recus) == ["welcome", "connecte", "debut_partie", "snapshot"]
    assert liaison.statut.etat is EtatConnexion.CONNECTEE


def test_envoyer_depose_le_message_et_le_serveur_le_recoit(serveur, ouvrir):
    liaison = ouvrir(serveur)
    collecter(liaison, lambda e: "snapshot" in types(e))

    parti = liaison.envoyer("ping", {"horodatage_client": 1.0})

    assert parti is True
    assert attendre(lambda: any(m["type"] == "ping" for m in serveur.messages_recus))


def test_envoyer_sans_liaison_ouverte_n_envoie_rien_et_rend_faux(serveur, ouvrir):
    serveur.arreter()
    liaison = ouvrir(serveur)

    assert liaison.envoyer("ping", {"horodatage_client": 1.0}) is False


def test_un_message_invalide_est_une_erreur_de_programme(serveur, ouvrir):
    from aiematour.common.protocol import ErreurProtocole

    liaison = ouvrir(serveur)
    collecter(liaison, lambda e: "snapshot" in types(e))

    with pytest.raises(ErreurProtocole):
        liaison.envoyer("ping", {"horodatage_client": float("nan")})


def test_un_trou_de_sequence_est_signale_avant_le_message_qui_le_revele(
    serveur, ouvrir
):
    liaison = ouvrir(serveur)
    collecter(liaison, lambda e: "snapshot" in types(e))

    serveur.snapshot(7, decalage=2)  # deux messages perdus
    recus = collecter(liaison, lambda e: "snapshot" in types(e))

    assert recus[0] == RuptureSequence(attendu=5, recu=7)
    assert types(recus) == ["snapshot"]


def test_un_doublon_est_jete(serveur, ouvrir):
    liaison = ouvrir(serveur)
    collecter(liaison, lambda e: "snapshot" in types(e))

    serveur.snapshot(7)
    serveur.snapshot(99, decalage=-1)  # même seq que le précédent
    serveur.snapshot(8)
    recus = collecter(liaison, lambda e: types(e).count("snapshot") >= 2)
    time.sleep(0.1)
    recus += liaison.recevoir()

    energies = [e.message["payload"]["energie"] for e in recus]
    assert energies == [7.0, 8.0]
    assert not any(isinstance(e, RuptureSequence) for e in recus)


def test_apres_une_coupure_la_liaison_reprend_avec_le_jeton(serveur, ouvrir):
    liaison = ouvrir(serveur)
    collecter(liaison, lambda e: "snapshot" in types(e))

    serveur.couper()
    recus = collecter(liaison, lambda e: any(isinstance(x, LiaisonReprise) for x in e))

    assert serveur.jetons_recus == [None, "jeton-1"]
    # Le ``seq`` repart à 1 sur la nouvelle connexion : ce n'est pas un trou.
    assert not any(isinstance(e, RuptureSequence) for e in recus)
    assert attendre(lambda: liaison.statut.etat is EtatConnexion.CONNECTEE)


def test_apres_la_reprise_les_messages_suivants_sont_acceptes(serveur, ouvrir):
    liaison = ouvrir(serveur)
    collecter(liaison, lambda e: "snapshot" in types(e))
    serveur.couper()
    collecter(liaison, lambda e: types(e).count("snapshot") >= 1 and len(e) >= 3)

    serveur.snapshot(42)
    recus = collecter(
        liaison,
        lambda e: any(
            isinstance(x, MessageRecu) and x.message["payload"].get("energie") == 42.0
            for x in e
        ),
    )

    assert recus


def test_fermer_est_rapide_et_idempotent(serveur, ouvrir):
    liaison = ouvrir(serveur)
    collecter(liaison, lambda e: "snapshot" in types(e))

    debut = time.monotonic()
    liaison.fermer()
    liaison.fermer()

    assert time.monotonic() - debut < 2.0
    assert liaison.statut.etat is EtatConnexion.FERMEE
    assert liaison.envoyer("ping", {"horodatage_client": 1.0}) is False


def test_fermer_envoie_d_abord_ce_qui_est_deja_depose(serveur, ouvrir):
    """« Quitter le salon » puis fermer : le serveur doit recevoir le départ."""
    liaison = ouvrir(serveur)
    collecter(liaison, lambda e: "snapshot" in types(e))

    assert liaison.envoyer("ping", {"horodatage_client": 1.0})
    liaison.fermer()

    assert attendre(lambda: any(m["type"] == "ping" for m in serveur.messages_recus))


def test_une_adresse_injoignable_ferme_tout_de_suite_avec_un_message(serveur, ouvrir):
    port = serveur.port
    serveur.arreter()

    liaison = ouvrir(port)

    assert attendre(lambda: liaison.statut.etat is EtatConnexion.FERMEE)
    assert f"127.0.0.1:{port}" in liaison.statut.message


# ----------------------------------------------------------------------
# Enveloppes serveur invalides (ignorées sans fermer la liaison)
# ----------------------------------------------------------------------


def test_un_message_serveur_sans_seq_est_ignore_sans_rompre_la_liaison(serveur, ouvrir):
    liaison = ouvrir(serveur)
    collecter(liaison, lambda e: "snapshot" in types(e))

    serveur.emettre_brut(
        '{"version_protocole":"1.0","type":"pong","payload":{"horodatage_client":1}}'
    )
    serveur.snapshot(5)
    recus = collecter(liaison, lambda e: "snapshot" in types(e))

    assert types(recus) == ["snapshot"]
    assert not any(isinstance(e, RuptureSequence) for e in recus)
    assert liaison.statut.etat is EtatConnexion.CONNECTEE


def test_un_seq_nul_ou_non_entier_est_ignore_sans_creer_de_trou(serveur, ouvrir):
    liaison = ouvrir(serveur)
    collecter(liaison, lambda e: "snapshot" in types(e))

    for brut in (
        '{"version_protocole":"1.0","type":"pong","seq":0,"payload":{"horodatage_client":1}}',
        '{"version_protocole":"1.0","type":"pong","seq":-3,"payload":{"horodatage_client":1}}',
        '{"version_protocole":"1.0","type":"pong","seq":"abc","payload":{"horodatage_client":1}}',
    ):
        serveur.emettre_brut(brut)
    serveur.snapshot(6)
    recus = collecter(liaison, lambda e: "snapshot" in types(e))

    assert types(recus) == ["snapshot"]
    assert not any(isinstance(e, RuptureSequence) for e in recus)
    assert liaison.statut.etat is EtatConnexion.CONNECTEE


def test_un_type_serveur_inconnu_est_ignore(serveur, ouvrir):
    liaison = ouvrir(serveur)
    collecter(liaison, lambda e: "snapshot" in types(e))

    serveur.emettre_brut(
        '{"version_protocole":"1.0","type":"teleportation","seq":99,'
        '"payload":{}}'
    )
    # Le seq 99 n'a pas été accepté : le prochain message légitime reprend
    # la numérotation du serveur de scène (pas un trou côté client).
    serveur.snapshot(3)
    recus = collecter(liaison, lambda e: "snapshot" in types(e))

    assert types(recus) == ["snapshot"]
    assert not any(isinstance(e, RuptureSequence) for e in recus)
