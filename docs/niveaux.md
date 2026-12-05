Objectif : faire de `Regles` un véritable **système de configuration de la difficulté**, capable de modifier pratiquement tous les paramètres qui influencent l'équilibre d'une partie, sans toucher à la logique du jeu.


Il faut mieux distinguer les paramètres qui influencent réellement la difficulté de ceux qui définissent le fonctionnement général du jeu.

# **1. Les paramètres à rendre réglables**

Six catégories.

## **A. Gestion de l'énergie**

Priorité élevée

On a déjà les trois paramètres essentiels.

| Paramètre             | Actuel | Intérêt                                |
| --------------------- | ------ | -------------------------------------- |
| `energie_max`         | 10     | Limiter les réserves                   |
| `energie_initiale`    | 5      | Accélérer ou ralentir le début         |
| `energie_par_seconde` | 1.0    | Faciliter ou compliquer le déploiement |


On pourrait éventuellement ajouter :

\- `cout_personnages` : coefficient multiplicateur du coût des personnages.

Cela permettrait de rendre toutes les unités plus coûteuses sans modifier individuellement leurs caractéristiques.

Exemple :

- Découverte : 0,8
- Normal : 1,0
- Expert : 1,3

Attention : ce coefficient devrait être appliqué au moment de vérifier et de déduire le coût dans `poser()`.

## **B. Apparition des ennemis**

Priorité très élevée

C'est probablement le deuxième levier le plus important pour équilibrer le jeu.

| Paramètre        | Actuel | Intérêt                         |
| ---------------- | ------ | ------------------------------- |
| `pause_ennemi`   | 7.0    | Fréquence des apparitions       |
| `force_ennemi`   | 0.5    | Résistance et puissance         |
| `nombre_ennemis` | 1      | Nombre d'ennemis par apparition |

Il faut ajouter :

- `nombre_ennemis` : nombre de soldats générés à chaque apparition.
- `position_ennemi_min` : limite horizontale minimale.
- `position_ennemi_max` : limite horizontale maximale.
- `position_ennemi_y` : hauteur d'apparition.

Le nombre d'ennemis est un levier de difficulté particulièrement intéressant.

Par exemple :

| Difficulté | Pause | Force | Ennemis |
| ---------- | ----- | ----- | ------- |
| Découverte | 12 s  | 0,25  | 1       |
| Facile     | 9 s   | 0,4   | 1       |
| Normal     | 7 s   | 0,5   | 1       |
| Difficile  | 4 s   | 1,0   | 1       |
| Expert     | 1,8 s | 1,5   | 1       |


## **C. Caractéristiques des tours**

Priorité très élevée

A compléter avec la liste suivante.

| Paramètre              | Actuel | Intérêt                       |
| ---------------------- | ------ | ----------------------------- |
| `pv_tour_joueur`       | 900    | Résistance des tours alliées  |
| `pv_tour_ennemie`      | 1500   | Résistance des tours adverses |
| `pv_mini_tours_joueur` | 0,15   | Protection minimale           |
| `portee_tour`          | 130    | Distance d'attaque            |
| `degats_tour_joueur`   | 25     | Puissance défensive           |
| `degats_tour_ennemie`  | 8      | Puissance adverse             |
| `recharge_tour`        | 1,2    | Cadence de tir                |

A ajouter :

- `nombre_tours` : nombre de tours par camp.
- `rayon_tour` : taille de collision des tours.


## **D. Comportement des soldats**

Priorité élevée

C'est une catégorie intéressante parce qu'elle permet de modifier la difficulté sans simplement augmenter les dégâts.

| Paramètre          | Actuel | Intérêt                               |
| ------------------ | ------ | ------------------------------------- |
| `rayon_detection`  | 120    | Distance de recherche des adversaires |
| `recharge_attaque` | 1.0    | Cadence des attaques                  |

A ajouter :

- `multiplicateur_vitesse_joueur` : vitesse des soldats du joueur.
- `multiplicateur_vitesse_ennemi` : vitesse des soldats ennemis.
- `multiplicateur_attaque_joueur` : puissance des soldats du joueur.
- `multiplicateur_attaque_ennemi` : puissance des soldats ennemis.
- `multiplicateur_pv_joueur` : résistance des soldats du joueur.

Cela permet de créer des difficultés différentes sans modifier les caractéristiques originales des personnages.


## **E. Avantages et faiblesses des personnages**

Priorité moyenne

Actuellement, les multiplicateurs sont codés directement dans `_agir()` :

```
if cible.perso.nom == soldat.perso.fort_contre:    degats *= 1.5elif cible.perso.nom == soldat.perso.faible_contre:    degats *= 0.6
```

A intégrer aux règles :

```
multiplicateur_force: float = 1.5multiplicateur_faiblesse: float = 0.6
```

Cela permettrait de doser l'importance de la stratégie selon le niveau.

Par exemple :

| Difficulté | Avantage | Faiblesse |
| ---------- | -------- | --------- |
| Découverte | 1,8      | 0,8       |
| Facile     | 1,6      | 0,7       |
| Normal     | 1,5      | 0,6       |
| Difficile  | 1,4      | 0,5       |
| Expert     | 1,3      | 0,4       |

L'intérêt est de rendre les avantages tactiques plus ou moins déterminants.


# **2. Une dataclass enrichie**

```
@dataclass(frozen=True)class Regles:    """Paramètres qui déterminent le comportement d'une partie."""    # Énergie    energie_max: int = 10    energie_initiale: int = 5    energie_par_seconde: float = 1.0    cout_personnages: float = 1.0    # Apparition des ennemis    pause_ennemi: float = 7.0    force_ennemi: float = 0.5    nombre_ennemis: int = 1    position_ennemi_min: int = 60    position_ennemi_max: int = 420    position_ennemi_y: int = 180    # Tours    pv_tour_joueur: int = 900    pv_tour_ennemie: int = 1500    pv_mini_tours_joueur: float = 0.15    portee_tour: float = 130.0    degats_tour_joueur: int = 25    degats_tour_ennemie: int = 8    recharge_tour: float = 1.2    # Soldats    rayon_detection: float = 120.0    recharge_attaque: float = 1.0    vitesse_joueur: float = 1.0    vitesse_ennemie: float = 1.0    attaque_joueur: float = 1.0    attaque_ennemie: float = 1.0    pv_joueur: float = 1.0
```


# **3. Un point architectural important : ne pas tout mettre dans Regles**

Il y a trois familles de paramètres.

**1. Configuration du terrain**

Indépendante de la difficulté

- Largeur et hauteur
- Dimensions du panneau
- Position des tours
- Dimensions des zones de placement

**2. Règles de jeu**

Réglables par difficulté

- Énergie
- Apparition des ennemis
- PV et dégâts
- Vitesse
- Portée
- Cadence d'attaque
- Avantages et faiblesses

**3. Caractéristiques des personnages**

Indépendantes des profils

- Points de vie de base
- Attaque de base
- Vitesse de base
- Portée de base
- Coût de base
- Forces et faiblesses

Cette séparation est importante : les profils de difficulté doivent modifier les règles générales sans avoir à réécrire les caractéristiques individuelles des personnages.

# **4. Les cinq paramètres qui influencent le plus la difficulté**

Les cinq principaux leviers pour équilibrer les niveaux :

| Rang | Paramètre             | Influence                         |
| ---- | --------------------- | --------------------------------- |
| 1    | `pause_ennemi`        | Pression permanente               |
| 2    | `force_ennemi`        | Résistance et puissance adverse   |
| 3    | `energie_par_seconde` | Capacité de déploiement           |
| 4    | `pv_tour_ennemie`     | Durée nécessaire pour gagner      |
| 5    | `degats_tour_ennemie` | Dangerosité des défenses adverses |

Les autres paramètres permettent d'affiner l'expérience et de créer des profils de difficulté plus originaux.


## **Plan d'action**

En trois étapes :

1. **Étape 1 :** enrichir `Regles` avec les paramètres qui influencent directement les combats et l'économie.
2. **Étape 2 :** modifier `Partie`, `Soldat` et `Tour` pour qu'ils utilisent systématiquement ces paramètres.
3. **Étape 3 :** rééquilibrer les cinq profils de difficulté à partir de tests réels.

A modifier : dans le code actuel, `force_ennemi` multiplie à la fois les PV et l'attaque des ennemis. C'est pratique, mais cela ne permet pas de régler indépendamment leur résistance et leur puissance offensive. Il faut deux coefficients distincts.

