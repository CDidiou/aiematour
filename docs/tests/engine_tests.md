# Tests unitaires — IA et moteur

## 1. Objectif

Cette suite vérifie la première extraction de l'intelligence artificielle vers
`src/aiematour/ai.py` et son intégration dans `src/aiematour/regles.py`.

Elle vise à garantir que :

- l'IA décide des apparitions sans créer elle-même de soldats ;
- le moteur exécute les décisions de l'IA ;
- les temporisations sont propres à chaque partie ;
- les paramètres des profils de difficulté continuent d'être appliqués ;
- l'extraction conserve le comportement historique des apparitions.

Les tests ne lancent aucune fenêtre Pygame ou Tkinter.

## 2. Prérequis et exécution

Les dépendances de développement du projet déclarent déjà `pytest` dans
`pyproject.toml`.

Depuis la racine du dépôt, installer les dépendances du projet et le groupe
de développement avec l'outil de gestion utilisé pour ce dépôt, puis exécuter :

```bash
uv sync --group dev
uv run pytest -q
```

Pour lancer un seul fichier :

```bash
uv run pytest -q tests/server/test_ai.py
uv run pytest -q tests/server/test_regles_ai.py
```

Pour obtenir le détail de chaque test :

```bash
uv run pytest -v
```

Si le projet est installé dans un environnement virtuel autrement qu'avec
`uv`, la commande équivalente est :

```bash
python -m pytest -q
```

Le paquet `aiematour` doit alors être installé dans cet environnement
(par exemple avec `python -m pip install -e ".[dev]"` si la configuration
de packaging utilisée prend en charge cet extra ; sinon installer le projet
et `pytest` séparément).

### 2.1. État de référence (étape 0)

Résultat attendu de `python -m pytest -q` à la fin de la phase 1 :

| Élément | Valeur attendue |
|---|---|
| Tests réussis | 643 avec Pygame et les dépendances de développement (616 à la fin de la phase 1, plus 27 ajoutés en phase 2) |
| Tests ignorés | 0 ; sans Pygame, `tests/client/test_jeu.py` est ignoré (`importorskip`) et le total baisse d'autant |
| Échecs | 0 |
| Avertissements | 0 avec les dépendances de développement complètes |

Un test qui lève une exception dans un thread échoue désormais : `pyproject.toml`
transforme `PytestUnhandledThreadExceptionWarning` en erreur. Les tests qui
lancent des threads doivent en outre collecter les exceptions et les asserter
vides (voir `test_simulation_et_poses_concurrentes_gardent_une_energie_coherente`),
car un thread qui plante avant la fin de la boucle ne vérifie plus rien.

## 3. Organisation des tests

| Fichier | Périmètre |
|---|---|
| `tests/conftest.py` | Fixture de construction de règles personnalisées |
| `tests/test_ai.py` | Tests unitaires de `IntelligenceArtificielle` |
| `tests/test_regles_ai.py` | Tests d'intégration entre `Partie`, `Soldat` et l'IA |

## 4. Tests de `ai.py`

### 4.1. Temporisation avant apparition

`test_aucune_apparition_avant_le_delai` vérifie qu'aucune décision n'est
produite tant que le délai configuré n'est pas écoulé.

### 4.2. Déclenchement à échéance

`test_apparition_lorsque_le_delai_est_atteint` vérifie qu'une vague est
produite lorsque le compteur atteint zéro et que le délai est réinitialisé.

### 4.3. Nombre d'ennemis

`test_nombre_ennemis_respecte_la_regle` vérifie que le nombre de décisions
correspond à `Regles.nombre_ennemis`.

### 4.4. Bornes de position

`test_positions_respectent_les_bornes` vérifie que l'IA demande une position
comprise entre `position_ennemi_min` et `position_ennemi_max` et utilise
`position_ennemi_y` pour l'ordonnée.

Le générateur de test contrôle la valeur retournée et mémorise les bornes
passées à `randint`.

### 4.5. Choix du personnage

`test_personnage_choisi_appartient_aux_personnages_disponibles` vérifie que
le personnage choisi appartient à `PERSONNAGES`.

### 4.6. Isolation des instances

`test_deux_ia_possedent_des_temporisations_independantes` vérifie que deux
instances possèdent des compteurs distincts : faire avancer l'une ne modifie
pas l'autre.

### 4.7. Reproductibilité aléatoire

`test_generateur_aleatoire_rend_les_decisions_reproductibles` injecte deux
générateurs `random.Random` initialisés avec la même graine. Les décisions
obtenues doivent être identiques.

Cette injection est destinée aux tests et à la reproductibilité ; en
fonctionnement normal, l'IA utilise le générateur du module `random`.

### 4.8. Grand pas de simulation (`dt`)

`test_un_dt_superieur_a_plusieurs_delais_ne_produit_qu_une_vague` documente
un comportement historique à connaître : un appel à
`decider_apparitions(dt)` ne produit au maximum qu'une vague, même si `dt`
dépasse plusieurs périodes.

Le compteur peut rester négatif. Un appel ultérieur, même avec `dt=0`,
déclenche alors une autre vague. Ce test protège le comportement extrait ;
il ne signifie pas nécessairement que cette politique est idéale pour une
future boucle serveur.

## 5. Tests de l'intégration dans `regles.py`

### 5.1. Exécution des décisions

`test_partie_cree_les_soldats_decides_par_l_ia` remplace l'IA par un faux
collaborateur contrôlé. Les méthodes de déplacement et de tir sont neutralisées
pour ce test afin d'observer les coordonnées immédiatement après la création.
Il vérifie que `Partie.avancer()` lui transmet `dt`, crée les soldats
correspondants et les ajoute au camp ennemi aux coordonnées décidées.

Ce test vérifie la frontière de responsabilité : l'IA fournit des décisions,
`Partie` crée les objets `Soldat`.

### 5.2. Multiplicateurs des profils

`test_multiplicateurs_ennemis_appliques_aux_soldats` est exécuté pour chacun
des six profils présents dans `NIVEAUX` : Découverte, Facile, Normal,
Difficile, Expert et Cheat.

Il vérifie que les points de vie et l'attaque d'un soldat ennemi sont calculés
à partir des caractéristiques du personnage et des multiplicateurs du profil.

### 5.3. Une IA par partie

`test_chaque_partie_possede_sa_propre_ia` vérifie que deux objets `Partie`
ne partagent pas la même instance d'IA, tout en utilisant les règles qui leur
ont été fournies.

### 5.4. Arrêt après victoire

`test_partie_terminee_ne_fait_plus_avancer_l_ia` vérifie que
`Partie.avancer()` ne sollicite plus la simulation lorsque `victoire` vaut
`True`, et que le compteur de l'IA reste inchangé.

### 5.5. Profil Normal

`test_regles_normal_conserve_les_valeurs_par_defaut` vérifie que le profil
Normal correspond aux valeurs par défaut de la dataclass `Regles`.

## 6. Pourquoi injecter un générateur aléatoire ?

Les décisions de l'IA reposent sur des choix aléatoires de personnages et
de positions. Un test qui dépend du hasard global peut être instable ou
difficile à diagnostiquer.

L'argument `rng` du constructeur de `IntelligenceArtificielle` permet
d'injecter :

- un générateur `random.Random(seed)` pour reproduire une séquence ;
- un faux générateur déterministe pour vérifier précisément les appels et
  leurs bornes.

Cela évite de modifier l'état aléatoire global du processus de test.

## 7. Périmètre et limites

Cette première suite couvre l'extraction de l'apparition des ennemis et son
raccordement au moteur. Elle ne constitue pas une validation complète du jeu.

Elle ne teste pas encore :

- les déplacements et les collisions des soldats ;
- les dégâts des combats et les relations force/faiblesse ;
- les tirs et la destruction des tours ;
- la consommation et la régénération de l'énergie ;
- le placement des personnages par le joueur ;
- la sérialisation JSON destinée au serveur WebSocket ;
- la concurrence ou l'isolation de plusieurs parties dans un serveur.

Ces sujets pourront être couverts par des suites complémentaires, sans
mélanger leurs objectifs avec les tests de la première extraction.

## 8. Convention pour les évolutions futures

Pour chaque évolution du moteur :

1. ajouter un test qui décrit le comportement attendu ;
2. utiliser des règles personnalisées plutôt que modifier les profils globaux ;
3. injecter un générateur aléatoire déterministe lorsque le hasard intervient ;
4. vérifier séparément la décision de l'IA et son exécution par le moteur ;
5. lancer l'ensemble de la suite avec `pytest` avant de valider la modification.

Les tests doivent protéger les règles existantes. Un changement volontaire
d'équilibrage ou de comportement doit modifier explicitement les tests et
cette documentation.
