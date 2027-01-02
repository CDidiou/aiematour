"""Tests d'intégration entre l'IA et le moteur de jeu."""

from itertools import pairwise

import pytest

from aiematour.common.camp import Camp
from aiematour.common.characters import PAR_NOM
from aiematour.common.terrain import en_zone_de_pose
from aiematour.common.timing import DT
from aiematour.server.ai import ActionPose
from aiematour.server.engine.parameters import ParametresCamp
from aiematour.server.engine.rules import NIVEAUX, Partie, Soldat


class IAControlee:
    """Remplace l'IA pour vérifier que Partie exécute ses décisions."""

    def __init__(self, apparitions):
        self.apparitions = apparitions
        self.appels = []

    def decider(self, dt, energie, cout_de):
        self.appels.append(dt)
        return self.apparitions


@pytest.mark.parametrize("camp", [Camp.A, Camp.B])
def test_partie_cree_les_soldats_dans_le_camp_de_l_ia(
    regles_factory, monkeypatch, camp
):
    partie = Partie(regles_factory(nombre_tours=3), camps_ia=())
    monkeypatch.setattr(partie, "_agir", lambda soldat, dt: None)
    monkeypatch.setattr(partie, "_tirer", lambda tour, dt: None)
    y = 180 if camp is Camp.B else 420  # dans la zone de pose du camp
    ia = IAControlee([ActionPose("Golem", 100, y)])
    partie.ia = {camp: ia}

    partie.avancer()

    assert [s.camp for s in partie.soldats] == [camp]


def test_partie_cree_les_soldats_decides_par_l_ia(regles_factory, monkeypatch):
    """Partie transforme chaque décision de l'IA en soldat ennemi."""
    regles = regles_factory(ia={"pause": 100}, nombre_tours=3)
    partie = Partie(regles)
    partie.energie[Camp.B] = 10  # de quoi payer Golem (5) + Ninja (3)
    # Isoler la création des soldats du déplacement et des tirs du même tick.
    monkeypatch.setattr(partie, "_agir", lambda soldat, dt: None)
    monkeypatch.setattr(partie, "_tirer", lambda tour, dt: None)
    decisions = [
        ActionPose("Golem", 100, 180),
        ActionPose("Ninja", 200, 180),
    ]
    ia = IAControlee(decisions)
    partie.ia = {Camp.B: ia}

    partie.avancer()

    ennemis = [soldat for soldat in partie.soldats if soldat.camp is Camp.B]
    assert ia.appels == [DT]
    assert len(ennemis) == 2
    assert [(s.perso.nom, s.x, s.y) for s in ennemis] == [
        ("Golem", 100, 180),
        ("Ninja", 200, 180),
    ]


@pytest.mark.parametrize("camp", [Camp.A, Camp.B])
@pytest.mark.parametrize("nom_niveau, regles", NIVEAUX.items())
def test_multiplicateurs_ennemis_appliques_aux_soldats(nom_niveau, regles, camp):
    """Les profils conservent leurs multiplicateurs PV et attaque."""
    personnage = PAR_NOM["Golem"]
    params = regles.pour(camp)

    soldat = Soldat(personnage, 100, 180, camp, regles)

    assert soldat.pv_max == pytest.approx(personnage.pv * params.multiplicateur_pv)
    assert soldat.attaque == pytest.approx(
        personnage.attaque * params.multiplicateur_attaque
    )
    assert soldat.vitesse == pytest.approx(
        personnage.vitesse * params.multiplicateur_vitesse
    )


def test_soldat_utilise_les_multiplicateurs_de_son_camp(regles_factory):
    regles = regles_factory(
        camp_a={"multiplicateur_pv": 2.0},
        camp_b={"multiplicateur_pv": 0.5},
    )
    golem = PAR_NOM["Golem"]

    assert Soldat(golem, 0, 0, Camp.A, regles).pv_max == pytest.approx(golem.pv * 2.0)
    assert Soldat(golem, 0, 0, Camp.B, regles).pv_max == pytest.approx(golem.pv * 0.5)


def test_chaque_partie_possede_sa_propre_ia(regles_factory):
    """Les parties ne partagent pas l'état temporel de l'IA."""
    regles = regles_factory()
    partie_a = Partie(regles)
    partie_b = Partie(regles)

    ia_a = partie_a.ia[Camp.B]
    ia_b = partie_b.ia[Camp.B]

    assert ia_a is not ia_b
    assert ia_a.params is regles.ia
    assert ia_b.params is regles.ia
    assert ia_a.camp is Camp.B


def test_l_attente_de_l_ia_est_propre_a_chaque_partie(regles_factory):
    regles = regles_factory(ia={"pause": 5})
    partie_1 = Partie(regles)
    partie_2 = Partie(regles)

    partie_1.ia[Camp.B].decider(2, 100, lambda p: p.cout)

    assert partie_1.ia[Camp.B].attente == pytest.approx(3)
    assert partie_2.ia[Camp.B].attente == pytest.approx(5)  # inchangée


@pytest.mark.parametrize("camps_ia", [(), (Camp.B,), (Camp.A, Camp.B)])
def test_une_ia_par_camp_demande(camps_ia):
    partie = Partie(camps_ia=camps_ia)

    assert set(partie.ia) == set(camps_ia)
    assert all(ia.camp is camp for camp, ia in partie.ia.items())


@pytest.mark.parametrize("vainqueur", [Camp.A, Camp.B, None])
def test_partie_terminee_ne_fait_plus_avancer_l_ia(regles_factory, vainqueur):
    """Une fois la partie terminée (victoire, défaite ou égalité),
    avancer() ne sollicite plus l'IA."""
    partie = Partie(regles_factory())
    attente_initiale = partie.ia[Camp.B].attente
    partie.etat = "terminee"
    partie.vainqueur = vainqueur

    partie.avancer()

    assert partie.ia[Camp.B].attente == attente_initiale
    assert partie.soldats == []
    assert partie.etat == "terminee"
    assert partie.vainqueur is vainqueur


@pytest.mark.parametrize(
    "vainqueur, attendu_a, attendu_b",
    [
        (Camp.A, "victoire", "defaite"),
        (Camp.B, "defaite", "victoire"),
        (None, "egalite", "egalite"),
    ],
)
def test_issue_pour_chaque_camp(vainqueur, attendu_a, attendu_b):
    partie = Partie()
    partie.etat = "terminee"
    partie.vainqueur = vainqueur

    assert partie.issue_pour(Camp.A) == attendu_a
    assert partie.issue_pour(Camp.B) == attendu_b


SOLO = ["decouverte", "facile", "normal", "difficile", "expert"]


@pytest.mark.parametrize("niveau", SOLO)
def test_en_solo_seule_l_energie_de_l_ia_distingue_les_camps(niveau):
    regles = NIVEAUX[niveau]
    energie = regles.camp_b.energie_par_seconde

    assert regles.ia.observe
    assert regles.camp_a == ParametresCamp()
    assert regles.camp_b == ParametresCamp(energie_par_seconde=energie)


def test_la_competence_de_l_ia_augmente_avec_le_niveau():
    for facile, dur in pairwise(NIVEAUX[n] for n in SOLO):
        assert facile.camp_b.energie_par_seconde < dur.camp_b.energie_par_seconde
        assert facile.ia.justesse < dur.ia.justesse
        assert facile.ia.reaction > dur.ia.reaction
        assert facile.ia.reflexion > dur.ia.reflexion
        assert facile.ia.imprecision > dur.ia.imprecision


def test_regles_duel_est_symetrique():
    duel = NIVEAUX["duel"]

    assert duel.camp_a == duel.camp_b


# ---------------------------------------------------------------------------
# L'IA passe par la même validation que le joueur
# ---------------------------------------------------------------------------


def test_les_poses_de_l_ia_consomment_de_l_energie(regles_factory):
    regles = regles_factory(ia={"pause": 1})
    partie = Partie(regles, seed=1)
    partie.energie[Camp.B] = 8  # sous le plafond de 10 : la régénération compte

    pas = 0
    while not partie.soldats and pas < 100:  # la vague arrive après ~1 s
        partie.avancer()
        pas += 1

    assert len(partie.soldats) == 1
    cout = partie.soldats[0].perso.cout
    regen = regles.camp_b.energie_par_seconde * pas * DT
    assert partie.energie[Camp.B] == pytest.approx(8 + regen - cout)


def test_une_ia_sans_energie_ne_pose_rien(regles_factory):
    regles = regles_factory(ia={"pause": 1}, camp_b={"energie_par_seconde": 0.0})
    partie = Partie(regles, seed=1)
    partie.energie[Camp.B] = 0

    for _ in range(100):  # 5 s de jeu
        partie.avancer()

    assert partie.soldats == []


def test_une_ia_pose_dans_la_zone_de_son_camp(regles_factory):
    regles = regles_factory(ia={"pause": DT})  # une vague dès le premier pas
    for camp in (Camp.A, Camp.B):
        partie = Partie(regles, seed=3, camps_ia=(camp,))
        partie.energie[camp] = 10
        partie.avancer()  # un seul pas : le soldat n'a presque pas bougé

        assert [s.camp for s in partie.soldats] == [camp]
        assert en_zone_de_pose(camp, partie.soldats[0].x, partie.soldats[0].y)
