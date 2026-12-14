# Niveaux de difficulté – La Bataille des Tours

- **Statut :** Référence
- **Domaine :** Moteur
- **Dernière vérification :** À vérifier (non relue depuis la migration)
- **Documents associés :** `engine/rules.md`, `engine/ai.md`

## 1. Objectif

`Regles` est le système de configuration de la difficulté. Il regroupe les paramètres qui influencent l'équilibre d'une partie, sans modifier la logique de simulation dans `Partie`, `Soldat` ou `Tour`.

Les paramètres sont organisés **par camp** : les deux camps (A et B) obéissent aux mêmes règles, mais chacun a ses propres valeurs. Un niveau de difficulté est un ensemble de valeurs différentes pour le camp B (l'adversaire) et pour les réglages communs ; le mode `duel` donne les mêmes valeurs aux deux camps.

Les profils sont définis dans `regles.py` et exposés via le dictionnaire `NIVEAUX` :

| Clé | Profil |
|---|---|
| `decouverte` | Découverte |
| `facile` | Facile |
| `normal` | Normal (valeurs par défaut de `Regles`) |
| `difficile` | Difficile |
| `expert` | Expert |
| `cheat` | Mode triche |
| `duel` | Deux camps strictement identiques |

> **Statut : valeurs provisoires.** Les profils ne sont pas encore calibrés. Ils servent à rendre le jeu jouable pendant le développement et peuvent être modifiés librement : seule la structure décrite ici fait référence.

## 2. Architecture

### 2.1. Familles de paramètres

Quatre familles coexistent :

1. **Terrain** (`commun/terrain.py`, constantes de module, indépendantes du niveau) : largeur 480, hauteur 600, ligne médiane, positions des tours, zones de pose.
2. **Paramètres d'un camp** (`ParametresCamp`) : ce qui peut différer entre A et B.
3. **Paramètres de l'IA** (`ParametresIA`) : le rythme et le placement des vagues de renforts.
4. **Règles communes** (champs directs de `Regles`) : tours, détection, avantages/faiblesses.

Les caractéristiques de base des six personnages restent dans `personnages.py`. Les profils modifient les règles et les paramètres des camps ; ils ne réécrivent pas les personnages un par un.

```python
@dataclass(frozen=True)
class Regles:
    camp_a: ParametresCamp
    camp_b: ParametresCamp
    ia: ParametresIA
    # + règles communes (portee_tour, recharge_tour, ...)

    def pour(self, camp) -> ParametresCamp: ...
```

Le moteur n'a jamais besoin de savoir « qui est l'ennemi » : il demande `regles.pour(camp)`.

### 2.2. `ParametresCamp` : ce qui peut différer d'un camp à l'autre

| Paramètre | Défaut | Rôle |
|---|---:|---|
| `energie_max` | 10 | Plafond de l'énergie du camp |
| `energie_initiale` | 5 | Énergie au début de la partie |
| `energie_par_seconde` | 1.0 | Régénération |
| `cout_personnages` | 1.0 | Multiplicateur du coût des personnages |
| `pv_tour` | 900 | Points de vie de chaque tour |
| `degats_tour` | 25 | Dégâts de chaque tir de tour |
| `multiplicateur_pv` | 1.0 | PV des soldats du camp |
| `multiplicateur_attaque` | 1.0 | Attaque des soldats du camp |
| `multiplicateur_vitesse` | 1.0 | Vitesse des soldats du camp |

Par défaut, `Regles.camp_a` utilise ces valeurs et `Regles.camp_b` les reprend avec `pv_tour=1500` et `degats_tour=8` (profil Normal).

Les multiplicateurs sont appliqués à la création d'un `Soldat`, selon le camp du soldat :

```text
pv      = perso.pv      * regles.pour(camp).multiplicateur_pv
attaque = perso.attaque * regles.pour(camp).multiplicateur_attaque
vitesse = perso.vitesse * regles.pour(camp).multiplicateur_vitesse
```

Le coût effectivement payé pour poser un personnage est `perso.cout * regles.pour(camp).cout_personnages`.

### 2.3. `ParametresIA` : les vagues de renforts

| Paramètre | Défaut | Rôle |
|---|---:|---|
| `pause` | 7.0 | Délai en secondes entre deux vagues |
| `nombre_par_vague` | 1 | Personnages tentés à chaque vague |
| `x_min` | 60 | Abscisse minimale d'apparition |
| `x_max` | 420 | Abscisse maximale d'apparition |
| `distance_fond` | 180 | Distance au bord arrière du camp (y = 180 pour B, y = 420 pour A) |

Ces réglages ne dépendent pas du camp piloté : le même `ParametresIA` sert à toute IA de la partie. Voir `ai.md` pour le comportement.

**L'IA paie son énergie.** Sa cadence n'est donc plus fixée par `pause` seul : une vague n'est envoyée que si l'énergie de son camp (`regles.camp_b.energie_*`) permet de payer au moins un personnage. Avec les valeurs actuelles, le camp B récupère plus d'énergie entre deux vagues que le coût moyen d'un personnage, si bien que `pause` reste le facteur limitant. Si l'on réduit `pause` ou augmente `nombre_par_vague`, c'est `energie_par_seconde` du camp B qui deviendra le facteur limitant.

### 2.4. Règles communes

| Paramètre | Défaut | Rôle |
|---|---:|---|
| `portee_tour` | 130 | Portée des tours |
| `recharge_tour` | 1.2 | Délai entre deux tirs d'une tour (s) |
| `nombre_tours` | 3 | Tours par camp |
| `rayon_tour` | 28 | Rayon d'une tour |
| `rayon_detection` | 120 | Distance à laquelle un soldat remarque un adversaire |
| `recharge_attaque` | 1.0 | Délai entre deux attaques d'un soldat (s) |
| `multiplicateur_force` | 1.5 | Dégâts d'une attaque avec avantage |
| `multiplicateur_faiblesse` | 0.6 | Dégâts d'une attaque avec faiblesse |

Les tours des deux camps peuvent être entièrement détruites (PV à zéro) : il n'y a pas de plancher de protection.

## 3. Profils de difficulté (valeurs actuelles du code)

| Profil | pause IA | A : énergie init. | A : énergie/s | B : PV tour | B : dégâts tour | B : mult. PV | B : mult. att. | recharge tour | mult. force | mult. faiblesse |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Découverte | 9 | 10 | 1.5 | 1200 | 4 | 0.25 | 0.25 | 1.5 | 1.8 | 0.8 |
| Facile | 9 | 8 | 1.2 | 1400 | 6 | 0.4 | 0.4 | 1.4 | 1.6 | 0.7 |
| Normal | 7 | 5 | 1 | 1500 | 8 | 1 | 1 | 1.2 | 1.5 | 0.6 |
| Difficile | 9 | 5 | 0.8 | 1800 | 14 | 1 | 1 | 1 | 1.4 | 0.5 |
| Expert | 9 | 3 | 0.7 | 2000 | 18 | 1.2 | 1.1 | 0.9 | 1.3 | 0.4 |
| Cheat | 9 | 8 | 3.7 | 2000 | 18 | 0.1 | 0.1 | 0.9 | 2.8 | 1.5 |
| Duel | 7 | 5 | 1 | 900 | 25 | 1 | 1 | 1.2 | 1.5 | 0.6 |

Lecture du tableau :

- Les colonnes « A : … » décrivent le camp du joueur ; les colonnes « B : … » décrivent l'adversaire.
- Dans le profil `duel`, le camp B a exactement les valeurs du camp A (900 PV, 25 dégâts, multiplicateurs à 1).
- Les valeurs non listées sont les valeurs par défaut des § 2.2 à 2.4 sur **tous** les profils : `energie_max`, `cout_personnages`, `multiplicateur_vitesse`, `multiplicateur_pv` et `multiplicateur_attaque` du camp A, `nombre_par_vague`, `x_min`, `x_max`, `distance_fond`, `portee_tour`, `nombre_tours`, `rayon_tour`, `rayon_detection`, `recharge_attaque`.
- L'énergie du camp B est la valeur par défaut (5 au départ, 1 par seconde) sur tous les profils : elle n'est pas encore un levier de difficulté.

Points à revoir lors de la future calibration :

- Les profils Difficile, Expert et Cheat ont la même `pause` que Facile (9) ; seul Normal a 7.
- Cheat reprend les PV et les dégâts de tour d'Expert (2000 / 18) tout en affaiblissant fortement les soldats adverses (×0,1).

## 4. Principaux leviers de difficulté

| Rang | Paramètre | Influence |
|---|---|---|
| 1 | `ia.pause` | Pression permanente |
| 2 | `camp_b.multiplicateur_pv` / `camp_b.multiplicateur_attaque` | Résistance et puissance des soldats adverses |
| 3 | `camp_a.energie_par_seconde` / `camp_a.energie_initiale` | Capacité de déploiement du joueur |
| 4 | `camp_b.pv_tour` | Durée nécessaire pour gagner |
| 5 | `camp_b.degats_tour` | Dangerosité des défenses adverses (risque de défaite) |
| 6 | `camp_b.energie_par_seconde` / `camp_b.energie_initiale` | Capacité de déploiement de l'IA (contraint quand `pause` est court) |

## 5. Ce qui n'est plus d'actualité

- `force_ennemi` : supprimé depuis longtemps, remplacé par des multiplicateurs séparés.
- Les champs de `Regles` suffixés `_joueur` et `_ennemi` / `_ennemie` (`multiplicateur_pv_ennemi`, `pv_tour_joueur`, `degats_tour_ennemie`, `energie_par_seconde`, `pause_ennemi`, `nombre_ennemis`, `position_ennemi_min`, `position_ennemi_max`, `position_ennemi_y`...) : **n'existent plus**. Ils sont remplacés par `camp_a`, `camp_b` et `ia` :

| Ancien nom | Nouveau nom |
|---|---|
| `energie_max`, `energie_initiale`, `energie_par_seconde`, `cout_personnages` | `camp_x.energie_max`, etc. (par camp) |
| `pv_tour_joueur` / `pv_tour_ennemie` | `camp_a.pv_tour` / `camp_b.pv_tour` |
| `degats_tour_joueur` / `degats_tour_ennemie` | `camp_a.degats_tour` / `camp_b.degats_tour` |
| `multiplicateur_{pv,attaque,vitesse}_joueur` | `camp_a.multiplicateur_{pv,attaque,vitesse}` |
| `multiplicateur_{pv,attaque,vitesse}_ennemi` | `camp_b.multiplicateur_{pv,attaque,vitesse}` |
| `pause_ennemi` | `ia.pause` |
| `nombre_ennemis` | `ia.nombre_par_vague` |
| `position_ennemi_min` / `position_ennemi_max` | `ia.x_min` / `ia.x_max` |
| `position_ennemi_y` (absolu) | `ia.distance_fond` (relatif au bord arrière du camp) |

- `pv_mini_tours_joueur` : supprimé. Les tours des deux camps peuvent atteindre 0 PV.

## 6. Point d'attention pour les évolutions

Toute évolution d'équilibrage doit passer par les champs de `ParametresCamp`, `ParametresIA` ou de `Regles`. Il ne faut pas réintroduire de champs spécifiques à « un joueur » ou « un ennemi » dans `Regles` : le moteur doit rester symétrique et ne connaître que les camps.

Pour construire un profil de test, le plus simple est de partir d'un profil existant et de remplacer un sous-ensemble :

```python
from dataclasses import replace

regles = replace(REGLES_NORMAL, ia=replace(REGLES_NORMAL.ia, pause=3))
```

Un changement du rythme ou des paramètres de l'IA (`ia.pause`, `nombre_par_vague`, positions...) fait échouer `tests/server/engine/test_ai_reference.py`, qui fige les décisions de l'IA à graine fixe sur chaque profil : mettre alors à jour ses valeurs de référence, en connaissance de cause. Les réglages de puissance des soldats et des tours n'y interviennent pas : la trace est mesurée sans déplacement ni combat.
