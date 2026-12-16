"""Vue du jeu : conversion d'un snapshot absolu en ``VueJeu`` et parité solo/duel.

Le rendu ne lit que ``VueJeu``. Elle se construit d'un seul chemin : paramètres
statiques (``debut_partie``) + snapshot absolu. Le chemin « local » passe par le
sérialiseur ; le chemin « réseau » ajoute l'encodage et le décodage JSON du
protocole. Les deux doivent donner exactement la même vue.
"""

import dataclasses
from dataclasses import replace

import pytest

from aiematour.client.vue import (
    VueJeu,
    construire_vue,
    parametres_depuis_debut,
    parametres_depuis_dict,
    vue_depuis_snapshot,
)
from aiematour.commun.camp import Camp
from aiematour.commun.characters import PERSONNAGES
from aiematour.commun.messages import DebutPartiePayload, EtatPublic
from aiematour.commun.protocol import decoder_message, encoder_message
from aiematour.server.moteur.parameters import ParametresCamp
from aiematour.server.moteur.rules import REGLES_NORMAL, Partie
from aiematour.server.serializer import parametres_partie_vers_dict, snapshot_vers_dict


def partie_en_cours(regles=REGLES_NORMAL, pas=20) -> Partie:
    """Une partie avec des soldats des deux camps, avancée assez pour avoir des tirs."""
    partie = Partie(regles=regles, seed=3)
    for camp in Camp:
        partie.energie[camp] = 100
    for nom, x in (("Golem", 100), ("Archer", 200), ("Dragon", 300)):
        assert partie.poser_avec_resultat(Camp.A, nom, x, 450).acceptee
        assert partie.poser_avec_resultat(Camp.B, nom, x, 150).acceptee
    for _ in range(pas):
        partie.avancer()
    # Les tirs sont éphémères : on avance jusqu'à en avoir à l'écran.
    for _ in range(600):
        if partie.tirs:
            break
        partie.avancer()
    assert partie.soldats and partie.tirs and partie.etat == "en_cours"
    return partie


def chemin_local(partie: Partie, camp: Camp) -> VueJeu:
    """Ce que fait le client solo : sérialiseur, puis le convertisseur commun."""
    snapshot = snapshot_vers_dict(partie, tick=70, seq=1, partie_id="p1", pour_camp=camp)
    parametres = parametres_depuis_dict(camp, parametres_partie_vers_dict(partie, camp))
    return vue_depuis_snapshot(parametres, snapshot)


def chemin_reseau(partie: Partie, camp: Camp) -> VueJeu:
    """Ce que fera le client réseau : messages encodés puis décodés par le protocole."""
    debut = {
        "version_protocole": "1.0", "type": "debut_partie", "partie_id": "p1", "seq": 1,
        "payload": {"salon_id": "s1", "camp": camp.value, "graine": 3, "difficulte": "normal",
                    **parametres_partie_vers_dict(partie, camp)},
    }  # fmt: skip
    debut = decoder_message(encoder_message(debut, direction="serveur"), direction="serveur")
    snapshot = snapshot_vers_dict(partie, tick=70, seq=2, partie_id="p1", pour_camp=camp)
    snapshot = decoder_message(encoder_message(snapshot, direction="serveur"), direction="serveur")
    parametres = parametres_depuis_debut(DebutPartiePayload.model_validate(debut["payload"]))
    return vue_depuis_snapshot(parametres, snapshot)


# ----------------------------------------------------------------------
# Parité solo / duel
# ----------------------------------------------------------------------


@pytest.mark.parametrize("camp", list(Camp))
def test_le_chemin_local_et_le_chemin_reseau_donnent_la_meme_vue(camp):
    partie = partie_en_cours()

    assert chemin_local(partie, camp) == chemin_reseau(partie, camp)


def test_la_parite_tient_avec_des_couts_fractionnaires():
    regles = replace(REGLES_NORMAL, camp_a=ParametresCamp(cout_personnages=0.8), portee_tour=145)
    partie = partie_en_cours(regles)

    assert chemin_local(partie, Camp.A) == chemin_reseau(partie, Camp.A)


# ----------------------------------------------------------------------
# Fidélité à l'état du moteur
# ----------------------------------------------------------------------


@pytest.mark.parametrize("camp", list(Camp))
def test_la_vue_reflete_l_etat_du_moteur(camp):
    partie = partie_en_cours()

    vue = chemin_local(partie, camp)

    assert vue.mon_camp is camp
    assert vue.issue == partie.issue_pour(camp) == "en_cours"
    assert vue.energie == pytest.approx(partie.energie[camp])
    assert vue.energie_max == partie.regles.pour(camp).energie_max
    assert vue.portee_tour == partie.regles.portee_tour
    assert [(t.id, t.camp, t.x, t.y, t.pv, t.pv_max, t.vivant, t.rayon) for t in vue.tours] == [
        (t.id, t.camp, t.x, t.y, t.pv, t.pv_max, t.vivant, t.rayon) for t in partie.tours
    ]
    assert [(s.id, s.camp, s.nom, s.x, s.y, s.pv, s.pv_max, s.rayon, s.portee) for s in vue.soldats] == [
        (s.id, s.camp, s.perso.nom, s.x, s.y, s.pv, s.pv_max, s.rayon, s.perso.portee)
        for s in partie.soldats
    ]
    assert [(t.id, t.depart, t.arrivee, t.duree, t.camp) for t in vue.tirs] == [
        (t.id, t.depart, t.arrivee, t.duree, t.camp) for t in partie.tirs
    ]


@pytest.mark.parametrize("camp", list(Camp))
def test_les_couts_sont_ceux_debites_au_camp(camp):
    regles = replace(REGLES_NORMAL, camp_a=ParametresCamp(cout_personnages=0.8))
    partie = Partie(regles=regles, seed=1)

    vue = chemin_local(partie, camp)

    assert dict(vue.couts) == {p.nom: partie.cout_personnage(camp, p) for p in PERSONNAGES}


def test_l_issue_est_du_point_de_vue_de_chaque_camp():
    partie = partie_en_cours()
    for tour in partie.tours:
        if tour.camp is Camp.B:
            tour.pv = 0
    partie.avancer()

    assert chemin_local(partie, Camp.A).issue == "victoire"
    assert chemin_local(partie, Camp.B).issue == "defaite"


# ----------------------------------------------------------------------
# Immuabilité et garde-fous
# ----------------------------------------------------------------------


def test_la_vue_est_immuable():
    vue = chemin_local(partie_en_cours(), Camp.A)

    with pytest.raises(dataclasses.FrozenInstanceError):
        vue.energie = 0  # type: ignore[misc]
    with pytest.raises(dataclasses.FrozenInstanceError):
        vue.soldats[0].x = 0  # type: ignore[misc]
    with pytest.raises(TypeError):
        vue.couts["Golem"] = 0  # type: ignore[index]
    assert isinstance(vue.soldats, tuple) and isinstance(vue.tours, tuple)


def test_un_snapshot_du_mauvais_camp_est_refuse():
    partie = partie_en_cours()
    parametres = parametres_depuis_dict(Camp.A, parametres_partie_vers_dict(partie, Camp.A))
    snapshot = snapshot_vers_dict(partie, tick=1, seq=1, partie_id="p1", pour_camp=Camp.B)

    with pytest.raises(ValueError, match="camp"):
        construire_vue(parametres, EtatPublic.model_validate(snapshot["payload"]))


def test_un_personnage_absent_du_catalogue_est_refuse_clairement():
    partie = partie_en_cours()
    donnees = parametres_partie_vers_dict(partie, Camp.A)
    donnees["catalogue"] = [e for e in donnees["catalogue"] if e["nom"] != "Golem"]
    parametres = parametres_depuis_dict(Camp.A, donnees)
    snapshot = snapshot_vers_dict(partie, tick=1, seq=1, partie_id="p1", pour_camp=Camp.A)

    with pytest.raises(ValueError, match="Golem"):
        vue_depuis_snapshot(parametres, snapshot)
