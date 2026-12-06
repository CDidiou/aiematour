# Niveaux de difficulté – La Bataille des Tours

## 1. Objectif

`Regles` est le système de configuration de la difficulté. Il regroupe les paramètres qui influencent l'équilibre d'une partie, sans modifier la logique de simulation dans `Partie`, `Soldat` ou `Tour`.

Les profils sont définis dans `regles.py` et exposés via le dictionnaire `NIVEAUX` :

| Clé | Profil |
|---|---|
| `decouverte` | Découverte |
| `facile` | Facile |
| `normal` | Normal (valeurs par défaut de `Regles`) |
| `difficile` | Difficile |
| `expert` | Expert |
| `cheat` | Mode triche |

## 2. Architecture réellement implémentée

### 2.1. Familles de paramètres

Trois familles coexistent :

1. **Configuration du terrain** (hors `Regles`, constantes de module)  
   Largeur, hauteur, panneau, milieu, positions de référence.

2. **Règles de jeu réglables par difficulté** (`Regles`)  
   Énergie, apparition des ennemis, tours, détection, multiplicateurs soldats, avantages/faiblesses.

3. **Caractéristiques de base des personnages** (`personnages.py`)  
   PV, attaque, vitesse, portée, coût, forces et faiblesses nominatives.

Les profils modifient les règles générales ; ils ne réécrivent pas les personnages un par un.

### 2.2. Multiplicateurs des soldats (remplace l'ancien `force_ennemi`)

Il n'existe **plus** de paramètre unique `force_ennemi`. La puissance des soldats est réglée par des coefficients séparés :

| Paramètre | Défaut | Rôle |
|---|---:|---|
| `multiplicateur_pv_joueur` | 1.0 | PV des soldats du joueur |
| `multiplicateur_pv_ennemi` | 1.0 | PV des soldats ennemis |
| `multiplicateur_attaque_joueur` | 1.0 | Attaque des soldats du joueur |
| `multiplicateur_attaque_ennemi` | 1.0 | Attaque des soldats ennemis |
| `multiplicateur_vitesse_joueur` | 1.0 | Vitesse des soldats du joueur |
| `multiplicateur_vitesse_ennemi` | 1.0 | Vitesse des soldats ennemis |

Ces valeurs sont appliquées à la création d'un `Soldat` :

```text
pv      = perso.pv      * multiplicateur_pv_(camp)
attaque = perso.attaque * multiplicateur_attaque_(camp)
vitesse = perso.vitesse * multiplicateur_vitesse_(camp)
```

### 2.3. Autres paramètres de `Regles`

**Énergie**

| Paramètre | Défaut |
|---|---:|
| `energie_max` | 10 |
| `energie_initiale` | 5 |
| `energie_par_seconde` | 1.0 |
| `cout_personnages` | 1.0 |

**Apparition des ennemis**

| Paramètre | Défaut |
|---|---:|
| `pause_ennemi` | 7.0 |
| `nombre_ennemis` | 1 |
| `position_ennemi_min` | 60 |
| `position_ennemi_max` | 420 |
| `position_ennemi_y` | 180 |

**Tours**

| Paramètre | Défaut |
|---|---:|
| `pv_tour_joueur` | 900 |
| `pv_tour_ennemie` | 1500 |
| `portee_tour` | 130 |
| `degats_tour_joueur` | 25 |
| `degats_tour_ennemie` | 8 |
| `recharge_tour` | 1.2 |
| `nombre_tours` | 3 |
| `rayon_tour` | 28 |

Les tours des deux camps peuvent être entièrement détruites (PV à zéro). Il n'y a plus de plancher de protection.

**Soldats (comportement)**

| Paramètre | Défaut |
|---|---:|
| `rayon_detection` | 120 |
| `recharge_attaque` | 1.0 |

**Avantages / faiblesses**

| Paramètre | Défaut |
|---|---:|
| `multiplicateur_force` | 1.5 |
| `multiplicateur_faiblesse` | 0.6 |

## 3. Profils de difficulté (valeurs réellement utilisées)

| Profil | pause | energie_init | energie/s | mult. PV enn. | mult. att. enn. | PV tour enn. | dégâts tour enn. | recharge tour | mult. force | mult. faiblesse |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Découverte | 12 | 10 | 1.5 | 0.25 | 0.25 | 1200 | 4 | 1.5 | 1.8 | 0.8 |
| Facile | 9 | 8 | 1.2 | 0.4 | 0.4 | 1400 | 6 | 1.4 | 1.6 | 0.7 |
| Normal | 7 | 5 | 1.0 | 1.0 | 1.0 | 1500 | 8 | 1.2 | 1.5 | 0.6 |
| Difficile | 4 | 5 | 0.8 | 1.0 | 1.0 | 1800 | 14 | 1.0 | 1.4 | 0.5 |
| Expert | 1.8 | 3 | 0.5 | 1.5 | 1.5 | 2500 | 22 | 0.7 | 1.3 | 0.4 |
| Cheat | 20 | 100 | 10 | 0.1 | 0.1 | 1500 | 1 | 1.2 | 1.5 | 0.6 |

Notes :

- En Difficile et Expert, `rayon_detection` et `recharge_attaque` sont aussi renforcés (140 / 0.9 et 170 / 0.7).
- En Cheat, `degats_tour_joueur` passe à 100.
- Les multiplicateurs de **vitesse** restent à 1.0 sur tous les profils actuels.
- Les multiplicateurs **joueur** (PV / attaque / vitesse) restent à 1.0 sur tous les profils actuels.

## 4. Principaux leviers de difficulté

| Rang | Paramètre | Influence |
|---|---|---|
| 1 | `pause_ennemi` | Pression permanente |
| 2 | `multiplicateur_pv_ennemi` / `multiplicateur_attaque_ennemi` | Résistance et puissance des soldats adverses |
| 3 | `energie_par_seconde` / `energie_initiale` | Capacité de déploiement |
| 4 | `pv_tour_ennemie` | Durée nécessaire pour gagner |
| 5 | `degats_tour_ennemie` | Dangerosité des défenses adverses (risque de défaite) |

## 5. Ce qui n'est plus d'actualité

- `force_ennemi` : **supprimé**, remplacé par les multiplicateurs PV / attaque / vitesse séparés.
- `pv_mini_tours_joueur` : **supprimé** ; les tours joueur peuvent atteindre 0 PV et provoquer une défaite.
- Les anciens libellés `vitesse_joueur`, `attaque_ennemie`, `pv_ennemi` en tant que champs de `Regles` n'existent pas : seuls les préfixes `multiplicateur_*` sont utilisés.

## 6. Point d'attention pour les évolutions

Les profils peuvent faire varier indépendamment la résistance, l'attaque et la vitesse des deux camps. Toute évolution d'équilibrage doit passer par ces champs (ou de nouveaux champs de `Regles`), sans réintroduire un coefficient unique du type `force_ennemi`.
