"""Les changements d'un salon sont notifiés à tous ses participants connectés.

Avant : seul le demandeur recevait une réponse, l'autre joueur ne savait rien de
l'arrivée, du départ ou de l'état « prêt » de son adversaire. Maintenant : le
demandeur reçoit sa réponse, l'autre participant reçoit un message ``salon``
avec le nouvel état (message déjà défini par le protocole, aucun nouveau type).
"""

import asyncio

from tests.support.network.ws_bench import (
    DELAI_RECONNEXION,
    attendre,
    msg,
    recevoir,
    rien_a_recevoir,
    serveur_banc,  # noqa: F401  (fixture « banc »)
)

PING = {"horodatage_client": 1.0}


async def salon_a_deux(banc):
    """Alice crée un duel, Bob le rejoint ; tous les messages sont consommés."""
    alice = await banc.joueur("Alice")
    bob = await banc.joueur("Bob")
    await alice.ws.send(msg("creer_salon", {"mode": "duel"}))
    salon_id = (await recevoir(alice.ws))["payload"]["salon"]["salon_id"]
    await bob.ws.send(msg("rejoindre_salon", {"salon_id": salon_id}))
    await recevoir(bob.ws)  # sa réponse
    await recevoir(alice.ws)  # la notification d'arrivée
    return alice, bob, salon_id


def pseudos(message):
    return [p["pseudo"] for p in message["payload"]["salon"]["participants"]]


def prets(message):
    return [p["pret"] for p in message["payload"]["salon"]["participants"]]


# ----------------------------------------------------------------------
# Arrivée, prêt, départ
# ----------------------------------------------------------------------


async def test_l_arrivee_d_un_joueur_est_notifiee_au_proprietaire(banc):
    alice = await banc.joueur("Alice")
    bob = await banc.joueur("Bob")
    await alice.ws.send(msg("creer_salon", {"mode": "duel"}))
    salon_id = (await recevoir(alice.ws))["payload"]["salon"]["salon_id"]

    await bob.ws.send(msg("rejoindre_salon", {"salon_id": salon_id}))
    notification = await recevoir(alice.ws)

    assert notification["type"] == "salon"
    assert notification["payload"]["salon"]["salon_id"] == salon_id
    assert pseudos(notification) == ["Alice", "Bob"]
    assert notification["seq"] == 4  # welcome, connecte, réponse à creer_salon


async def test_pret_d_un_joueur_est_notifie_a_l_autre(banc):
    alice, bob, _ = await salon_a_deux(banc)

    await bob.ws.send(msg("pret"))
    notification = await recevoir(alice.ws)
    reponse = await recevoir(bob.ws)

    assert prets(notification) == [False, True]
    assert prets(reponse) == [False, True]


async def test_l_auteur_ne_recoit_pas_sa_propre_notification(banc):
    _, bob, _ = await salon_a_deux(banc)

    await bob.ws.send(msg("pret"))
    await recevoir(bob.ws)  # sa réponse, une seule fois

    await rien_a_recevoir(bob.ws)


async def test_le_depart_d_un_joueur_est_notifie_a_celui_qui_reste(banc):
    alice, bob, _ = await salon_a_deux(banc)

    await bob.ws.send(msg("quitter_salon"))
    notification = await recevoir(alice.ws)
    reponse = await recevoir(bob.ws)

    assert pseudos(notification) == ["Alice"]
    assert pseudos(reponse) == ["Alice"]


async def test_le_depart_du_proprietaire_previent_l_autre_joueur(banc):
    alice, bob, _ = await salon_a_deux(banc)

    await alice.ws.send(msg("quitter_salon"))
    notification = await recevoir(bob.ws)

    assert pseudos(notification) == ["Bob"]
    assert prets(notification) == [False]


async def test_creer_un_salon_ne_notifie_personne_d_autre(banc):
    alice = await banc.joueur("Alice")
    bob = await banc.joueur("Bob")

    await alice.ws.send(msg("creer_salon", {"mode": "duel"}))
    await recevoir(alice.ws)

    await rien_a_recevoir(bob.ws)


async def test_un_salon_solo_n_envoie_rien_en_plus(banc):
    alice = await banc.joueur("Alice")

    await alice.ws.send(msg("creer_salon", {"mode": "solo"}))
    await recevoir(alice.ws)

    await rien_a_recevoir(alice.ws)


# ----------------------------------------------------------------------
# Déconnexion et expiration
# ----------------------------------------------------------------------


async def test_la_deconnexion_d_un_joueur_pret_est_notifiee_a_l_autre(banc):
    alice, bob, _ = await salon_a_deux(banc)
    await alice.ws.send(msg("pret"))
    await recevoir(alice.ws)
    await recevoir(bob.ws)
    # Bob n'est pas prêt : si les deux l'étaient, la partie démarrerait.

    await banc.couper(alice.ws, alice.joueur_id)
    notification = await recevoir(bob.ws)

    assert pseudos(notification) == ["Alice", "Bob"]
    assert prets(notification) == [False, False]  # le prêt d'Alice est annulé


async def test_la_deconnexion_d_un_joueur_pas_pret_ne_notifie_rien(banc):
    alice, bob, _ = await salon_a_deux(banc)

    await banc.couper(alice.ws, alice.joueur_id)

    await rien_a_recevoir(bob.ws)


async def test_l_expiration_d_un_joueur_est_notifiee_a_celui_qui_reste(banc):
    alice, bob, _ = await salon_a_deux(banc)
    await banc.couper(alice.ws, alice.joueur_id)

    banc.horloge.t = DELAI_RECONNEXION
    assert banc.serveur.expirer_joueurs() == [alice.joueur_id]
    notification = await recevoir(bob.ws)

    assert pseudos(notification) == ["Bob"]
    assert notification["payload"]["salon"]["statut"] == "attente"


async def test_la_boucle_d_expiration_notifie_aussi(banc):
    alice, bob, _ = await salon_a_deux(banc)
    await banc.couper(alice.ws, alice.joueur_id)
    banc.serveur.intervalle_expiration_s = 0.01
    banc.serveur._tache_expiration = asyncio.create_task(
        banc.serveur._boucle_expiration()
    )

    banc.horloge.t = DELAI_RECONNEXION + 1
    notification = await recevoir(bob.ws)

    assert pseudos(notification) == ["Bob"]


# ----------------------------------------------------------------------
# Destinataires absents ou remplacés
# ----------------------------------------------------------------------


async def test_un_joueur_deconnecte_est_ignore_sans_erreur(banc):
    alice, bob, _ = await salon_a_deux(banc)
    await banc.couper(alice.ws, alice.joueur_id)  # pas encore expiré

    await bob.ws.send(msg("pret"))
    reponse = await recevoir(bob.ws)

    assert prets(reponse) == [False, True]
    await attendre(lambda: not banc.serveur._taches_fond)


async def test_apres_une_reprise_les_notifications_vont_a_la_nouvelle_connexion(banc):
    alice, bob, _ = await salon_a_deux(banc)
    await banc.couper(alice.ws, alice.joueur_id)
    banc.horloge.t = DELAI_RECONNEXION - 1
    nouvelle, _, _ = await banc.ouvrir("Alice", alice.jeton)
    assert (await recevoir(nouvelle))["type"] == "salon"  # son salon, à la reprise

    await bob.ws.send(msg("pret"))
    notification = await recevoir(nouvelle)

    assert prets(notification) == [False, True]


async def test_une_connexion_remplacee_ne_recoit_plus_rien(banc):
    alice, bob, _ = await salon_a_deux(banc)
    nouvelle, _, _ = await banc.ouvrir(
        "Alice", alice.jeton
    )  # ancienne fermée par le serveur
    await asyncio.wait_for(alice.ws.wait_closed(), timeout=2)
    assert (await recevoir(nouvelle))["type"] == "salon"  # son salon, à la reprise

    await bob.ws.send(msg("pret"))

    assert prets(await recevoir(nouvelle)) == [False, True]


# ----------------------------------------------------------------------
# Un destinataire lent ne bloque personne
# ----------------------------------------------------------------------


async def test_un_destinataire_bloque_ne_retarde_pas_l_auteur(banc, monkeypatch):
    alice, bob, _ = await salon_a_deux(banc)
    canal_alice = banc.serveur.joueurs[alice.joueur_id].canal
    jamais = asyncio.Event()

    async def envoi_bloque(brut):
        await jamais.wait()

    monkeypatch.setattr(canal_alice.ws, "send", envoi_bloque)

    await bob.ws.send(msg("pret"))
    reponse = await recevoir(bob.ws, delai=1.0)  # l'envoi vers Alice est coincé

    assert prets(reponse) == [False, True]


async def test_les_seq_restent_contigus_sous_emissions_concurrentes(banc):
    """Alice reçoit en même temps ses pong et les notifications dues à Bob."""
    alice, bob, _ = await salon_a_deux(banc)
    nombre = 15

    async def pings():
        for i in range(nombre):
            await alice.ws.send(msg("ping", {"horodatage_client": float(i)}))

    async def prets_de_bob():
        for _ in range(nombre):
            await bob.ws.send(msg("pret"))

    await asyncio.gather(pings(), prets_de_bob())
    recus = [await recevoir(alice.ws) for _ in range(2 * nombre)]

    seqs = [m["seq"] for m in recus]
    assert seqs == list(range(seqs[0], seqs[0] + 2 * nombre))
    types = sorted(m["type"] for m in recus)
    assert types == ["pong"] * nombre + ["salon"] * nombre
