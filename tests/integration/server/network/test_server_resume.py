"""Reprise de session, expiration du délai de 60 s et remplacement de connexion.

Vrais WebSocket sur 127.0.0.1, mais une horloge simulée : aucun test n'attend
réellement 60 secondes (decisions.md §5, §9 critères 3 à 6 et 13, §11.1).
"""

import asyncio

from tests.support.network.ws_bench import (
    DELAI_RECONNEXION,
    Banc,
    Horloge,
    attendre,
    msg,
    recevoir,
    serveur_banc,  # noqa: F401  (fixture « banc »)
)

from aiematour.server.websocket_server import (
    CODE_CONNEXION_REMPLACEE,
    ServeurWebSocket,
)

DELAI = DELAI_RECONNEXION


async def creer_salon_duel(ws) -> str:
    await ws.send(msg("creer_salon", {"mode": "duel"}))
    return (await recevoir(ws))["payload"]["salon"]["salon_id"]


# ----------------------------------------------------------------------
# Reprise avant expiration
# ----------------------------------------------------------------------


async def test_reprise_conserve_l_identite_et_renouvelle_le_jeton(banc):
    ws1, _, c1 = await banc.ouvrir("Alice")
    jid, t1 = c1["payload"]["profil"]["joueur_id"], c1["payload"]["jeton_reprise"]
    await banc.couper(ws1, jid)

    banc.horloge.t = DELAI - 1
    _, welcome, c2 = await banc.ouvrir("Alice", t1)

    assert c2["type"] == "connecte"
    assert c2["payload"]["profil"]["joueur_id"] == jid
    assert c2["payload"]["jeton_reprise"] != t1
    # Nouveau flux de séquence : le compteur repart à 1 (decisions.md §6).
    assert (welcome["seq"], c2["seq"]) == (1, 2)
    assert banc.serveur.joueurs[jid].expire_a is None


async def test_la_reprise_conserve_la_place_dans_le_salon(banc):
    ws1, _, c1 = await banc.ouvrir("Alice")
    jid, t1 = c1["payload"]["profil"]["joueur_id"], c1["payload"]["jeton_reprise"]
    salon_id = await creer_salon_duel(ws1)
    await banc.couper(ws1, jid)

    banc.horloge.t = DELAI - 1
    await banc.ouvrir("Alice", t1)

    salon = banc.serveur.salons.salon_du_joueur(jid)
    assert salon is not None and salon.salon_id == salon_id
    assert banc.serveur.salons.obtenir(salon_id).proprietaire_id == jid


async def test_ancien_jeton_refuse_apres_renouvellement(banc):
    ws1, _, c1 = await banc.ouvrir("Alice")
    jid, t1 = c1["payload"]["profil"]["joueur_id"], c1["payload"]["jeton_reprise"]
    await banc.couper(ws1, jid)
    await banc.ouvrir("Alice", t1)  # t1 est consommé

    ws3, _, reponse = await banc.ouvrir("Mallory", t1)

    assert reponse["type"] == "refus"
    assert reponse["payload"]["code"] == "jeton_invalide"
    await asyncio.wait_for(ws3.wait_closed(), timeout=2)
    assert ws3.close_code == 1008


async def test_un_jeton_inconnu_ne_cree_pas_de_joueur(banc):
    _, _, reponse = await banc.ouvrir("Alice", "jeton-qui-n-existe-pas")

    assert reponse["payload"]["code"] == "jeton_invalide"
    assert banc.serveur.joueurs == {}


async def test_deux_reprises_simultanees_avec_le_meme_jeton_une_seule_reussit(banc):
    ws1, _, c1 = await banc.ouvrir("Alice")
    jid, t1 = c1["payload"]["profil"]["joueur_id"], c1["payload"]["jeton_reprise"]
    await banc.couper(ws1, jid)
    (wa, _), (wb, _) = await banc.saluer(), await banc.saluer()

    requete = msg("connexion", {"pseudo": "Alice", "jeton_reprise": t1})
    await asyncio.gather(wa.send(requete), wb.send(requete))
    reponses = await asyncio.gather(recevoir(wa), recevoir(wb))

    assert sorted(r["type"] for r in reponses) == ["connecte", "refus"]


# ----------------------------------------------------------------------
# La dernière connexion remplace la précédente
# ----------------------------------------------------------------------


async def test_la_reprise_ferme_l_ancienne_connexion_encore_ouverte(banc):
    ws1, _, c1 = await banc.ouvrir("Alice")
    jid, t1 = c1["payload"]["profil"]["joueur_id"], c1["payload"]["jeton_reprise"]

    _, _, c2 = await banc.ouvrir("Alice", t1)  # ws1 n'a pas été coupée

    assert c2["type"] == "connecte"
    await asyncio.wait_for(ws1.wait_closed(), timeout=2)
    assert ws1.close_code == CODE_CONNEXION_REMPLACEE
    assert banc.serveur.joueurs[jid].connexion is not None


async def test_la_fermeture_tardive_de_l_ancienne_connexion_ne_deconnecte_pas_le_joueur(
    banc,
):
    """Régression : la fin de l'ancienne connexion marquait le joueur
    déconnecté et relançait son délai alors qu'il était repris sur la nouvelle.
    """
    ws1, _, c1 = await banc.ouvrir("Alice")
    jid, t1 = c1["payload"]["profil"]["joueur_id"], c1["payload"]["jeton_reprise"]
    salon_id = await creer_salon_duel(ws1)
    ws2, _, _ = await banc.ouvrir("Alice", t1)

    await asyncio.wait_for(ws1.wait_closed(), timeout=2)
    # Le serveur a fini de traiter la fermeture de l'ancienne connexion.
    await attendre(lambda: banc.serveur.connexions.compter() == 1)

    joueur = banc.serveur.joueurs[jid]
    assert joueur.connexion is not None
    assert joueur.websocket is not None
    assert joueur.expire_a is None
    # Il n'expire pas, même bien après le délai.
    banc.horloge.t = 10 * DELAI
    assert banc.serveur.expirer_joueurs() == []
    assert banc.serveur.salons.salon_du_joueur(jid).salon_id == salon_id
    # Et la nouvelle connexion répond toujours (après lui avoir redonné son salon).
    assert (await recevoir(ws2))["type"] == "salon"
    await ws2.send(msg("lister_salons"))
    assert (await recevoir(ws2))["type"] == "salons"


async def test_une_connexion_remplacee_ne_peut_plus_agir(banc, monkeypatch):
    """Même si sa fermeture tarde, l'ancienne connexion perd tout pouvoir."""
    monkeypatch.setattr(banc.serveur, "_fermer_en_fond", lambda *a, **k: None)
    ws1, _, c1 = await banc.ouvrir("Alice")
    jid, t1 = c1["payload"]["profil"]["joueur_id"], c1["payload"]["jeton_reprise"]
    await banc.ouvrir("Alice", t1)  # ws1 reste ouverte côté serveur

    await ws1.send(msg("creer_salon", {"mode": "duel"}))
    await asyncio.wait_for(ws1.wait_closed(), timeout=2)

    assert banc.serveur.salons.salon_du_joueur(jid) is None


# ----------------------------------------------------------------------
# Déconnexion : prêt annulé, délai, expiration
# ----------------------------------------------------------------------


async def test_la_deconnexion_demarre_le_delai_de_reprise(banc):
    banc.horloge.t = 100.0
    ws, _, c = await banc.ouvrir("Alice")
    jid = c["payload"]["profil"]["joueur_id"]

    await banc.couper(ws, jid)

    assert banc.serveur.joueurs[jid].expire_a == 100.0 + DELAI


async def test_la_deconnexion_annule_le_pret_de_ce_joueur_seulement(banc):
    wa, _, _ = await banc.ouvrir("Alice")
    wb, _, cb = await banc.ouvrir("Bob")
    bob = cb["payload"]["profil"]["joueur_id"]
    salon_id = await creer_salon_duel(wa)
    await wb.send(msg("rejoindre_salon", {"salon_id": salon_id}))
    await recevoir(wb)
    await recevoir(wa)  # notification de l'arrivée de Bob
    # Seule Alice est prête (si les deux l'étaient, la partie démarrerait).
    await wa.send(msg("pret"))
    await recevoir(wa)
    participants = banc.serveur.salons.obtenir(salon_id).participants
    assert [p.pret for p in participants] == [True, False]

    await banc.couper(wb, bob)  # Bob part : le prêt d'Alice n'est pas touché

    assert [p.pret for p in participants] == [True, False]
    await banc.couper(
        wa, banc.serveur.salons.obtenir(salon_id).participants[0].joueur_id
    )

    assert [p.pret for p in participants] == [False, False]


async def test_le_pret_reste_annule_apres_la_reprise(banc):
    ws1, _, c1 = await banc.ouvrir("Alice")
    jid, t1 = c1["payload"]["profil"]["joueur_id"], c1["payload"]["jeton_reprise"]
    salon_id = await creer_salon_duel(ws1)
    await ws1.send(msg("pret"))
    await recevoir(ws1)
    await banc.couper(ws1, jid)

    await banc.ouvrir("Alice", t1)

    assert banc.serveur.salons.obtenir(salon_id).participants[0].pret is False


async def test_expiration_a_60_s_purge_joueur_jeton_et_salon(banc):
    ws, _, c = await banc.ouvrir("Alice")
    jid, jeton = c["payload"]["profil"]["joueur_id"], c["payload"]["jeton_reprise"]
    salon_id = await creer_salon_duel(ws)
    await banc.couper(ws, jid)

    banc.horloge.t = DELAI - 0.01
    assert banc.serveur.expirer_joueurs() == []
    assert jid in banc.serveur.joueurs

    banc.horloge.t = DELAI
    assert banc.serveur.expirer_joueurs() == [jid]

    assert jid not in banc.serveur.joueurs
    assert jeton not in banc.serveur._jetons
    assert banc.serveur.salons.salon_du_joueur(jid) is None
    assert banc.serveur.salons._salons[salon_id].statut == "ferme"
    assert banc.serveur.salons.lister() == []


async def test_reprise_refusee_apres_expiration_meme_sans_passage_de_la_boucle(banc):
    ws, _, c = await banc.ouvrir("Alice")
    jid, jeton = c["payload"]["profil"]["joueur_id"], c["payload"]["jeton_reprise"]
    await banc.couper(ws, jid)
    banc.horloge.t = DELAI + 1  # personne n'a appelé expirer_joueurs()

    _, _, reponse = await banc.ouvrir("Alice", jeton)

    assert reponse["payload"]["code"] == "jeton_invalide"
    assert jid not in banc.serveur.joueurs


async def test_expiration_du_proprietaire_transfere_le_salon_a_l_autre_joueur(banc):
    wa, _, ca = await banc.ouvrir("Alice")
    wb, _, cb = await banc.ouvrir("Bob")
    alice, bob = (
        ca["payload"]["profil"]["joueur_id"],
        cb["payload"]["profil"]["joueur_id"],
    )
    salon_id = await creer_salon_duel(wa)
    await wb.send(msg("rejoindre_salon", {"salon_id": salon_id}))
    await recevoir(wb)
    await wb.send(msg("pret"))
    await recevoir(wb)
    await banc.couper(wa, alice)

    banc.horloge.t = DELAI
    assert banc.serveur.expirer_joueurs() == [alice]

    salon = banc.serveur.salons.obtenir(salon_id)
    assert salon.statut == "attente"
    assert salon.proprietaire_id == bob
    assert [p.joueur_id for p in salon.participants] == [bob]
    assert salon in banc.serveur.salons.lister()  # de nouveau rejoignable


async def test_un_joueur_connecte_n_expire_jamais(banc):
    _, _, c = await banc.ouvrir("Alice")
    jid = c["payload"]["profil"]["joueur_id"]

    banc.horloge.t = 100 * DELAI

    assert banc.serveur.expirer_joueurs() == []
    assert jid in banc.serveur.joueurs


async def test_un_joueur_d_un_salon_en_cours_est_laisse_a_la_partie(banc):
    """L'abandon d'une partie relève de GestionnaireParties, pas de cette purge."""
    ws, _, c = await banc.ouvrir("Alice")
    jid, jeton = c["payload"]["profil"]["joueur_id"], c["payload"]["jeton_reprise"]
    salon_id = await creer_salon_duel(ws)
    banc.serveur.salons.obtenir(salon_id).statut = "en_cours"
    await banc.couper(ws, jid)

    banc.horloge.t = DELAI + 1

    assert banc.serveur.expirer_joueurs() == []
    assert jid in banc.serveur.joueurs
    # Le jeton, lui, n'est plus valable passé les 60 s.
    _, _, reponse = await banc.ouvrir("Alice", jeton)
    assert reponse["payload"]["code"] == "jeton_invalide"


# ----------------------------------------------------------------------
# Boucle de fond
# ----------------------------------------------------------------------


async def test_la_boucle_de_fond_purge_sans_intervention():
    horloge = Horloge()
    serveur = ServeurWebSocket(
        host="127.0.0.1",
        port=0,
        delai_reconnexion_s=DELAI,
        horloge=horloge,
        intervalle_expiration_s=0.01,
    )
    execution = asyncio.create_task(serveur.demarrer())
    try:
        await attendre(lambda: serveur._tache_expiration is not None)
        port = serveur._server.sockets[0].getsockname()[1]
        banc = Banc(serveur, horloge, port)
        ws, _, c = await banc.ouvrir("Alice")
        jid = c["payload"]["profil"]["joueur_id"]
        await banc.couper(ws, jid)

        horloge.t = DELAI + 1
        await attendre(lambda: jid not in serveur.joueurs)
    finally:
        await serveur.fermer()
        await asyncio.gather(execution, return_exceptions=True)
    assert serveur._tache_expiration is None
