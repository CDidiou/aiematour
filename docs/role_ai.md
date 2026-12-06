# Rôle de `ai.py` — Intelligence artificielle de La Bataille des Tours

## 1. Objectif

Le module `ai.py` regroupe les décisions prises automatiquement par l'adversaire contrôlé par l'ordinateur.

Il représente le **cerveau de l'adversaire** : il décide notamment quand envoyer des renforts, quels personnages choisir et, si le comportement évolue, quelles actions stratégiques entreprendre.

`ai.py` ne doit pas devenir un second moteur de jeu. Il prend des décisions et demande au moteur de les appliquer.

## 2. Responsabilités de `ai.py`

Le module est responsable des décisions propres à l'adversaire informatique :

- gérer le délai entre deux vagues ou apparitions d'ennemis ;
- déterminer le moment où l'adversaire doit envoyer des renforts ;
- choisir le ou les personnages à envoyer ;
- choisir leurs positions d'apparition dans les limites autorisées ;
- appliquer, dans ses décisions, les paramètres prévus par le niveau de difficulté ;
- à terme, accueillir des stratégies plus élaborées sans déplacer les règles générales du jeu.

### Comportement actuellement présent dans `Partie.avancer()`

Dans la version actuelle de `regles.py`, la partie automatique propre à l'adversaire est limitée à l'apparition des ennemis :

1. `Partie.attente_ennemi` est décrémenté de `dt` ;
2. lorsque le délai atteint zéro, il est réinitialisé avec `regles.pause_ennemi` ;
3. `regles.nombre_ennemis` soldats sont créés ;
4. chaque soldat reçoit un personnage choisi aléatoirement dans `PERSONNAGES` et une position horizontale aléatoire entre `position_ennemi_min` et `position_ennemi_max` ;
5. sa coordonnée verticale est `position_ennemi_y`.

Cette logique d'apparition est la première logique à extraire vers `ai.py`.

## 3. Ce qui ne relève pas de `ai.py`

Les règles communes aux unités et au monde restent dans le moteur de jeu, notamment dans `regles.py` :

- déplacer les soldats ;
- rechercher les cibles et appliquer le comportement automatique commun des soldats ;
- calculer les portées et les distances ;
- gérer les attaques, les dégâts et les avantages/faiblesses entre personnages ;
- gérer les tirs des tours ;
- régénérer et dépenser l'énergie ;
- supprimer les unités détruites ;
- déterminer la fin de la partie (victoire ou défaite).

Dans le code actuel, la méthode `Partie._agir()` applique le même comportement de déplacement et d'attaque aux soldats des deux camps. Ce comportement reste donc une règle de simulation commune : il ne doit pas être déplacé dans `ai.py` simplement parce qu'il est automatique.

De même, `Partie._tirer()` décrit le fonctionnement des tours, pas une décision stratégique de l'IA.

## 4. Répartition des rôles entre les modules

| Module / classe | Rôle |
|---|---|
| `regles.py` — `Regles` | Paramètres d'une partie et profils de difficulté |
| `regles.py` — `Partie` | État de la partie et orchestration de la simulation |
| `regles.py` — `Soldat` et `Tour` | État et comportements élémentaires des unités et des tours |
| `ai.py` | Décisions de l'adversaire informatique |
| `personnages.py` | Caractéristiques de base des six personnages |

Les paramètres de difficulté restent définis dans `Regles` et dans les profils `NIVEAUX`. `ai.py` les consulte ; il ne redéfinit pas les profils de difficulté.

## 5. Relation entre l'IA et le moteur

Le principe à respecter est le suivant :

- `ai.py` **décide** qu'un ennemi doit apparaître, et choisit son personnage et sa position ;
- le moteur **valide et exécute** cette décision en créant le soldat et en l'ajoutant à la partie.

L'IA ne doit pas modifier directement les règles de déplacement, de combat ou de dégâts. Elle doit passer par des opérations du moteur clairement définies.

Cette séparation permettra de remplacer plus tard l'adversaire informatique par un joueur humain, sans devoir réécrire les règles communes du jeu.

## 6. Interface envisagée

L'interface exacte sera définie pendant l'extraction. Le principe visé est qu'une instance d'IA soit associée à une partie et puisse recevoir le temps écoulé ainsi que les informations nécessaires pour prendre ses décisions.

À titre de direction — et non comme API déjà implémentée — on peut viser une interface de ce type :

```python
class IntelligenceArtificielle:
    def __init__(self, regles):
        ...

    def avancer(self, dt, partie):
        """Prend les décisions de l'adversaire pour cette étape de simulation."""
        ...
```

Le moteur reste responsable de l'application effective des décisions. Il faudra éviter que l'IA dépende de Pygame ou de l'interface graphique.

## 7. Principes de conception

`ai.py` doit respecter les principes suivants :

1. **Indépendance graphique** : aucune dépendance à Pygame, Tkinter ou au navigateur.
2. **Séparation décision/exécution** : l'IA choisit les actions ; le moteur les applique.
3. **Dépendance aux règles configurées** : les décisions utilisent les paramètres de la partie, notamment ceux de difficulté.
4. **État propre à chaque partie** : les temporisations et éventuelles données stratégiques appartiennent à l'instance d'IA de cette partie, pas à des variables globales partagées.
5. **Comportement testable** : les décisions doivent pouvoir être testées sans lancer l'interface graphique.
6. **Évolution progressive** : commencer par reproduire le comportement actuel d'apparition aléatoire avant d'ajouter de nouvelles stratégies.

## 8. Périmètre de la première extraction

La première extraction de code vers `ai.py` doit se limiter au comportement d'apparition automatique des ennemis actuellement situé dans `Partie.avancer()` : temporisation, nombre d'ennemis, choix aléatoire du personnage et position d'apparition.

Le résultat attendu est un comportement identique à la version actuelle, à difficulté égale. Les déplacements, combats, tirs des tours, économie et conditions de fin de partie restent dans le moteur.

Lorsque la partie quitte l'état `"en_cours"` (`"victoire"` ou `"defaite"`), `Partie.avancer()` s'arrête immédiatement et n'appelle plus l'IA. L'adversaire informatique ne prend donc aucune décision une fois la partie terminée.

Aucune amélioration stratégique ni modification de l'équilibrage ne doit être introduite pendant cette étape. Ces évolutions pourront faire l'objet de travaux ultérieurs, séparés de cette extraction structurelle.
