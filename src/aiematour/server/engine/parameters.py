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
