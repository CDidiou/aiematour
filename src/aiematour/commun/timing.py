"""Temps de simulation : un pas fixe de 20 Hz, identique partout.

Le moteur n'a pas d'horloge : il avance par pas de ``DT`` secondes exactement,
quelle que soit la machine. Ce sont les boucles (serveur, client local) qui
convertissent le temps réel en un nombre entier de pas avec un
``AccumulateurDePas``.

Un pas constant rend le jeu reproductible : à graine et actions égales, une
partie évolue à l'identique, sur un PC comme sur un Raspberry Pi.
"""

from __future__ import annotations

FREQUENCE_SIMULATION = 20  # pas par seconde
DT = 1 / FREQUENCE_SIMULATION  # durée d'un pas : 0,05 s

# Temps réel maximal converti en pas à chaque appel. Au-delà (blocage de la
# machine, mise en veille...), le jeu ralentit au lieu de simuler plusieurs
# secondes d'un coup.
MAX_RATTRAPAGE = 0.25

_EPSILON = 1e-9  # tolère l'erreur d'arrondi : 20 pas de 0,05 s font bien 1 s


class AccumulateurDePas:
    """Transforme du temps réel écoulé en un nombre entier de pas fixes.

    Le reste (moins d'un pas) est conservé pour l'appel suivant : sur la durée,
    le nombre de pas suit exactement le temps réel, sans dérive.
    """

    def __init__(self, dt: float = DT, max_rattrapage: float = MAX_RATTRAPAGE) -> None:
        if dt <= 0:
            raise ValueError("dt doit être strictement positif")
        if max_rattrapage < dt:
            raise ValueError("max_rattrapage doit valoir au moins un pas")
        self.dt = dt
        self.max_rattrapage = max_rattrapage
        self.reste = 0.0

    def pas_dus(self, ecoule: float) -> int:
        """Ajoute ``ecoule`` secondes et retourne le nombre de pas à exécuter.

        Un temps négatif est ignoré. Le temps ajouté est plafonné à
        ``max_rattrapage`` : après un long blocage, on ne rattrape pas tout.
        """
        self.reste = min(self.reste + max(ecoule, 0.0), self.max_rattrapage)
        pas = int((self.reste + _EPSILON) / self.dt)
        self.reste = max(self.reste - pas * self.dt, 0.0)
        return pas

    def remettre_a_zero(self) -> None:
        self.reste = 0.0
