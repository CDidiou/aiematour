from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class ParametresCamp:
    """Ce qui peut différer d'un camp à l'autre."""

    energie_max: float = 10
    energie_initiale: float = 5
    energie_par_seconde: float = 1.0
    cout_personnages: float = 1.0
    pv_tour: int = 900
    degats_tour: int = 25
    multiplicateur_pv: float = 1.0
    multiplicateur_attaque: float = 1.0
    multiplicateur_vitesse: float = 1.0


@dataclass(frozen=True)
class ParametresIA:
    """Réglages de l'IA (indépendants du camp qu'elle pilote)."""

    pause: float = 7.0
    nombre_par_vague: int = 1
    x_min: int = 60
    x_max: int = 420
    distance_fond: int = 180  # remplace position_ennemi_y (absolu)

    # IA qui observe le terrain. False : ancienne IA à vagues.
    observe: bool = False
    reaction: float = 1.5  # délai avant de « remarquer » un soldat adverse (s)
    reflexion: float = 1.0  # intervalle moyen entre deux décisions (s)
    justesse: float = 0.7  # probabilité de choisir le bon contre
    seuil_attaque: float = 8.0  # énergie à partir de laquelle elle attaque
    imprecision: int = 25  # écart de placement, en pixels
