# Paramètres et niveaux de difficulté

- **Statut :** Référence (profils provisoires)
- **Domaine :** Moteur
- **Dernière vérification :** 2026-12-17 (lecture du code ; tests non exécutés)
- **Documents associés :** [`rules.md`](rules.md), [`characters.md`](characters.md), [`ai.md`](ai.md)

## 1. Principe

`Regles` regroupe les paramètres d'une partie. Les paramètres propres à un camp sont portés par `ParametresCamp` ; les paramètres des vagues de renforts sont portés par `ParametresIA` ; les paramètres restants sont communs aux deux camps.

Le moteur ne raisonne pas en termes de « joueur » et d'« ennemi » : il consulte les paramètres du camp concerné avec `regles.pour(camp)`. Un profil de difficulté est une configuration, pas une branche spéciale dans la simulation.

Les profils sont définis dans `server/moteur/rules.py` et exposés par `NIVEAUX` : `decouverte`, `facile`, `normal`, `difficile`, `expert`, `cheat` et `duel`.

**Les valeurs ci-dessous décrivent le code actuel. Les profils ne sont pas encore calibrés et peuvent évoluer.**

## 2. Familles de paramètres

### 2.1. Paramètres d'un camp — `ParametresCamp`

| Paramètre | Défaut | Rôle |
|---|---:|---|
| `energie_max` | 10 | Réserve maximale |
| `energie_initiale` | 5 | Réserve au début de la partie |
| `energie_par_seconde` | 1.0 | Régénération |
| `cout_personnages` | 1.0 | Multiplicateur du coût de placement |
| `pv_tour` | 900 | PV de chaque tour |
| `degats_tour` | 25 | Dégâts par tir de tour |
| `multiplicateur_pv` | 1.0 | PV des soldats du camp |
| `multiplicateur_attaque` | 1.0 | Attaque des soldats du camp |
| `multiplicateur_vitesse` | 1.0 | Vitesse des soldats du camp |

Les caractéristiques de base des personnages sont définies séparément dans `commun/characters.py`. À la création d'un soldat, les multiplicateurs du camp sont appliqués à ses PV, son attaque et sa vitesse. Le coût de placement est multiplié par `cout_personnages`.

### 2.2. Paramètres de l'IA — `ParametresIA`

| Paramètre | Défaut | Rôle |
|---|---:|---|
| `pause` | 7.0 s | Délai entre les vagues |
| `nombre_par_vague` | 1 | Nombre maximal de poses tentées par vague |
| `x_min` | 60 | Abscisse minimale de pose |
| `x_max` | 420 | Abscisse maximale de pose |
| `distance_fond` | 180 | Distance au bord arrière du camp |

Les coordonnées verticales sont calculées à partir du camp : `y = distance_fond` pour B et `y = hauteur_terrain - distance_fond` pour A. Le comportement détaillé est décrit dans [`ai.md`](ai.md).

L'IA paie les coûts sur l'énergie de son camp. `pause` fixe l'échéance d'une tentative, mais l'énergie disponible peut réduire le nombre de poses ou empêcher une vague.

### 2.3. Paramètres communs de `Regles`

| Paramètre | Défaut | Rôle |
|---|---:|---|
| `portee_tour` | 130 | Portée de tir d'une tour |
| `recharge_tour` | 1.2 s | Délai entre deux tirs |
| `nombre_tours` | 3 | Tours initiales par camp |
| `rayon_tour` | 28 | Rayon d'une tour |
| `rayon_detection` | 120 | Rayon de recherche des soldats adverses |
| `recharge_attaque` | 1.0 s | Délai entre deux attaques d'un soldat |
| `multiplicateur_force` | 1.5 | Coefficient d'avantage |
| `multiplicateur_faiblesse` | 0.6 | Coefficient de faiblesse |

Les dimensions du terrain et les zones de pose sont des constantes de `commun/terrain.py`, pas des paramètres de difficulté.

## 3. Valeurs des profils actuels

Le tableau présente les valeurs qui diffèrent des valeurs par défaut. Les multiplicateurs de vitesse des deux camps valent 1.0 dans tous les profils actuels.

| Profil | Pause IA (s) | A : énergie initiale | A : énergie/s | B : PV tour | B : dégâts tour | B : mult. PV | B : mult. attaque | Recharge tour (s) | Force | Faiblesse |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Découverte | 9 | 10 | 1.5 | 1200 | 4 | 0.25 | 0.25 | 1.5 | 1.8 | 0.8 |
| Facile | 9 | 8 | 1.2 | 1400 | 6 | 0.4 | 0.4 | 1.4 | 1.6 | 0.7 |
| Normal | 7 | 5 | 1.0 | 1500 | 8 | 1.0 | 1.0 | 1.2 | 1.5 | 0.6 |
| Difficile | 9 | 5 | 0.8 | 1800 | 14 | 1.0 | 1.0 | 1.0 | 1.4 | 0.5 |
| Expert | 9 | 3 | 0.7 | 2000 | 18 | 1.2 | 1.1 | 0.9 | 1.3 | 0.4 |
| Cheat | 9 | 8 | 3.7 | 2000 | 18 | 0.1 | 0.1 | 0.9 | 2.8 | 1.5 |
| Duel | 7 | 5 | 1.0 | 900 | 25 | 1.0 | 1.0 | 1.2 | 1.5 | 0.6 |

Lecture du tableau :

- Les colonnes A décrivent le camp A ; les colonnes B décrivent le camp B.
- Les paramètres non présentés conservent leurs valeurs par défaut.
- Le camp B conserve `energie_initiale = 5` et `energie_par_seconde = 1.0` dans tous les profils actuels.
- Le camp A conserve les valeurs par défaut pour ses tours et les multiplicateurs de ses soldats.
- `duel` configure les deux camps de manière identique : tours à 900 PV et 25 dégâts, multiplicateurs de soldats à 1.0.

## 4. Leviers d'équilibrage

Les principaux leviers disponibles sont :

1. `ia.pause` et `ia.nombre_par_vague` : fréquence et volume des tentatives de renforts ;
2. les paramètres d'énergie de chaque camp : capacité de déploiement ;
3. les multiplicateurs de PV, d'attaque et de vitesse : puissance des soldats ;
4. les PV et dégâts des tours : résistance et dangerosité des défenses ;
5. `recharge_tour` et les coefficients de force/faiblesse : rythme des combats et poids des contres.

Les profils actuels utilisent surtout les paramètres du camp A et les caractéristiques défensives/offensives du camp B. L'énergie du camp B n'est pas encore utilisée comme levier de difficulté.

## 5. Faire varier un profil pour un test

Les dataclasses étant immuables, `dataclasses.replace` permet de créer une variante sans modifier le profil de référence :

```python
from dataclasses import replace
from aiematour.server.moteur.rules import REGLES_NORMAL

regles_test = replace(
    REGLES_NORMAL,
    ia=replace(REGLES_NORMAL.ia, pause=3.0),
)
```

Les changements de paramètres IA peuvent modifier la séquence aléatoire de décisions. Le test `tests/server/engine/test_ai_reference.py` fige les traces attendues par profil : toute mise à jour de référence doit être volontaire et justifiée.

## 6. Anciens paramètres

Les anciens champs nommés selon les rôles (`*_joueur`, `*_ennemi`, `pause_ennemi`, `nombre_ennemis`, `position_ennemi_*`, etc.) ne font plus partie de `Regles`.

Ils ont été remplacés par des paramètres par camp (`camp_a`, `camp_b`) et par les paramètres de l'IA (`ia`). Ne pas réintroduire cette distinction : le moteur doit appliquer les mêmes règles aux deux camps et ne différencier que leurs valeurs de configuration.
