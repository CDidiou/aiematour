"""Vue du jeu : conversion d'un snapshot absolu en ``VueJeu`` et parité solo/duel.

Le rendu ne lit que ``VueJeu``. Elle se construit d'un seul chemin : paramètres
statiques (``debut_partie``) + snapshot absolu. Le chemin « local » passe par le
sérialiseur ; le chemin « réseau » ajoute l'encodage et le décodage JSON du
protocole. Les deux doivent donner exactement la même vue.
"""

import dataclasses
import math
from dataclasses import replace

import pytest

from aiematour.client.view import (
    SoldatVue,
    TirVue,
    TourVue,
    VueJeu,
    construire_vue,
    interpoler,
    parametres_depuis_debut,
    parametres_depuis_dict,
    vue_depuis_snapshot,
)
from aiematour.common.camp import Camp
from aiematour.common.characters import PERSONNAGES
from aiematour.common.messages import DebutPartiePayload, EtatPublic
from aiematour.common.protocol import decoder_message, encoder_message
from aiematour.server.engine.parameters import ParametresCamp
from aiematour.server.engine.rules import REGLES_NORMAL, Partie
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
    snapshot = snapshot_vers_dict(
        partie, tick=70, seq=1, partie_id="p1", pour_camp=camp
    )
    parametres = parametres_depuis_dict(camp, parametres_partie_vers_dict(partie, camp))
    return vue_depuis_snapshot(parametres, snapshot)


def chemin_reseau(partie: Partie, camp: Camp) -> VueJeu:
    """Ce que fera le client réseau : messages encodés puis décodés par le protocole."""
    debut = {
        "version_protocole": "1.0", "type": "debut_partie", "partie_id": "p1", "seq": 1,
        "payload": {"salon_id": "s1", "camp": camp.value, "graine": 3, "difficulte": "normal",
                    **parametres_partie_vers_dict(partie, camp)},
    }  # fmt: skip
    debut = decoder_message(
        encoder_message(debut, direction="serveur"), direction="serveur"
    )
    snapshot = snapshot_vers_dict(
        partie, tick=70, seq=2, partie_id="p1", pour_camp=camp
    )
    snapshot = decoder_message(
        encoder_message(snapshot, direction="serveur"), direction="serveur"
    )
    parametres = parametres_depuis_debut(
        DebutPartiePayload.model_validate(debut["payload"])
    )
    return vue_depuis_snapshot(parametres, snapshot)


# ----------------------------------------------------------------------
# Parité solo / duel
# ----------------------------------------------------------------------


@pytest.mark.parametrize("camp", list(Camp))
def test_le_chemin_local_et_le_chemin_reseau_donnent_la_meme_vue(camp):
    partie = partie_en_cours()

    assert chemin_local(partie, camp) == chemin_reseau(partie, camp)


def test_la_parite_tient_avec_des_couts_fractionnaires():
    regles = replace(
        REGLES_NORMAL, camp_a=ParametresCamp(cout_personnages=0.8), portee_tour=145
    )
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
    assert [
        (t.id, t.camp, t.x, t.y, t.pv, t.pv_max, t.vivant, t.rayon) for t in vue.tours
    ] == [
        (t.id, t.camp, t.x, t.y, t.pv, t.pv_max, t.vivant, t.rayon)
        for t in partie.tours
    ]
    assert [
        (s.id, s.camp, s.nom, s.x, s.y, s.pv, s.pv_max, s.rayon, s.portee)
        for s in vue.soldats
    ] == [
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

    assert dict(vue.couts) == {
        p.nom: partie.cout_personnage(camp, p) for p in PERSONNAGES
    }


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
    parametres = parametres_depuis_dict(
        Camp.A, parametres_partie_vers_dict(partie, Camp.A)
    )
    snapshot = snapshot_vers_dict(
        partie, tick=1, seq=1, partie_id="p1", pour_camp=Camp.B
    )

    with pytest.raises(ValueError, match="camp"):
        construire_vue(parametres, EtatPublic.model_validate(snapshot["payload"]))


def test_un_personnage_absent_du_catalogue_est_refuse_clairement():
    partie = partie_en_cours()
    donnees = parametres_partie_vers_dict(partie, Camp.A)
    donnees["catalogue"] = [e for e in donnees["catalogue"] if e["nom"] != "Golem"]
    parametres = parametres_depuis_dict(Camp.A, donnees)
    snapshot = snapshot_vers_dict(
        partie, tick=1, seq=1, partie_id="p1", pour_camp=Camp.A
    )

    with pytest.raises(ValueError, match="Golem"):
        vue_depuis_snapshot(parametres, snapshot)


# ----------------------------------------------------------------------
# Interpolation (fonction pure : vues construites à la main)
# ----------------------------------------------------------------------


def soldat(id=1, x=0.0, y=0.0, pv=10.0, camp=Camp.A, nom="Golem") -> SoldatVue:
    return SoldatVue(
        id=id, camp=camp, nom=nom, x=x, y=y, pv=pv, pv_max=10.0, rayon=5.0, portee=20.0
    )


def tour(id=0, x=0.0, y=0.0, camp=Camp.A, pv=100.0, vivant=True) -> TourVue:
    return TourVue(
        id=id, camp=camp, x=x, y=y, pv=pv, pv_max=100.0, vivant=vivant, rayon=30.0
    )


def tir(id=1, camp=Camp.A) -> TirVue:
    return TirVue(id=id, depart=(0.0, 0.0), arrivee=(10.0, 10.0), duree=0.1, camp=camp)


def vue(
    tours=(),
    soldats=(),
    tirs=(),
    camp=Camp.A,
    energie=5.0,
    issue="en_cours",
    couts=None,
) -> VueJeu:
    return VueJeu(
        mon_camp=camp, issue=issue, energie=energie, energie_max=10.0, portee_tour=150.0,
        couts=couts if couts is not None else {"Golem": 3.0},
        tours=tuple(tours), soldats=tuple(soldats), tirs=tuple(tirs),
    )  # fmt: skip


def test_alpha_0_donne_les_positions_de_a_et_alpha_1_celles_de_b():
    a = vue(soldats=[soldat(x=10.0, y=20.0)])
    b = vue(soldats=[soldat(x=110.0, y=220.0)])

    assert (interpoler(a, b, 0.0).soldats[0].x, interpoler(a, b, 0.0).soldats[0].y) == (
        10.0,
        20.0,
    )
    assert interpoler(a, b, 1.0) == b  # exact, sans erreur d'arrondi


def test_les_positions_sont_interpolees_lineairement():
    a = vue(soldats=[soldat(x=10.0, y=20.0)], tours=[tour(x=0.0, y=0.0)])
    b = vue(soldats=[soldat(x=110.0, y=-80.0)], tours=[tour(x=40.0, y=8.0)])

    r = interpoler(a, b, 0.25)

    assert (r.soldats[0].x, r.soldats[0].y) == pytest.approx((35.0, -5.0))
    assert (r.tours[0].x, r.tours[0].y) == pytest.approx((10.0, 2.0))


def test_le_discret_vient_de_b_meme_a_alpha_0():
    a = vue(
        soldats=[soldat(x=0.0, pv=10.0)], tours=[tour(pv=100.0)],
        energie=1.0, issue="en_cours", couts={"Golem": 3.0},
    )  # fmt: skip
    b = vue(
        soldats=[soldat(x=50.0, pv=4.0)], tours=[tour(pv=60.0, vivant=False)],
        energie=7.5, issue="victoire", couts={"Golem": 2.0},
    )  # fmt: skip

    r = interpoler(a, b, 0.0)

    assert r.soldats[0].x == 0.0 and r.soldats[0].pv == 4.0
    assert r.tours[0].pv == 60.0 and r.tours[0].vivant is False
    assert (r.energie, r.issue, dict(r.couts)) == (7.5, "victoire", {"Golem": 2.0})


def test_les_entites_sont_appariees_par_identifiant_et_non_par_position_dans_la_liste():
    a = vue(soldats=[soldat(id=1, x=0.0), soldat(id=2, x=100.0)])
    b = vue(soldats=[soldat(id=2, x=200.0), soldat(id=1, x=10.0)])

    r = interpoler(a, b, 0.5)

    assert [(s.id, s.x) for s in r.soldats] == [(2, 150.0), (1, 5.0)]


def test_une_entite_presente_d_un_seul_cote_est_conservee_telle_quelle():
    disparu = soldat(id=1, x=30.0)
    nouveau = soldat(id=3, x=77.0)
    reste_a, reste_b = soldat(id=2, x=0.0), soldat(id=2, x=100.0)
    a = vue(soldats=[disparu, reste_a])
    b = vue(soldats=[reste_b, nouveau])

    for alpha in (0.0, 0.5, 1.0):
        r = interpoler(a, b, alpha)
        assert nouveau in r.soldats and disparu in r.soldats
        assert len(r.soldats) == 3


def test_l_ordre_est_celui_de_b_puis_les_absents_de_b():
    a = vue(soldats=[soldat(id=9), soldat(id=1)])
    b = vue(soldats=[soldat(id=5), soldat(id=1)])

    assert [s.id for s in interpoler(a, b, 0.5).soldats] == [5, 1, 9]


def test_les_tirs_sont_exactement_ceux_de_b():
    a = vue(tirs=[tir(id=1), tir(id=2)])
    b = vue(tirs=[tir(id=2), tir(id=3)])

    for alpha in (0.0, 0.5, 1.0):
        assert interpoler(a, b, alpha).tirs == b.tirs


def test_un_tir_ne_dure_pas_plus_longtemps_que_ses_snapshots():
    # Un tir présent dans 3 snapshots consécutifs n'est affiché que dans 3 intervalles.
    vues = [vue(tirs=[tir(id=7)] if 1 <= i <= 3 else []) for i in range(6)]

    affiches = [bool(interpoler(vues[i], vues[i + 1], 0.5).tirs) for i in range(5)]

    assert affiches.count(True) == 3


def test_une_entite_dont_le_camp_ou_le_nom_change_n_est_pas_melangee():
    a = vue(soldats=[soldat(id=1, x=0.0, nom="Golem")], tours=[tour(id=0, x=0.0)])
    b = vue(
        soldats=[soldat(id=1, x=100.0, nom="Archer")],
        tours=[tour(id=0, x=100.0, camp=Camp.B)],
    )

    r = interpoler(a, b, 0.5)

    assert r.soldats == b.soldats and r.tours == b.tours


@pytest.mark.parametrize(
    "alpha", [-0.001, 1.001, 2.0, -1.0, math.nan, math.inf, -math.inf]
)
def test_un_alpha_hors_de_0_1_est_refuse(alpha):
    v = vue(soldats=[soldat()])

    with pytest.raises(ValueError, match="alpha"):
        interpoler(v, v, alpha)


@pytest.mark.parametrize("alpha", [0.0, 1.0])
def test_les_bornes_de_alpha_sont_acceptees(alpha):
    v = vue(soldats=[soldat()])

    assert interpoler(v, v, alpha) == v


def test_des_vues_de_camps_differents_sont_refusees():
    with pytest.raises(ValueError, match="camp"):
        interpoler(vue(camp=Camp.A), vue(camp=Camp.B), 0.5)


def test_interpoler_ne_modifie_pas_ses_entrees():
    a = vue(soldats=[soldat(x=0.0)], tirs=[tir()])
    b = vue(soldats=[soldat(x=10.0)])
    a_avant, b_avant = dataclasses.replace(a), dataclasses.replace(b)

    interpoler(a, b, 0.5)

    assert a == a_avant and b == b_avant


def test_interpoler_une_vue_avec_elle_meme_la_laisse_inchangee():
    v = vue(soldats=[soldat(x=3.0)], tours=[tour()], tirs=[tir()])

    assert interpoler(v, v, 0.37) == v


# Avec le vrai moteur : deux états séparés par plusieurs ticks (snapshots
# non consécutifs). Le coefficient ne dépend pas de l'écart, que l'appelant a déjà
# converti en alpha à partir des ticks.


@pytest.mark.parametrize("ecart", [1, 3, 7])
def test_interpolation_entre_deux_etats_reels_espaces_de_plusieurs_ticks(ecart):
    partie = partie_en_cours()
    vue_a = chemin_local(partie, Camp.A)
    for _ in range(ecart):
        partie.avancer()
    vue_b = chemin_local(partie, Camp.A)
    communs = {s.id for s in vue_a.soldats} & {s.id for s in vue_b.soldats}
    assert communs

    r = interpoler(vue_a, vue_b, 0.5)

    avant = {s.id: s for s in vue_a.soldats}
    apres = {s.id: s for s in vue_b.soldats}
    for s in r.soldats:
        if s.id in communs:
            assert s.x == pytest.approx((avant[s.id].x + apres[s.id].x) / 2)
            assert s.y == pytest.approx((avant[s.id].y + apres[s.id].y) / 2)
    assert r.tirs == vue_b.tirs and r.energie == vue_b.energie
