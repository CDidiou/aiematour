"""La logique du jeu (aucun dessin ici)."""

import logging
import math
import random
import secrets

from dataclasses import dataclass

from aiematour.moteur.ai import IntelligenceArtificielle
from aiematour.moteur.personnages import PAR_NOM


logger = logging.getLogger(__name__)


# ============================================================
# DIMENSIONS DU JEU
# Ces valeurs définissent le terrain et ne dépendent pas
# du niveau de difficulté.
# ============================================================

LARGEUR_BASE = 480
HAUTEUR_TERRAIN = 600
HAUTEUR_PANNEAU = 130
HAUTEUR_BASE = HAUTEUR_TERRAIN + HAUTEUR_PANNEAU

LARGEUR_MIN = 480
HAUTEUR_MIN = 600

MILIEU = HAUTEUR_TERRAIN // 2
CENTRE_X = LARGEUR_BASE // 2


# ============================================================
# RÈGLES ET DIFFICULTÉ
# ============================================================


@dataclass(frozen=True)
class ResultatAction:
    """Résultat explicite de la validation d'une action du joueur."""

    acceptee: bool
    code: str
    message: str
    cout: float = 0.0


@dataclass(frozen=True)
class Regles:
    # Énergie
    energie_max: float = 10
    energie_initiale: float = 5
    energie_par_seconde: float = 1.0
    cout_personnages: float = 1.0

    # Apparition des ennemis
    pause_ennemi: float = 7.0
    nombre_ennemis: int = 1
    position_ennemi_min: int = 60
    position_ennemi_max: int = 420
    position_ennemi_y: int = 180

    # Tours
    pv_tour_joueur: int = 900
    pv_tour_ennemie: int = 1500
    portee_tour: int = 130
    degats_tour_joueur: int = 25
    degats_tour_ennemie: int = 8
    recharge_tour: float = 1.2
    nombre_tours: int = 3
    rayon_tour: int = 28

    # Soldats : portée de détection et cadence d'attaque
    rayon_detection: int = 120
    recharge_attaque: float = 1.0

    # Multiplicateurs des caractéristiques des soldats
    multiplicateur_vitesse_joueur: float = 1.0
    multiplicateur_vitesse_ennemi: float = 1.0

    multiplicateur_attaque_joueur: float = 1.0
    multiplicateur_attaque_ennemi: float = 1.0

    multiplicateur_pv_joueur: float = 1.0
    multiplicateur_pv_ennemi: float = 1.0

    # Avantages et faiblesses entre personnages
    multiplicateur_force: float = 1.5
    multiplicateur_faiblesse: float = 0.6


# ============================================================
# PROFILS DE DIFFICULTÉ
# ============================================================

REGLES_DECOUVERTE = Regles(
    energie_max=10,
    energie_initiale=10,
    energie_par_seconde=1.5,
    pause_ennemi=12,
    multiplicateur_pv_ennemi=0.25,
    multiplicateur_attaque_ennemi=0.25,
    pv_tour_ennemie=1200,
    degats_tour_ennemie=4,
    recharge_tour=1.5,
    multiplicateur_force=1.8,
    multiplicateur_faiblesse=0.8,
)

REGLES_FACILE = Regles(
    energie_max=10,
    energie_initiale=8,
    energie_par_seconde=1.2,
    pause_ennemi=9,
    multiplicateur_pv_ennemi=0.4,
    multiplicateur_attaque_ennemi=0.4,
    pv_tour_ennemie=1400,
    degats_tour_ennemie=6,
    recharge_tour=1.4,
    multiplicateur_force=1.6,
    multiplicateur_faiblesse=0.7,
)

REGLES_NORMAL = Regles()

REGLES_DIFFICILE = Regles(
    energie_max=10,
    energie_initiale=5,
    energie_par_seconde=0.8,
    pause_ennemi=4,
    multiplicateur_pv_ennemi=1.0,
    multiplicateur_attaque_ennemi=1.0,
    pv_tour_ennemie=1800,
    degats_tour_ennemie=14,
    recharge_tour=1.0,
    rayon_detection=140,
    recharge_attaque=0.9,
    multiplicateur_force=1.4,
    multiplicateur_faiblesse=0.5,
)

REGLES_EXPERT = Regles(
    energie_max=10,
    energie_initiale=3,
    energie_par_seconde=0.5,
    pause_ennemi=1.8,
    multiplicateur_pv_ennemi=1.5,
    multiplicateur_attaque_ennemi=1.5,
    pv_tour_ennemie=2500,
    degats_tour_ennemie=22,
    recharge_tour=0.7,
    rayon_detection=170,
    recharge_attaque=0.7,
    multiplicateur_force=1.3,
    multiplicateur_faiblesse=0.4,
)

REGLES_CHEAT = Regles(
    energie_max=100,
    energie_initiale=100,
    energie_par_seconde=10,
    pause_ennemi=20,
    multiplicateur_pv_ennemi=0.1,
    multiplicateur_attaque_ennemi=0.1,
    degats_tour_joueur=100,
    degats_tour_ennemie=1,
)

NIVEAUX = {
    "decouverte": REGLES_DECOUVERTE,
    "facile": REGLES_FACILE,
    "normal": REGLES_NORMAL,
    "difficile": REGLES_DIFFICILE,
    "expert": REGLES_EXPERT,
    "cheat": REGLES_CHEAT,
}


# ---------------------------------------------------------------------------
# Tour
# ---------------------------------------------------------------------------


class Tour:
    def __init__(self, x, y, camp, pv, regles, *, id=0):
        self.regles = regles
        # Identifiant entier unique dans la partie, attribué par `Partie`.
        self.id = id

        self.x, self.y, self.camp = x, y, camp
        self.pv = self.pv_max = pv
        self.rayon = regles.rayon_tour
        self.recharge = 0.0

    @property
    def vivant(self):
        return self.pv > 0

    def blesser(self, degats):
        """Applique les dégâts sans permettre aux PV de devenir négatifs."""
        self.pv = max(0, self.pv - degats)


# ---------------------------------------------------------------------------
# Soldat
# ---------------------------------------------------------------------------


class Soldat:
    def __init__(self, perso, x, y, camp, regles, *, id=0):
        self.regles = regles
        # Identifiant entier unique dans la partie, attribué par `Partie`.
        # Il n'est jamais réutilisé, même après la mort du soldat.
        self.id = id

        if camp == "joueur":
            multiplicateur_pv = regles.multiplicateur_pv_joueur
            multiplicateur_attaque = regles.multiplicateur_attaque_joueur
            multiplicateur_vitesse = regles.multiplicateur_vitesse_joueur
        else:
            multiplicateur_pv = regles.multiplicateur_pv_ennemi
            multiplicateur_attaque = regles.multiplicateur_attaque_ennemi
            multiplicateur_vitesse = regles.multiplicateur_vitesse_ennemi

        self.perso = perso
        self.x, self.y, self.camp = x, y, camp

        self.pv = self.pv_max = perso.pv * multiplicateur_pv
        self.attaque = perso.attaque * multiplicateur_attaque
        self.vitesse = perso.vitesse * multiplicateur_vitesse

        self.rayon = 16
        self.recharge = 0.0

    @property
    def vivant(self):
        return self.pv > 0

    def blesser(self, degats):
        self.pv -= degats


# ---------------------------------------------------------------------------
# Utilitaires
# ---------------------------------------------------------------------------


def distance(a, b):
    return math.hypot(a.x - b.x, a.y - b.y)


# ---------------------------------------------------------------------------
# Partie
# ---------------------------------------------------------------------------


class Partie:
    def __init__(self, regles=REGLES_NORMAL, *, seed=None):
        """Crée une partie.

        ``seed`` initialise le générateur aléatoire propre à la partie (celui
        de l'IA). Deux parties créées avec la même graine et les mêmes
        actions évoluent à l'identique. Sans graine, une graine est tirée
        au hasard ; elle reste lisible dans ``self.seed`` et dans les logs
        pour rejouer une partie observée.
        """
        self.regles = regles

        self.seed = seed if seed is not None else secrets.randbits(32)
        # Générateur dédié : n'utilise ni ne modifie l'état global de `random`.
        self._rng = random.Random(self.seed)
        logger.info("Partie créée (graine %s)", self.seed)

        self.energie = regles.energie_initiale
        self.ia = IntelligenceArtificielle(regles, rng=self._rng)

        self.soldats = []
        self.tirs = []
        self._prochain_id_soldat = 0

        # Positions fixes des tours
        # Positions calculées selon les dimensions du terrain
        positions_x = (
            LARGEUR_BASE * 0.1875,
            LARGEUR_BASE * 0.5,
            LARGEUR_BASE * 0.8125,
        )

        positions_y_ennemi = (
            HAUTEUR_TERRAIN * 0.1833,
            HAUTEUR_TERRAIN * 0.0917,
            HAUTEUR_TERRAIN * 0.1833,
        )

        positions_y_joueur = (
            HAUTEUR_TERRAIN * 0.8167,
            HAUTEUR_TERRAIN * 0.9083,
            HAUTEUR_TERRAIN * 0.8167,
        )

        positions = (
            tuple(zip(positions_x, positions_y_ennemi)),
            tuple(zip(positions_x, positions_y_joueur)),
        )

        self.tours = []

        for x, y in positions[0][: regles.nombre_tours]:
            self.tours.append(
                Tour(x, y, "ennemi", regles.pv_tour_ennemie, regles, id=len(self.tours))
            )

        for x, y in positions[1][: regles.nombre_tours]:
            self.tours.append(
                Tour(x, y, "joueur", regles.pv_tour_joueur, regles, id=len(self.tours))
            )

        self.etat = "en_cours"
        self.actualiser_etat()

    @property
    def victoire(self):
        """Compatibilité temporaire avec les consommateurs historiques."""
        return self.etat == "victoire"

    @victoire.setter
    def victoire(self, valeur):
        """Accepte temporairement l'ancien indicateur booléen."""
        if valeur:
            self.etat = "victoire"
        elif self.etat == "victoire":
            self.etat = "en_cours"

    def actualiser_etat(self):
        """Met à jour l'état terminal, avec priorité à la victoire simultanée.

        Un état terminal est définitif. La vérification se fait après la
        résolution complète d'un cycle de simulation afin qu'une destruction
        simultanée des dernières tours des deux camps donne une victoire.
        """
        if self.etat != "en_cours":
            return self.etat

        joueur_vivant = any(tour.vivant for tour in self.tours if tour.camp == "joueur")
        ennemi_vivant = any(tour.vivant for tour in self.tours if tour.camp == "ennemi")

        if not ennemi_vivant:
            self.etat = "victoire"
            logger.info("Victoire !")
        elif not joueur_vivant:
            self.etat = "defaite"
            logger.info("Défaite.")
        else:
            self.etat = "en_cours"

        return self.etat

    def valider_placement(self, nom, x, y):
        """Valide un placement sans modifier l'état de la partie.

        Cette méthode est l'unique endroit où sont décidées les conditions
        métier autorisant le placement d'un personnage.
        """
        if self.etat != "en_cours":
            return ResultatAction(False, "partie_terminee", "La partie est terminée.")

        perso = PAR_NOM.get(nom) if isinstance(nom, str) else None
        if perso is None:
            return ResultatAction(False, "personnage_inconnu", "Personnage inconnu.")

        try:
            dans_zone = 0 <= x < LARGEUR_BASE and MILIEU < y < HAUTEUR_TERRAIN
        except TypeError:
            dans_zone = False

        if not dans_zone:
            return ResultatAction(
                False, "position_invalide", "Le placement est hors de votre zone."
            )

        cout = self.cout_personnage(perso)
        if self.energie < cout:
            return ResultatAction(
                False, "energie_insuffisante", "Énergie insuffisante.", cout
            )

        return ResultatAction(True, "ok", "Placement autorisé.", cout)

    def poser_avec_resultat(self, nom, x, y):
        """Tente un placement et renvoie son résultat métier détaillé.

        Le résultat est identique à celui de la validation en cas de refus.
        En cas d'acceptation, l'action est appliquée avant le retour.
        """
        resultat = self.valider_placement(nom, x, y)
        if not resultat.acceptee:
            return resultat

        perso = PAR_NOM[nom]
        self.energie -= resultat.cout
        #logger.info("Vous posez un %s", nom)
        self._ajouter_soldat(perso, x, y, "joueur")
        return resultat

    def _ajouter_soldat(self, perso, x, y, camp):
        """Crée un soldat avec un identifiant unique et l'ajoute à la partie."""
        soldat = Soldat(perso, x, y, camp, self.regles, id=self._prochain_id_soldat)
        self._prochain_id_soldat += 1
        self.soldats.append(soldat)
        return soldat

    def poser(self, nom, x, y):
        """Compatibilité historique : effectue le placement et renvoie un booléen."""
        return self.poser_avec_resultat(nom, x, y).acceptee

    def avancer(self, dt):
        """Fait avancer le jeu de dt secondes."""

        if self.etat != "en_cours":
            return

        self.energie = min(
            self.regles.energie_max,
            self.energie + self.regles.energie_par_seconde * dt,
        )

        # L'IA décide des apparitions ; le moteur crée les soldats.
        for apparition in self.ia.decider_apparitions(dt):
            self._ajouter_soldat(
                apparition.personnage, apparition.x, apparition.y, "ennemi"
            )

        # Actions des soldats
        for soldat in self.soldats:
            if soldat.vivant:
                self._agir(soldat, dt)

        # Actions des tours
        for tour in self.tours:
            if tour.vivant:
                self._tirer(tour, dt)

        # Nettoyage des éléments détruits
        self.soldats = [soldat for soldat in self.soldats if soldat.vivant]

        self.tirs = [(a, b, t - dt, camp) for a, b, t, camp in self.tirs if t > dt]

        # La fin de partie est déterminée une fois le cycle entièrement résolu.
        self.actualiser_etat()

    def cout_personnage(self, perso):
        return perso.cout * self.regles.cout_personnages

    def _agir(self, soldat, dt):
        soldat.recharge -= dt

        ennemis = [e for e in self.soldats if e.camp != soldat.camp and e.vivant]

        proches = [
            e for e in ennemis if distance(soldat, e) < self.regles.rayon_detection
        ]

        tours = [t for t in self.tours if t.camp != soldat.camp and t.vivant]

        choix = proches or tours

        if not choix:
            return

        cible = min(choix, key=lambda c: distance(soldat, c))
        ecart = distance(soldat, cible)

        if ecart > soldat.perso.portee + cible.rayon:
            pas = soldat.vitesse * dt / ecart

            soldat.x += (cible.x - soldat.x) * pas
            soldat.y += (cible.y - soldat.y) * pas

        elif soldat.recharge <= 0:
            degats = soldat.attaque

            if isinstance(cible, Soldat):
                if cible.perso.nom == soldat.perso.fort_contre:
                    degats *= self.regles.multiplicateur_force

                elif cible.perso.nom == soldat.perso.faible_contre:
                    degats *= self.regles.multiplicateur_faiblesse

            cible.blesser(degats)

            soldat.recharge = self.regles.recharge_attaque

            self.tirs.append(
                ((soldat.x, soldat.y), (cible.x, cible.y), 0.15, soldat.camp)
            )

    def _tirer(self, tour, dt):
        tour.recharge -= dt

        if tour.recharge > 0:
            return

        a_portee = [
            soldat
            for soldat in self.soldats
            if soldat.camp != tour.camp
            and soldat.vivant
            and distance(tour, soldat) < self.regles.portee_tour
        ]

        if a_portee:
            cible = min(
                a_portee,
                key=lambda soldat: distance(tour, soldat),
            )

            degats = (
                self.regles.degats_tour_joueur
                if tour.camp == "joueur"
                else self.regles.degats_tour_ennemie
            )

            cible.blesser(degats)

            tour.recharge = self.regles.recharge_tour

            self.tirs.append(((tour.x, tour.y), (cible.x, cible.y), 0.15, tour.camp))
