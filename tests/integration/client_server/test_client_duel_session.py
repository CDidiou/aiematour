"""``SessionDuel`` : le parcours duel en réseau local, salon, partie, retour au salon.

Liaison et partie sont des doubles (``fake_duel``) : chaque test écrit les
messages du serveur un par un et lit ce que la session a envoyé. Un seul
parcours pour les deux joueurs : lister les salons, rejoindre le duel ouvert,
sinon en créer un.
"""

from tests.support.client.fake_duel import (
    HOTE,
    INVITE,
    SALON_ID,
    Banc,
    PartieEspion,
    banc_creer,
    banc_rejoindre,
    message,
    msg_debut,
    msg_fin,
    msg_refus,
    msg_salon,
    msg_salons,
    msg_snapshot,
    participant,
    premier_au_salon,
    salon,
    second_au_salon,
)

from aiematour.client.game_client import EtatConnexion
from aiematour.client.session_duel import (
    DELAI_NOUVEL_ESSAI_SERVEUR_S,
    INTERVALLE_LISTE_SALONS_S,
    Phase,
    SessionDuel,
    VueSalon,
    vue_salon,
)

DEUX = [participant("Alice", HOTE), participant("Bob", INVITE, camp="B")]


# ----------------------------------------------------------------------
# 2.1 Créer un salon : connexion -> salon créé par le serveur
# ----------------------------------------------------------------------


def test_creer_se_connecte_a_l_adresse_saisie_puis_demande_un_salon():
    banc = banc_creer()
    assert banc.session.phase is Phase.CONNEXION
    assert (banc.liaison.parametres.hote, banc.liaison.parametres.port) == (
        "192.168.1.20",
        8765,
    )
    assert banc.liaison.parametres.pseudo == "Alice"
    assert banc.session.adresse == "192.168.1.20:8765"

    banc.liaison.connecter(HOTE)
    banc.avancer()

    assert banc.liaison.types_envoyes() == ["creer_salon"]
    assert banc.liaison.envoyes[-1][1] == {"mode": "duel"}
    assert banc.session.message == "Création du salon…"


def test_le_salon_cree_porte_le_code_donne_par_le_serveur():
    banc = premier_au_salon()

    assert banc.session.message is None
    assert banc.session.salon.salon_id == SALON_ID
    assert banc.session.salon.consigne == "En attente d'un second joueur…"


def test_un_salon_refuse_a_la_creation_explique_et_ferme():
    banc = banc_creer()
    banc.liaison.connecter(HOTE)
    banc.avancer()

    banc.liaison.recoit(msg_refus("deja_dans_un_salon", "creer_salon"))
    banc.avancer()

    assert banc.session.phase is Phase.FERMEE and banc.session.erreur
    assert "déjà dans un salon" in banc.session.message


def test_un_serveur_qui_ne_repond_pas_a_la_demande_est_abandonne():
    banc = banc_creer(delai_reponse_s=2.0)
    banc.liaison.connecter(HOTE)
    banc.avancer()

    banc.avancer(2.5)

    assert banc.session.phase is Phase.FERMEE and banc.session.erreur
    assert "ne répond pas" in banc.session.message
    assert banc.liaison.fermee


# ----------------------------------------------------------------------
# 2.2 Serveur pas encore lancé (créer, solo) : on l'attend
# ----------------------------------------------------------------------


def test_creer_attend_le_serveur_au_lieu_d_echouer():
    banc = banc_creer(delai_nouvel_essai_serveur_s=1.0)

    banc.liaison.morte("Impossible de joindre le serveur.", injoignable=True)
    banc.avancer()

    assert banc.session.phase is Phase.CONNEXION and not banc.session.erreur
    assert banc.session.attend_serveur
    assert "aiematour-serveur" in banc.session.message
    assert "192.168.1.20:8765" in banc.session.message
    assert banc.liaisons[0].fermee and len(banc.liaisons) == 1


def test_le_serveur_lance_plus_tard_enchaine_sur_la_creation_du_salon():
    banc = banc_creer(delai_nouvel_essai_serveur_s=1.0)
    banc.liaison.morte("Impossible de joindre le serveur.", injoignable=True)
    banc.avancer()

    banc.avancer(0.5)
    assert len(banc.liaisons) == 1  # pas encore : le délai n'est pas écoulé
    banc.avancer(0.6)
    assert len(banc.liaisons) == 2
    assert banc.liaison.parametres.port == 8765

    banc.liaison.connecter(HOTE)
    banc.avancer()
    assert banc.liaison.types_envoyes() == ["creer_salon"]
    assert not banc.session.attend_serveur
    banc.liaison.recoit(msg_salon([participant("Alice", HOTE)]))
    banc.avancer()
    assert banc.session.phase is Phase.SALON


def test_on_reessaie_tant_que_le_serveur_manque_puis_on_peut_annuler():
    banc = banc_creer(delai_nouvel_essai_serveur_s=1.0)
    for _ in range(3):
        banc.liaison.morte("Impossible de joindre le serveur.", injoignable=True)
        banc.avancer()
        banc.avancer(1.1)
    assert len(banc.liaisons) == 4 and banc.session.attend_serveur

    banc.session.quitter_salon()  # « Annuler »

    assert banc.session.phase is Phase.FERMEE and not banc.session.erreur


def test_une_fermeture_definitive_n_est_pas_prise_pour_un_serveur_absent():
    banc = banc_creer()

    banc.liaison.morte("Version du protocole non prise en charge.")
    banc.avancer()

    assert banc.session.phase is Phase.FERMEE and banc.session.erreur
    assert "aiematour-serveur" in banc.session.message  # aide à la vérification


def test_la_perte_du_serveur_au_salon_n_est_pas_attendue():
    banc = premier_au_salon()

    banc.liaison.morte("Connexion perdue.", injoignable=True)
    banc.avancer()

    assert banc.session.phase is Phase.FERMEE and banc.session.erreur
    assert not banc.session.attend_serveur


def test_un_refus_d_identification_laisse_la_liaison_expliquer():
    banc = banc_creer()
    banc.liaison.recoit(msg_refus("jeton_invalide", "connexion"))
    banc.avancer()
    assert banc.session.phase is Phase.CONNEXION  # on attend le statut de la liaison

    banc.liaison.morte("Session expirée : la partie a été abandonnée.")
    banc.avancer()

    assert banc.session.message.startswith("Session expirée")


# ----------------------------------------------------------------------
# 2.3 Rejoindre : par le code du salon, ou en choisissant dans la liste
# ----------------------------------------------------------------------


def test_rejoindre_avec_un_code_entre_directement_dans_le_salon():
    banc = banc_rejoindre(SALON_ID)
    banc.liaison.connecter(INVITE)
    banc.avancer()

    assert banc.liaison.types_envoyes() == ["rejoindre_salon"]
    assert banc.liaison.envoyes[-1][1] == {"salon_id": SALON_ID}

    banc.liaison.recoit(msg_salon(DEUX))
    banc.avancer()
    assert banc.session.phase is Phase.SALON
    assert [j.pseudo for j in banc.session.salon.joueurs] == ["Alice", "Bob"]


def test_rejoindre_un_salon_complet_explique_et_ferme():
    banc = banc_rejoindre(SALON_ID)
    banc.liaison.connecter(INVITE)
    banc.avancer()

    banc.liaison.recoit(msg_refus("salon_complet", "rejoindre_salon"))
    banc.avancer()

    assert banc.session.phase is Phase.FERMEE and banc.session.erreur
    assert "complet" in banc.session.message


def test_rejoindre_un_code_inconnu_explique_et_ferme():
    banc = banc_rejoindre("ZZZZZ")
    banc.liaison.connecter(INVITE)
    banc.avancer()

    banc.liaison.recoit(msg_refus("salon_introuvable", "rejoindre_salon"))
    banc.avancer()

    assert banc.session.phase is Phase.FERMEE and banc.session.erreur
    assert "n'existe plus" in banc.session.message


def test_rejoindre_ne_reessaie_pas_un_serveur_injoignable():
    banc = banc_rejoindre(SALON_ID)

    banc.liaison.morte("Impossible de joindre le serveur.", injoignable=True)
    banc.avancer()

    assert banc.session.phase is Phase.FERMEE and banc.session.erreur
    assert not banc.session.attend_serveur
    message = banc.session.message
    assert "adresse" in message and "pare-feu" in message


def test_sans_code_les_salons_ouverts_sont_proposes():
    banc = banc_rejoindre(None)
    banc.liaison.connecter(INVITE)
    banc.avancer()
    assert banc.liaison.types_envoyes() == ["lister_salons"]
    ferme_aux_joueurs = [
        salon(DEUX, salon_id="plein"),
        salon([participant("Zoé", "z")], mode="solo", salon_id="solo"),
        salon([participant("Léo", "l")], statut="en_cours", salon_id="en-cours"),
        salon([participant("Ana", "a")], salon_id="K7M2P"),
        salon([participant("Eli", "e")], salon_id="B4R9T"),
    ]

    banc.liaison.recoit(msg_salons(*ferme_aux_joueurs))
    banc.avancer()

    assert banc.session.phase is Phase.CHOIX
    assert [(s.salon_id, s.createur) for s in banc.session.salons_ouverts] == [
        ("B4R9T", "Eli"),
        ("K7M2P", "Ana"),
    ]


def test_choisir_un_salon_de_la_liste_le_rejoint():
    banc = banc_rejoindre(None)
    banc.liaison.connecter(INVITE)
    banc.avancer()
    banc.liaison.recoit(msg_salons(salon([participant("Ana", "a")], salon_id="K7M2P")))
    banc.avancer()

    banc.session.choisir_salon("K7M2P")
    assert banc.liaison.envoyes[-1] == ("rejoindre_salon", {"salon_id": "K7M2P"}, {})
    assert banc.session.phase is Phase.CONNEXION

    banc.liaison.recoit(msg_salon(DEUX, salon_id="K7M2P"))
    banc.avancer()
    assert banc.session.phase is Phase.SALON
    assert banc.session.salon.salon_id == "K7M2P"


def test_choisir_un_salon_n_a_d_effet_que_pendant_le_choix():
    banc = premier_au_salon()
    banc.liaison.envoyes.clear()

    banc.session.choisir_salon("K7M2P")

    assert banc.liaison.envoyes == []


def test_la_liste_des_salons_se_met_a_jour_pendant_le_choix():
    banc = banc_rejoindre(None)
    banc.liaison.connecter(INVITE)
    banc.avancer()
    banc.liaison.recoit(msg_salons())
    banc.avancer()
    assert banc.session.phase is Phase.CHOIX and banc.session.salons_ouverts == ()
    banc.liaison.envoyes.clear()

    banc.avancer(INTERVALLE_LISTE_SALONS_S - 0.5)
    assert banc.liaison.envoyes == []
    banc.avancer(0.6)
    assert banc.liaison.types_envoyes() == ["lister_salons"]

    banc.liaison.recoit(msg_salons(salon([participant("Ana", "a")], salon_id="K7M2P")))
    banc.avancer()
    assert [s.salon_id for s in banc.session.salons_ouverts] == ["K7M2P"]


def test_un_salon_rempli_entre_temps_ramene_au_choix_avec_une_explication():
    banc = banc_rejoindre(None)
    banc.liaison.connecter(INVITE)
    banc.avancer()
    banc.liaison.recoit(msg_salons(salon([participant("Ana", "a")], salon_id="K7M2P")))
    banc.avancer()
    banc.session.choisir_salon("K7M2P")
    banc.liaison.envoyes.clear()

    banc.liaison.recoit(msg_refus("salon_complet", "rejoindre_salon"))
    banc.avancer()

    assert banc.session.phase is Phase.CHOIX
    assert "complet" in banc.session.notice
    assert banc.liaison.types_envoyes() == ["lister_salons"]


def test_annuler_pendant_le_choix_ferme_sans_erreur():
    banc = banc_rejoindre(None)
    banc.liaison.connecter(INVITE)
    banc.avancer()
    banc.liaison.recoit(msg_salons())
    banc.avancer()

    banc.session.quitter_salon()

    assert banc.session.phase is Phase.FERMEE and not banc.session.erreur
    assert "quitter_salon" not in banc.liaison.types_envoyes()


# ----------------------------------------------------------------------
# 2.4 Salon : attente, prêt, démarrage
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
    banc = premier_au_salon()

    banc.session.pret()

    assert "pret" not in banc.liaison.types_envoyes()


def test_se_declarer_pret_envoie_une_seule_fois_puis_attend_l_adversaire():
    banc = second_au_salon()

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
    banc = premier_au_salon()
    assert not banc.session.salon.complet

    banc.liaison.recoit(msg_salon(DEUX))
    banc.avancer()

    assert banc.session.salon.complet
    assert banc.session.salon.peut_se_declarer_pret


def test_la_partie_demarre_quand_le_serveur_l_annonce():
    banc = second_au_salon()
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
    banc = second_au_salon()

    banc.liaison.recoit(msg_refus("salon_non_disponible", "pret"))
    banc.avancer()

    assert banc.session.phase is Phase.SALON
    assert "plus de changement" in banc.session.notice


def test_les_notices_disparaissent_d_elles_memes():
    banc = second_au_salon()
    banc.liaison.recoit(msg_refus("salon_non_disponible", "pret"))
    banc.avancer()

    banc.avancer(5.0)

    assert banc.session.notice is None


def test_la_perte_du_joueur_dans_le_salon_ferme_la_session():
    banc = second_au_salon()

    banc.liaison.recoit(msg_salon([participant("Alice", HOTE)]))  # plus Bob
    banc.avancer()

    assert banc.session.phase is Phase.FERMEE and banc.session.erreur


# ----------------------------------------------------------------------
# 2.5 Partie, fin de partie, navigation
# ----------------------------------------------------------------------


def en_partie(banc):
    banc.liaison.recoit(msg_salon(DEUX, statut="en_cours"), msg_debut(), msg_snapshot())
    banc.avancer()
    assert banc.session.phase is Phase.PARTIE
    return banc


def test_la_partie_ne_recoit_que_les_messages_de_jeu():
    banc = en_partie(second_au_salon())

    banc.liaison.recoit(msg_snapshot(2), msg_salon(DEUX, statut="en_cours"))
    banc.avancer()

    assert banc.partie.types_recus() == ["debut_partie", "snapshot", "snapshot"]
    assert banc.session.salon.statut == "en_cours"  # le salon vit sa vie à côté


def test_les_refus_d_action_vont_a_la_partie_les_autres_a_la_session():
    banc = en_partie(second_au_salon())

    banc.liaison.recoit(
        msg_refus("energie_insuffisante", "action"),
        msg_refus("salon_non_disponible", "pret"),
    )
    banc.avancer()

    assert banc.partie.types_recus().count("refus") == 1
    assert banc.session.notice is not None


def test_la_fin_de_partie_conserve_le_salon_et_la_session():
    banc = en_partie(second_au_salon())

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
    banc = en_partie(second_au_salon())
    banc.liaison.recoit(msg_fin(), msg_salon(DEUX))
    banc.avancer()

    banc.session.quitter_partie()

    assert banc.session.phase is Phase.SALON
    assert banc.session.partie is None and banc.partie.fermee
    assert "abandonner" not in banc.liaison.types_envoyes()
    assert banc.session.salon.statut == "attente"
    assert banc.session.salon.peut_se_declarer_pret  # on peut rejouer


def test_quitter_une_partie_en_cours_l_abandonne_et_ramene_au_salon():
    banc = en_partie(second_au_salon())

    banc.session.quitter_partie()

    assert banc.liaison.envoyes[-1] == ("abandonner", {}, {"partie_id": "partie-1"})
    assert banc.session.phase is Phase.SALON
    assert banc.partie.fermee
    assert not banc.liaison.fermee  # la session continue


def test_quitter_une_partie_deja_terminee_cote_serveur_n_envoie_pas_d_abandon():
    """Le joueur appuie sur Échap juste après la fin : sans double abandon."""
    banc = en_partie(second_au_salon())
    banc.liaison.recoit(msg_fin())
    banc.avancer()

    banc.session.quitter_partie()

    assert "abandonner" not in banc.liaison.types_envoyes()


def test_les_messages_tardifs_d_une_partie_quittee_sont_ignores():
    banc = en_partie(second_au_salon())
    banc.session.quitter_partie()

    banc.liaison.recoit(msg_snapshot(9), msg_fin("abandon"))
    banc.avancer()

    assert banc.session.phase is Phase.SALON
    assert banc.partie.types_recus() == ["debut_partie", "snapshot"]
    assert banc.session.raison_fin is None or banc.session.partie is None


def test_on_rejoue_dans_le_meme_salon_avec_une_nouvelle_partie():
    banc = en_partie(second_au_salon())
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
    banc = en_partie(second_au_salon())
    banc.session.pret()  # sans effet en partie
    banc.liaison.recoit(msg_fin(), msg_salon(DEUX))
    banc.avancer()
    banc.session.quitter_partie()

    banc.session.pret()

    assert banc.liaison.types_envoyes().count("pret") == 1


def test_quitter_le_salon_cote_invite_previent_le_serveur_puis_ferme():
    banc = second_au_salon()

    banc.session.quitter_salon()

    assert banc.liaison.envoyes[-1][0] == "quitter_salon"
    assert banc.liaison.fermee
    assert banc.session.phase is Phase.FERMEE and not banc.session.erreur
    assert banc.session.message == "Salon quitté."


def test_quitter_le_salon_en_pleine_partie_abandonne_d_abord():
    banc = en_partie(second_au_salon())

    banc.session.quitter_salon()

    types = banc.liaison.types_envoyes()
    assert "abandonner" in types and "quitter_salon" not in types
    assert banc.session.phase is Phase.FERMEE


def test_fermer_l_application_ferme_la_liaison_et_se_repete_sans_effet():
    banc = premier_au_salon()

    banc.session.fermer()
    banc.session.fermer()

    assert banc.session.phase is Phase.FERMEE
    assert banc.liaison.fermee


def test_une_session_fermee_ne_traite_plus_rien():
    banc = premier_au_salon()
    banc.session.fermer()
    deja_envoyes = list(banc.liaison.envoyes)

    banc.liaison.recoit(msg_salon(DEUX))
    banc.avancer()
    banc.session.pret()

    assert banc.session.phase is Phase.FERMEE
    assert banc.liaison.envoyes == deja_envoyes


# ----------------------------------------------------------------------
# 2.6 États de connexion (nominal)
# ----------------------------------------------------------------------


def test_la_connexion_de_la_session_est_celle_de_la_liaison():
    banc = second_au_salon()
    assert banc.session.connexion.etat is EtatConnexion.CONNECTEE

    banc.liaison.coupee()

    assert banc.session.connexion.etat is EtatConnexion.RECONNEXION
    banc.avancer()
    assert banc.session.phase is Phase.SALON  # on attend la reprise, on ne ferme pas


def test_une_reprise_reussie_est_annoncee_puis_oubliee():
    banc = second_au_salon()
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
    banc = second_au_salon()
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
    banc = en_partie(second_au_salon())

    banc.liaison.reprise()
    banc.avancer()

    kinds = [type(e).__name__ for e in banc.partie.evenements]
    assert "LiaisonReprise" in kinds


def test_la_partie_est_dite_suspendue_apres_un_silence_du_serveur():
    banc = en_partie(second_au_salon())
    assert not banc.session.partie_suspendue

    banc.partie.secondes_sans_snapshot = 2.0

    assert banc.session.partie_suspendue


def test_la_partie_n_est_pas_dite_suspendue_si_la_liaison_est_coupee_ou_finie():
    banc = en_partie(second_au_salon())
    banc.partie.secondes_sans_snapshot = 5.0

    banc.liaison.coupee()
    assert not banc.session.partie_suspendue  # c'est la coupure qu'on affiche

    banc.liaison.connecter(INVITE)
    banc.partie.issue = "victoire"
    assert not banc.session.partie_suspendue  # la partie est finie


def test_la_perte_definitive_de_la_liaison_ferme_la_session_avec_son_message():
    banc = premier_au_salon()

    banc.liaison.morte("Connexion perdue : le délai de reprise est dépassé.")
    banc.avancer()

    assert banc.session.phase is Phase.FERMEE and banc.session.erreur
    assert banc.session.message == "Connexion perdue : le délai de reprise est dépassé."


def test_la_perte_definitive_en_partie_ferme_aussi_la_partie():
    banc = en_partie(second_au_salon())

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
            "Bob", "127.0.0.1", 8765, SALON_ID, fabrique_liaison=banc.fabrique_liaison
        )  # PartieReseau par défaut

    banc = Banc(fabriquer)
    banc.liaison.connecter(INVITE)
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


def test_solo_attend_le_serveur_en_expliquant_comment_le_lancer():
    banc = _banc_solo()
    banc.liaison.morte("Impossible de joindre le serveur 127.0.0.1:8766.", True)
    banc.avancer()

    assert banc.session.phase is Phase.CONNEXION and not banc.session.erreur
    assert banc.session.attend_serveur
    assert "aiematour-serveur-solo" in banc.session.message
    assert "127.0.0.1:8766" in banc.session.message


def test_solo_demarre_des_que_le_serveur_est_lance():
    banc = _banc_solo()
    banc.liaison.morte("Impossible de joindre le serveur.", True)
    banc.avancer()
    banc.avancer(DELAI_NOUVEL_ESSAI_SERVEUR_S + 0.1)
    assert len(banc.liaisons) == 2

    banc.liaison.connecter(HOTE)
    banc.avancer()
    assert banc.liaison.envoyes[-1][0] == "creer_salon"
    banc.liaison.recoit(
        message("salon", {"salon": salon([participant("Alice", HOTE)], mode="solo")})
    )
    banc.avancer()

    assert banc.session.phase is Phase.SALON and not banc.session.attend_serveur
    assert "pret" in banc.liaison.types_envoyes()  # démarrage automatique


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
