"""Tests unitaires de l'intelligence artificielle."""

import random

import pytest

from aiematour.server.ai import IntelligenceArtificielle, ParametresIA
from aiematour.commun.personnages import PERSONNAGES
from aiematour.commun.camp import Camp


ENERGIE = 100  # largement suffisante : ces tests ignorent l'économie


def COUT(personnage):
    return personnage.cout


class GenerateurDeterministe:
    """Fournit des choix prévisibles et mémorise les bornes demandées."""

    def __init__(self, personnage=None, position=None):
        self.personnage = personnage or PERSONNAGES[0]
        self.position = position
        self.bornes = []

    def choice(self, valeurs):
        assert self.personnage in valeurs
        return self.personnage

    def randint(self, minimum, maximum):
        self.bornes.append((minimum, maximum))
        if self.position is None:
            return minimum
        assert minimum <= self.position <= maximum
        return self.position


def test_aucune_apparition_avant_le_delai():
    """L'IA ne déclenche pas de vague tant que le délai n'est pas écoulé."""
    ia = IntelligenceArtificielle(
        ParametresIA(pause=5), Camp.B, rng=GenerateurDeterministe()
    )

    assert ia.decider(4.99, ENERGIE, COUT) == []
    assert ia.attente == pytest.approx(0.01)


def test_apparition_lorsque_le_delai_est_atteint():
    """Une vague est déclenchée lorsque le compteur atteint zéro."""
    ia = IntelligenceArtificielle(
        ParametresIA(pause=5), Camp.B, rng=GenerateurDeterministe()
    )

    apparitions = ia.decider(5, ENERGIE, COUT)

    assert len(apparitions) == 1
    assert ia.attente == pytest.approx(5)


def test_nombre_ennemis_respecte_la_regle():
    """Chaque échéance produit exactement nombre_ennemis décisions."""
    ia = IntelligenceArtificielle(
        ParametresIA(pause=2, nombre_par_vague=3), Camp.B, rng=GenerateurDeterministe()
    )

    apparitions = ia.decider(2, ENERGIE, COUT)

    assert len(apparitions) == 3


def test_positions_respectent_les_bornes():
    """Les positions X sont comprises dans les bornes inclusives."""
    rng = GenerateurDeterministe(position=420)
    ia = IntelligenceArtificielle(
        ParametresIA(
            pause=1, nombre_par_vague=2, x_min=60, x_max=420, distance_fond=180
        ),
        Camp.B,
        rng=rng,
    )

    apparitions = ia.decider(1, ENERGIE, COUT)

    assert [a.x for a in apparitions] == [420, 420]
    assert [a.y for a in apparitions] == [180, 180]
    assert rng.bornes == [(60, 420), (60, 420)]


def test_personnage_choisi_appartient_aux_personnages_disponibles():
    """Chaque décision sélectionne un personnage de PERSONNAGES."""
    ia = IntelligenceArtificielle(
        ParametresIA(pause=1), Camp.B, rng=GenerateurDeterministe()
    )

    apparitions = ia.decider(1, ENERGIE, COUT)

    assert apparitions[0].personnage in {p.nom for p in PERSONNAGES}


def test_deux_ia_possedent_des_temporisations_independantes():
    """Faire avancer une IA ne modifie pas le compteur de l'autre."""
    ia_a = IntelligenceArtificielle(
        ParametresIA(pause=5), Camp.B, rng=GenerateurDeterministe()
    )
    ia_b = IntelligenceArtificielle(
        ParametresIA(pause=5), Camp.B, rng=GenerateurDeterministe()
    )

    ia_a.decider(2, ENERGIE, COUT)

    assert ia_a.attente == pytest.approx(3)
    assert ia_b.attente == pytest.approx(5)


def test_generateur_aleatoire_rend_les_decisions_reproductibles():
    """Deux IA avec la même graine prennent les mêmes décisions."""
    ia_a = IntelligenceArtificielle(
        ParametresIA(pause=1, nombre_par_vague=4, x_min=60, x_max=420),
        Camp.B,
        rng=random.Random(1234),
    )
    ia_b = IntelligenceArtificielle(
        ParametresIA(pause=1, nombre_par_vague=4, x_min=60, x_max=420),
        Camp.B,
        rng=random.Random(1234),
    )

    decisions_a = ia_a.decider(1, ENERGIE, COUT)
    decisions_b = ia_b.decider(1, ENERGIE, COUT)

    assert [(a.personnage, a.x, a.y) for a in decisions_a] == [
        (a.personnage, a.x, a.y) for a in decisions_b
    ]


def test_un_dt_superieur_a_plusieurs_delais_ne_produit_qu_une_vague():
    """Préserve le comportement historique : une vague au maximum par appel."""
    ia = IntelligenceArtificielle(
        ParametresIA(pause=2, nombre_par_vague=1),
        Camp.B,
        rng=GenerateurDeterministe(),
    )

    premiere_vague = ia.decider(5, ENERGIE, COUT)
    deuxieme_vague = ia.decider(0, ENERGIE, COUT)

    assert len(premiere_vague) == 1
    # Le compteur reste négatif après le premier appel ; l'appel suivant
    # déclenche donc une autre vague, même avec dt nul.
    assert len(deuxieme_vague) == 1


# ---------------------------------------------------------------------------
# Économie : l'IA ne propose que des poses qu'elle peut payer
# ---------------------------------------------------------------------------


def _ia(pause=1, nombre_par_vague=1):
    return IntelligenceArtificielle(
        ParametresIA(pause=pause, nombre_par_vague=nombre_par_vague),
        Camp.B,
        rng=random.Random(0),
    )


def test_l_ia_ne_propose_que_des_personnages_abordables():
    ia = _ia(nombre_par_vague=20)

    actions = ia.decider(1, 3, COUT)  # seuls les personnages à coût <= 3

    assert actions
    couts = {p.nom: p.cout for p in PERSONNAGES}
    assert all(couts[a.personnage] <= 3 for a in actions)


def test_le_budget_diminue_au_fil_de_la_vague():
    ia = _ia(nombre_par_vague=10)
    couts = {p.nom: p.cout for p in PERSONNAGES}

    actions = ia.decider(1, 10, COUT)

    assert sum(couts[a.personnage] for a in actions) <= 10


def test_sans_energie_suffisante_l_ia_ne_propose_rien_et_reste_prete():
    ia = _ia(pause=5)

    assert ia.decider(5, 2, COUT) == []  # moins cher des personnages : 3
    assert ia.attente == 0

    # Elle réessaie dès qu'elle peut payer, sans attendre une nouvelle pause.
    assert len(ia.decider(0.05, 3, COUT)) == 1
    assert ia.attente == pytest.approx(5 - 0.05)


def test_une_longue_attente_forcee_ne_declenche_pas_de_rafale():
    ia = _ia(pause=5)

    for _ in range(100):  # 100 s sans pouvoir payer
        assert ia.decider(1, 0, COUT) == []

    assert len(ia.decider(1, 100, COUT)) == 1
    assert ia.decider(1, 100, COUT) == []  # pas de seconde vague immédiate
