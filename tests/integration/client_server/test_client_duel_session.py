"""``SessionDuel`` : le parcours héberger / rejoindre, salon, partie, retour au salon.

Liaison, serveur et partie sont des doubles (``fake_duel``) : chaque test écrit
les messages du serveur un par un et lit ce que la session a envoyé.
"""

from tests.support.client.fake_duel import (
    HOTE,
    INVITE,
    SALON_ID,
    Banc,
    FauxServeur,
    PartieEspion,
    banc_hote,
    banc_invite,
    hote_au_salon,
    invite_au_salon,
    message,
    msg_debut,
    msg_fin,
    msg_refus,
    msg_salon,
    msg_salons,
    msg_snapshot,
    participant,
    salon,
)

from aiematour.client.game_client import EtatConnexion
from aiematour.client.local_server import PortOccupeErreur, ServeurLocalErreur
from aiematour.client.session_duel import (
    DELAI_NOUVELLE_RECHERCHE_S,
    Phase,
    SessionDuel,
    VueSalon,
    vue_salon,
)

DEUX = [participant("Alice", HOTE), participant("Bob", INVITE, camp="B")]


# ----------------------------------------------------------------------
# 2.1 Hébergement : serveur local -> connexion -> salon
# ----------------------------------------------------------------------


def test_heberger_demarre_le_serveur_puis_se_connecte_puis_cree_le_salon():
    banc, serveur = banc_hote()
    assert banc.session.phase is Phase.DEMARRAGE
    assert banc.session.est_hote

    banc.jusqu_a(lambda: banc.liaisons)  # le serveur a répondu : la liaison s'ouvre
    assert banc.session.phase is Phase.CONNEXION
    assert (banc.liaison.parametres.hote, banc.liaison.parametres.port) == (
        "127.0.0.1",
        8765,
    )
    assert banc.liaison.parametres.pseudo == "Alice"
    banc.avancer()
    assert banc.liaison.types_envoyes() == []  # pas de salon avant la connexion

    banc.liaison.connecter(HOTE)
    banc.avancer()
    assert banc.liaison.envoyes == [("creer_salon", {"mode": "duel"}, {})]

    banc.liaison.recoit(msg_salon([participant("Alice", HOTE)]))
    banc.avancer()
    assert banc.session.phase is Phase.SALON
    assert [j.pseudo for j in banc.session.salon.joueurs] == ["Alice"]
    assert serveur.arrets == 0


def test_l_hote_connait_l_adresse_a_communiquer():
    banc, _ = hote_au_salon()

    assert banc.session.adresse_partage == "192.168.1.20:8765"


def test_l_adresse_a_communiquer_se_rabat_sur_la_boucle_locale_sans_reseau():
    banc, _ = banc_hote(adresse_lan_hote=lambda: None)
    banc.jusqu_a(lambda: banc.liaisons)

    assert banc.session.adresse_partage == "127.0.0.1:8765"


def test_un_port_occupe_ne_laisse_ni_salon_ni_serveur_ni_liaison():
    banc, serveur = banc_hote(FauxServeur(echec=PortOccupeErreur(8765)))

    banc.jusqu_a(lambda: banc.session.phase is Phase.FERMEE)

    assert banc.session.erreur
    assert "port 8765 est déjà utilisé" in banc.session.message
    assert banc.liaisons == []  # aucune connexion, donc aucun salon créé
    assert serveur.arrets >= 1  # rien ne reste actif


def test_un_serveur_qui_s_arrete_au_demarrage_est_explique():
    erreur = ServeurLocalErreur("Le serveur s'est arrêté (code 1) : boom")
    banc, serveur = banc_hote(FauxServeur(echec=erreur))

    banc.jusqu_a(lambda: banc.session.phase is Phase.FERMEE)

    assert banc.session.erreur
    assert banc.session.message.startswith("Le serveur local n'a pas pu démarrer.")
    assert banc.liaisons == []
    assert serveur.arrets >= 1


def test_une_liaison_impossible_arrete_le_serveur_qu_on_vient_de_lancer():
    banc, serveur = banc_hote()
    banc.jusqu_a(lambda: banc.liaisons)

    banc.liaison.morte("Impossible de joindre le serveur 127.0.0.1:8765.")
    banc.avancer()

    assert banc.session.phase is Phase.FERMEE and banc.session.erreur
    assert "Impossible de joindre le serveur" in banc.session.message
    assert serveur.arrets == 1  # pas d'orphelin


def test_un_salon_refuse_a_la_creation_arrete_le_serveur():
    banc, serveur = banc_hote()
    banc.jusqu_a(lambda: banc.liaisons)
    banc.liaison.connecter(HOTE)
    banc.avancer()

    banc.liaison.recoit(msg_refus("deja_dans_un_salon", "creer_salon"))
    banc.avancer()

    assert banc.session.phase is Phase.FERMEE and banc.session.erreur
    assert banc.session.message == "Vous êtes déjà dans un salon."
    assert serveur.arrets == 1
    assert banc.liaison.fermee


def test_un_serveur_qui_ne_repond_pas_a_la_creation_est_abandonne():
    banc, serveur = banc_hote(delai_reponse_s=2.0)
    banc.jusqu_a(lambda: banc.liaisons)
    banc.liaison.connecter(HOTE)
    banc.avancer()  # creer_salon envoyé

    banc.avancer(1.0)
    assert banc.session.phase is Phase.CONNEXION  # patience
    banc.avancer(1.5)

    assert banc.session.phase is Phase.FERMEE and banc.session.erreur
    assert banc.session.message == "Le serveur ne répond pas."
    assert serveur.arrets == 1


def test_annuler_pendant_le_demarrage_n_attend_pas_et_n_ouvre_aucune_liaison():
    banc, serveur = banc_hote(FauxServeur(bloque=True))
    assert banc.session.phase is Phase.DEMARRAGE
    banc.avancer(images=3)  # l'interface continue de tourner

    banc.session.fermer()
    serveur.liberer.set()  # le serveur finit de démarrer après l'annulation
    banc.session._demarrage._fil.join(2)

    assert banc.session.phase is Phase.FERMEE and not banc.session.erreur
    assert banc.liaisons == []
    assert serveur.arrets >= 2  # arrêté à l'annulation, puis dès qu'il a répondu


# ----------------------------------------------------------------------
# 2.2 Rejoindre : adresse et port saisis -> salon de l'hôte
# ----------------------------------------------------------------------


def test_rejoindre_se_connecte_a_l_adresse_saisie_et_entre_dans_le_salon_ouvert():
    banc = banc_invite()
    assert banc.session.phase is Phase.CONNEXION and not banc.session.est_hote
    assert (banc.liaison.parametres.hote, banc.liaison.parametres.port) == (
        "192.168.1.20",
        8765,
    )
    assert banc.liaison.parametres.pseudo == "Bob"

    banc.liaison.connecter(INVITE)
    banc.avancer()
    assert banc.liaison.types_envoyes() == ["lister_salons"]

    banc.liaison.recoit(msg_salons(salon([participant("Alice", HOTE)])))
    banc.avancer()
    assert banc.liaison.envoyes[-1] == (
        "rejoindre_salon",
        {"salon_id": SALON_ID},
        {},
    )

    banc.liaison.recoit(msg_salon(DEUX))
    banc.avancer()
    assert banc.session.phase is Phase.SALON
    assert [j.pseudo for j in banc.session.salon.joueurs] == ["Alice", "Bob"]


def test_l_invite_ignore_les_salons_pleins_solo_ou_en_cours():
    banc = banc_invite()
    banc.liaison.connecter(INVITE)
    banc.avancer()
    ferme_aux_invites = [
        salon(DEUX, salon_id="plein"),
        salon([participant("Zoé", "z")], mode="solo", salon_id="solo"),
        salon([participant("Léo", "l")], statut="en_cours", salon_id="en-cours"),
        salon([participant("Ana", "a")], salon_id="bon"),
    ]

    banc.liaison.recoit(msg_salons(*ferme_aux_invites))
    banc.avancer()

    assert banc.liaison.envoyes[-1][1] == {"salon_id": "bon"}


def test_sans_salon_ouvert_l_invite_reessaie_puis_explique():
    banc = banc_invite()
    banc.liaison.connecter(INVITE)
    banc.avancer()

    for _ in range(3):
        banc.liaison.recoit(msg_salons())
        banc.avancer()
        banc.avancer(DELAI_NOUVELLE_RECHERCHE_S + 0.1)

    assert banc.session.phase is Phase.FERMEE and banc.session.erreur
    assert "Aucun salon ouvert" in banc.session.message
    assert banc.liaison.types_envoyes().count("lister_salons") == 3
    assert banc.liaison.fermee


def test_l_invite_trouve_le_salon_a_la_deuxieme_recherche():
    """L'hôte n'avait pas encore créé son salon à la première."""
    banc = banc_invite()
    banc.liaison.connecter(INVITE)
    banc.avancer()
    banc.liaison.recoit(msg_salons())
    banc.avancer()
    assert banc.session.phase is Phase.CONNEXION

    banc.avancer(DELAI_NOUVELLE_RECHERCHE_S + 0.1)
    assert banc.liaison.types_envoyes().count("lister_salons") == 2
    banc.liaison.recoit(msg_salons(salon([participant("Alice", HOTE)])))
    banc.avancer()

    assert banc.liaison.envoyes[-1][0] == "rejoindre_salon"


def test_un_salon_devenu_complet_est_refuse_avec_un_message_clair():
    banc = banc_invite()
    banc.liaison.connecter(INVITE)
    banc.avancer()
    banc.liaison.recoit(msg_salons(salon([participant("Alice", HOTE)])))
    banc.avancer()

    banc.liaison.recoit(msg_refus("salon_complet", "rejoindre_salon"))
    banc.avancer()

    assert banc.session.phase is Phase.FERMEE and banc.session.erreur
    assert "complet" in banc.session.message


def test_un_serveur_injoignable_donne_un_message_qui_aide_l_invite():
    banc = banc_invite()

    banc.liaison.morte("Impossible de joindre le serveur 192.168.1.20:8765.")
    banc.avancer()

    assert banc.session.phase is Phase.FERMEE and banc.session.erreur
    message = banc.session.message
    assert message.startswith("Impossible de joindre le serveur 192.168.1.20:8765.")
    assert "adresse" in message and "pare-feu" in message


def test_un_refus_d_identification_laisse_la_liaison_expliquer():
    banc = banc_invite()
    banc.liaison.recoit(msg_refus("jeton_invalide", "connexion"))
    banc.avancer()
    assert banc.session.phase is Phase.CONNEXION  # on attend le statut de la liaison

    banc.liaison.morte("Session expirée : la partie a été abandonnée.")
    banc.avancer()

    assert banc.session.message.startswith("Session expirée")


# ----------------------------------------------------------------------
# 2.3 Salon : attente, prêt, démarrage
# ----------------------------------------------------------------------


def test_consignes_du_salon_selon_l_avancement():
    seul = vue_salon(salon([participant("Alice", HOTE)]), HOTE)
    assert seul.consigne == "En attente d'un second joueur…"
    assert not seul.peut_se_declarer_pret  # personne à affronter

    a_deux = vue_salon(salon(DEUX), HOTE)
    assert a_deux.consigne.startswith("Cliquez sur « Prêt »")
    assert a_deux.peut_se_declarer_pret

    moi_pret = vue_salon(salon([participant("Alice", HOTE, pret=True), DEUX[1]]), HOTE)
    assert moi_pret.consigne == "En attente de Bob…"
    assert not moi_pret.peut_se_declarer_pret

    en_cours = vue_salon(salon(DEUX, statut="en_cours"), HOTE)
    assert en_cours.consigne == "La partie démarre…"
    assert not en_cours.peut_se_declarer_pret


def test_deux_joueurs_de_meme_pseudo_se_distinguent_par_leur_identifiant():
    vue = vue_salon(
        salon([participant("Joueur", HOTE), participant("Joueur", INVITE, camp="B")]),
        INVITE,
    )

    assert [j.moi for j in vue.joueurs] == [False, True]
    assert vue.moi.camp == "B"
    assert vue.adversaire.camp == "A"


def test_un_joueur_seul_ne_peut_pas_se_declarer_pret():
    banc, _ = hote_au_salon()

    banc.session.pret()

    assert "pret" not in banc.liaison.types_envoyes()


def test_se_declarer_pret_envoie_une_seule_fois_puis_attend_l_adversaire():
    banc = invite_au_salon()

    banc.session.pret()
    banc.session.pret()  # double clic
    assert banc.liaison.types_envoyes().count("pret") == 1

    banc.liaison.recoit(
        msg_salon(
            [
                participant("Alice", HOTE),
                participant("Bob", INVITE, pret=True, camp="B"),
            ]
        )
    )
    banc.avancer()
    assert banc.session.salon.consigne == "En attente de Alice…"
    assert banc.session.phase is Phase.SALON  # le serveur décide du démarrage


def test_l_arrivee_d_un_second_joueur_est_visible_au_salon_de_l_hote():
    banc, _ = hote_au_salon()
    assert not banc.session.salon.complet

    banc.liaison.recoit(msg_salon(DEUX))
    banc.avancer()

    assert banc.session.salon.complet
    assert banc.session.salon.peut_se_declarer_pret


def test_la_partie_demarre_quand_le_serveur_l_annonce():
    banc = invite_au_salon()
    banc.session.pret()
    banc.liaison.recoit(
        msg_salon(
            [
                participant("Alice", HOTE, pret=True),
                participant("Bob", INVITE, pret=True, camp="B"),
            ],
            statut="en_cours",
        ),
        msg_debut(),
        msg_snapshot(),
    )

    banc.avancer()

    assert banc.session.phase is Phase.PARTIE
    assert banc.session.partie is banc.partie
    assert banc.partie.types_recus() == ["debut_partie", "snapshot"]


def test_un_refus_de_pret_n_arrete_pas_la_session():
    banc = invite_au_salon()

    banc.liaison.recoit(msg_refus("salon_non_disponible", "pret"))
    banc.avancer()

    assert banc.session.phase is Phase.SALON
    assert "plus de changement" in banc.session.notice


def test_les_notices_disparaissent_d_elles_memes():
    banc = invite_au_salon()
    banc.liaison.recoit(msg_refus("salon_non_disponible", "pret"))
    banc.avancer()

    banc.avancer(5.0)

    assert banc.session.notice is None


def test_la_perte_du_joueur_dans_le_salon_ferme_la_session():
    banc = invite_au_salon()

    banc.liaison.recoit(msg_salon([participant("Alice", HOTE)]))  # plus Bob
    banc.avancer()

    assert banc.session.phase is Phase.FERMEE and banc.session.erreur


# ----------------------------------------------------------------------
# 2.4 Partie, fin de partie, navigation
# ----------------------------------------------------------------------


def en_partie(banc):
    banc.liaison.recoit(msg_salon(DEUX, statut="en_cours"), msg_debut(), msg_snapshot())
    banc.avancer()
    assert banc.session.phase is Phase.PARTIE
    return banc


def test_la_partie_ne_recoit_que_les_messages_de_jeu():
    banc = en_partie(invite_au_salon())

    banc.liaison.recoit(msg_snapshot(2), msg_salon(DEUX, statut="en_cours"))
    banc.avancer()

    assert banc.partie.types_recus() == ["debut_partie", "snapshot", "snapshot"]
    assert banc.session.salon.statut == "en_cours"  # le salon vit sa vie à côté


def test_les_refus_d_action_vont_a_la_partie_les_autres_a_la_session():
    banc = en_partie(invite_au_salon())

    banc.liaison.recoit(
        msg_refus("energie_insuffisante", "action"),
        msg_refus("salon_non_disponible", "pret"),
    )
    banc.avancer()

    assert banc.partie.types_recus().count("refus") == 1
    assert banc.session.notice is not None


def test_la_fin_de_partie_conserve_le_salon_et_la_session():
    banc = en_partie(invite_au_salon())

    banc.liaison.recoit(
        msg_fin("abandon"),
        msg_salon(DEUX, statut="attente"),  # le serveur annonce le salon conservé
    )
    banc.avancer()

    assert banc.session.partie_terminee
    assert banc.session.raison_fin == "abandon"
    assert banc.session.phase is Phase.PARTIE  # le joueur lit le résultat
    assert banc.session.salon.statut == "attente"  # salon déjà à jour derrière
    assert not banc.liaison.fermee


def test_quitter_une_partie_terminee_ramene_au_salon_sans_abandon():
    banc = en_partie(invite_au_salon())
    banc.liaison.recoit(msg_fin(), msg_salon(DEUX))
    banc.avancer()

    banc.session.quitter_partie()

    assert banc.session.phase is Phase.SALON
    assert banc.session.partie is None and banc.partie.fermee
    assert "abandonner" not in banc.liaison.types_envoyes()
    assert banc.session.salon.statut == "attente"
    assert banc.session.salon.peut_se_declarer_pret  # on peut rejouer


def test_quitter_une_partie_en_cours_l_abandonne_et_ramene_au_salon():
    banc = en_partie(invite_au_salon())

    banc.session.quitter_partie()

    assert banc.liaison.envoyes[-1] == ("abandonner", {}, {"partie_id": "partie-1"})
    assert banc.session.phase is Phase.SALON
    assert banc.partie.fermee
    assert not banc.liaison.fermee  # la session continue


def test_quitter_une_partie_deja_terminee_cote_serveur_n_envoie_pas_d_abandon():
    """Le joueur appuie sur Échap juste après la fin : sans double abandon."""
    banc = en_partie(invite_au_salon())
    banc.liaison.recoit(msg_fin())
    banc.avancer()

    banc.session.quitter_partie()

    assert "abandonner" not in banc.liaison.types_envoyes()


def test_les_messages_tardifs_d_une_partie_quittee_sont_ignores():
    banc = en_partie(invite_au_salon())
    banc.session.quitter_partie()

    banc.liaison.recoit(msg_snapshot(9), msg_fin("abandon"))
    banc.avancer()

    assert banc.session.phase is Phase.SALON
    assert banc.partie.types_recus() == ["debut_partie", "snapshot"]
    assert banc.session.raison_fin is None or banc.session.partie is None


def test_on_rejoue_dans_le_meme_salon_avec_une_nouvelle_partie():
    banc = en_partie(invite_au_salon())
    banc.liaison.recoit(msg_fin(), msg_salon(DEUX))
    banc.avancer()
    banc.session.quitter_partie()
    banc.session.pret()
    assert banc.liaison.types_envoyes().count("pret") == 1

    banc.liaison.recoit(
        msg_salon(DEUX, statut="en_cours"),
        msg_debut("partie-2"),
        msg_snapshot(1, "partie-2"),
    )
    banc.avancer()

    assert banc.session.phase is Phase.PARTIE
    assert len(banc.parties) == 2 and banc.session.partie is banc.partie
    assert banc.session.partie_terminee is False
    assert banc.session.raison_fin is None


def test_on_peut_se_redeclarer_pret_a_chaque_manche():
    banc = en_partie(invite_au_salon())
    banc.session.pret()  # sans effet en partie
    banc.liaison.recoit(msg_fin(), msg_salon(DEUX))
    banc.avancer()
    banc.session.quitter_partie()

    banc.session.pret()

    assert banc.liaison.types_envoyes().count("pret") == 1


def test_quitter_le_salon_cote_invite_previent_le_serveur_puis_ferme():
    banc = invite_au_salon()

    banc.session.quitter_salon()

    assert banc.liaison.envoyes[-1][0] == "quitter_salon"
    assert banc.liaison.fermee
    assert banc.session.phase is Phase.FERMEE and not banc.session.erreur
    assert banc.session.message == "Salon quitté."


def test_quitter_le_salon_cote_hote_arrete_le_serveur_apres_la_liaison():
    banc, serveur = hote_au_salon()

    banc.session.quitter_salon()

    assert banc.liaison.envoyes[-1][0] == "quitter_salon"
    assert banc.session.phase is Phase.FERMEE and not banc.session.erreur
    assert serveur.arrets == 1
    # La liaison part d'abord (le départ est envoyé), le serveur ensuite.
    assert banc.journal == ["liaison fermée", "serveur arrêté"]


def test_quitter_le_salon_en_pleine_partie_abandonne_d_abord():
    banc = en_partie(invite_au_salon())

    banc.session.quitter_salon()

    types = banc.liaison.types_envoyes()
    assert "abandonner" in types and "quitter_salon" not in types
    assert banc.session.phase is Phase.FERMEE


def test_fermer_l_application_arrete_le_serveur_et_se_repete_sans_effet():
    banc, serveur = hote_au_salon()

    banc.session.fermer()
    banc.session.fermer()

    assert banc.session.phase is Phase.FERMEE
    assert serveur.arrets == 1
    assert banc.liaison.fermee


def test_une_session_fermee_ne_traite_plus_rien():
    banc, _ = hote_au_salon()
    banc.session.fermer()
    deja_envoyes = list(banc.liaison.envoyes)

    banc.liaison.recoit(msg_salon(DEUX))
    banc.avancer()
    banc.session.pret()

    assert banc.session.phase is Phase.FERMEE
    assert banc.liaison.envoyes == deja_envoyes


# ----------------------------------------------------------------------
# 2.5 États de connexion (nominal)
# ----------------------------------------------------------------------


def test_la_connexion_de_la_session_est_celle_de_la_liaison():
    banc = invite_au_salon()
    assert banc.session.connexion.etat is EtatConnexion.CONNECTEE

    banc.liaison.coupee()

    assert banc.session.connexion.etat is EtatConnexion.RECONNEXION
    banc.avancer()
    assert banc.session.phase is Phase.SALON  # on attend la reprise, on ne ferme pas


def test_une_reprise_reussie_est_annoncee_puis_oubliee():
    banc = invite_au_salon()
    banc.liaison.coupee()
    banc.avancer()

    banc.liaison.connecter(INVITE)
    banc.liaison.reprise()
    banc.avancer()

    assert banc.session.connexion.etat is EtatConnexion.CONNECTEE
    assert banc.session.notice == "Connexion rétablie."
    banc.avancer(5.0)
    assert banc.session.notice is None


def test_au_retour_le_salon_est_remplace_par_celui_que_le_serveur_renvoie():
    banc = invite_au_salon()
    banc.liaison.coupee()
    banc.liaison.connecter(INVITE)
    banc.liaison.reprise()

    banc.liaison.recoit(
        msg_salon(
            [
                participant("Alice", HOTE, pret=True),
                participant("Bob", INVITE, camp="B"),
            ]
        )
    )
    banc.avancer()

    assert banc.session.salon.adversaire.pret  # ce qui a changé pendant l'absence


def test_la_reprise_est_transmise_a_la_partie_pour_renvoyer_ses_poses():
    banc = en_partie(invite_au_salon())

    banc.liaison.reprise()
    banc.avancer()

    kinds = [type(e).__name__ for e in banc.partie.evenements]
    assert "LiaisonReprise" in kinds


def test_la_partie_est_dite_suspendue_apres_un_silence_du_serveur():
    banc = en_partie(invite_au_salon())
    assert not banc.session.partie_suspendue

    banc.partie.secondes_sans_snapshot = 2.0

    assert banc.session.partie_suspendue


def test_la_partie_n_est_pas_dite_suspendue_si_la_liaison_est_coupee_ou_finie():
    banc = en_partie(invite_au_salon())
    banc.partie.secondes_sans_snapshot = 5.0

    banc.liaison.coupee()
    assert not banc.session.partie_suspendue  # c'est la coupure qu'on affiche

    banc.liaison.connecter(INVITE)
    banc.partie.issue = "victoire"
    assert not banc.session.partie_suspendue  # la partie est finie


def test_la_perte_definitive_de_la_liaison_ferme_la_session_avec_son_message():
    banc, serveur = hote_au_salon()

    banc.liaison.morte("Connexion perdue : le délai de reprise est dépassé.")
    banc.avancer()

    assert banc.session.phase is Phase.FERMEE and banc.session.erreur
    assert banc.session.message == "Connexion perdue : le délai de reprise est dépassé."
    assert serveur.arrets == 1


def test_la_perte_definitive_en_partie_ferme_aussi_la_partie():
    banc = en_partie(invite_au_salon())

    banc.liaison.morte("Session expirée : la partie a été abandonnée.")
    banc.avancer()

    assert banc.session.phase is Phase.FERMEE
    assert banc.session.partie is None and banc.partie.fermee


# ----------------------------------------------------------------------
# Intégration avec la vraie PartieReseau
# ----------------------------------------------------------------------


def test_la_vraie_partie_reseau_construit_sa_vue_depuis_la_liaison_partagee():
    from tests.support.client.fake_duel import Banc, message
    from tests.support.client.scene_server import (
        PARTIE_ID,
        PORTEE_TOUR,
        catalogue,
        etat_public,
    )

    from aiematour.client.session_duel import SessionDuel

    def fabriquer(banc):
        return SessionDuel.rejoindre(
            "Bob", "127.0.0.1", 8765, fabrique_liaison=banc.fabrique_liaison
        )  # PartieReseau par défaut

    banc = Banc(fabriquer)
    banc.liaison.connecter(INVITE)
    banc.avancer()
    banc.liaison.recoit(msg_salons(salon([participant("Alice", HOTE)])))
    banc.avancer()
    debut = message(
        "debut_partie",
        {
            "salon_id": SALON_ID,
            "camp": "B",
            "catalogue": catalogue(),
            "portee_tour": PORTEE_TOUR,
            "graine": 1,
        },
        partie_id=PARTIE_ID,
    )
    snapshot = message(
        "snapshot", etat_public(1, camp="B"), partie_id=PARTIE_ID, tick=1
    )

    banc.liaison.recoit(msg_salon(DEUX, statut="en_cours"), debut, snapshot)
    banc.avancer(0.5, images=4)

    assert banc.session.phase is Phase.PARTIE
    vue = banc.session.partie.vue()
    assert vue is not None and vue.mon_camp.value == "B"
    assert not isinstance(banc.session.partie, PartieEspion)
    banc.session.quitter_partie()
    assert banc.session.phase is Phase.SALON
    assert (
        not banc.liaison.fermee
    )  # PartieReseau.fermer() ne ferme pas la liaison commune


def test_les_modeles_de_salon_sont_immuables():
    vue = VueSalon("attente", ())

    try:
        vue.statut = "ferme"  # type: ignore[misc]
    except AttributeError:
        return
    raise AssertionError("VueSalon doit être immuable")


def test_un_port_zero_laisse_le_systeme_choisir(monkeypatch):
    from aiematour.client import session_duel

    recus = {}

    class Serveur(FauxServeur):
        def __init__(self, **options):
            super().__init__(bloque=True)
            recus.update(options)

    monkeypatch.setattr(session_duel, "ServeurLocal", Serveur)

    session = session_duel.SessionDuel.heberger(
        "Alice", 0, serveur=None, fabrique_liaison=lambda p: None
    )
    session.fermer()

    assert recus == {"ouvert_au_lan": True, "port": None}


# ----------------------------------------------------------------------
# Solo V3 : serveur indépendant, salon et démarrage automatiques
# ----------------------------------------------------------------------


def _banc_solo(difficulte="difficile"):
    def fabriquer(banc):
        return SessionDuel.solo(
            "Alice",
            "127.0.0.1",
            8766,
            difficulte=difficulte,
            fabrique_liaison=banc.fabrique_liaison,
            fabrique_partie=banc.fabrique_partie,
        )

    return Banc(fabriquer)


def test_solo_cree_un_salon_et_se_declare_pret_automatiquement():
    banc = _banc_solo()
    banc.liaison.connecter(HOTE)
    banc.avancer()

    assert banc.liaison.envoyes == [
        ("creer_salon", {"mode": "solo", "difficulte": "difficile"}, {})
    ]

    banc.liaison.recoit(
        message("salon", {"salon": salon([participant("Alice", HOTE)], mode="solo")})
    )
    banc.avancer()

    assert banc.session.phase is Phase.SALON
    assert banc.session.salon.mode == "solo"
    assert banc.liaison.types_envoyes() == ["creer_salon", "pret"]
    assert banc.session._pret_envoye is True


def test_solo_passe_en_partie_quand_le_serveur_annonce_le_demarrage():
    banc = _banc_solo("expert")
    banc.liaison.connecter(HOTE)
    banc.avancer()
    banc.liaison.recoit(
        message("salon", {"salon": salon([participant("Alice", HOTE)], mode="solo")})
    )
    banc.avancer()
    banc.liaison.recoit(
        message(
            "salon",
            {
                "salon": salon(
                    [participant("Alice", HOTE, pret=True)],
                    statut="en_cours",
                    mode="solo",
                )
            },
        ),
        msg_debut(),
    )
    banc.avancer()

    assert banc.session.phase is Phase.PARTIE
    assert banc.partie.types_recus() == ["debut_partie"]


def test_solo_conserve_le_resultat_final_recu_du_serveur():
    banc = _banc_solo()
    banc.liaison.connecter(HOTE)
    banc.avancer()
    banc.liaison.recoit(
        message("salon", {"salon": salon([participant("Alice", HOTE)], mode="solo")})
    )
    banc.avancer()
    banc.liaison.recoit(msg_debut(), msg_fin())
    banc.avancer()

    assert banc.session.resultat_fin == {"vainqueur": "A", "raison": "tours_detruites"}
    assert banc.session.partie_terminee


def test_solo_explique_comment_lancer_le_serveur_si_injoignable():
    banc = _banc_solo()
    banc.liaison.morte("Impossible de joindre le serveur 127.0.0.1:8766.")
    banc.avancer()

    assert banc.session.phase is Phase.FERMEE
    assert "aiematour-serveur-solo" in banc.session.message
    assert "127.0.0.1:8766" in banc.session.message


def test_solo_affiche_un_refus_explicite_si_le_serveur_interdit_la_triche():
    banc = _banc_solo("cheat")
    banc.liaison.connecter(HOTE)
    banc.avancer()
    banc.liaison.recoit(msg_refus("triche_interdite", "creer_salon"))
    banc.avancer()

    assert banc.session.phase is Phase.FERMEE
    assert banc.session.message == "Le mode triche n'est pas autorisé sur ce serveur."


def test_solo_ne_demande_pas_la_triche_si_le_serveur_ne_l_annonce_pas():
    banc = _banc_solo("cheat")
    banc.liaison.connecter(HOTE)
    banc.liaison.recoit(
        message("welcome", {"triche_autorisee": False}),
        msg_refus("triche_interdite", "creer_salon"),
    )
    banc.avancer()

    assert banc.session.phase is Phase.FERMEE
    assert banc.session.message == "Le mode triche n'est pas autorisé sur ce serveur."
    assert banc.liaison.types_envoyes() == []


def _solo_en_partie(banc):
    banc.liaison.connecter(HOTE)
    banc.avancer()
    banc.liaison.recoit(
        message("salon", {"salon": salon([participant("Alice", HOTE)], mode="solo")})
    )
    banc.avancer()
    banc.liaison.recoit(msg_debut())
    banc.avancer()
    assert banc.session.phase is Phase.PARTIE


def test_solo_n_affiche_pas_le_salon_avant_d_y_etre_entre():
    banc = _banc_solo()
    banc.liaison.connecter(HOTE)
    banc.avancer()

    assert banc.session.phase is Phase.CONNEXION
    assert banc.session.salon is None
    assert banc.liaison.types_envoyes() == ["creer_salon"]  # pas encore prêt


def test_solo_fin_de_partie_revient_au_salon_sans_fermer_la_session():
    banc = _banc_solo()
    _solo_en_partie(banc)
    banc.liaison.recoit(msg_fin())
    banc.avancer()

    banc.session.quitter_partie()
    banc.avancer()

    assert banc.session.phase is Phase.SALON
    assert banc.session.partie is None
    assert banc.session.erreur is False


def test_solo_relance_une_partie_depuis_le_salon_sans_repasser_par_le_menu():
    banc = _banc_solo()
    _solo_en_partie(banc)
    banc.liaison.recoit(msg_fin())
    banc.avancer()
    banc.session.quitter_partie()
    banc.liaison.recoit(
        message("salon", {"salon": salon([participant("Alice", HOTE)], mode="solo")})
    )
    banc.avancer()

    # Pas de relance automatique : le joueur choisit quand rejouer.
    assert banc.liaison.types_envoyes().count("pret") == 1
    assert banc.session.salon.peut_se_declarer_pret
    assert banc.session.salon.consigne.startswith("Salon prêt")

    banc.session.pret()
    assert banc.liaison.types_envoyes().count("pret") == 2

    banc.liaison.recoit(msg_debut())
    banc.avancer()
    assert banc.session.phase is Phase.PARTIE


def test_solo_abandon_revient_au_salon_et_previent_le_serveur():
    banc = _banc_solo()
    _solo_en_partie(banc)

    banc.session.quitter_partie()

    assert banc.session.phase is Phase.SALON
    assert "abandonner" in banc.liaison.types_envoyes()


def test_solo_notifie_le_resultat_de_chaque_partie_une_seule_fois():
    recus = []

    def fabriquer(banc):
        return SessionDuel.solo(
            "Alice",
            "127.0.0.1",
            8766,
            fabrique_liaison=banc.fabrique_liaison,
            fabrique_partie=banc.fabrique_partie,
            sur_resultat=recus.append,
        )

    banc = Banc(fabriquer)
    _solo_en_partie(banc)
    banc.liaison.recoit(msg_fin(), msg_fin())  # doublon éventuel
    banc.avancer()

    assert len(recus) == 1
