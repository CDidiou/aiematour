# Tests unitaires — IA et moteur

- **Statut :** Référence (commandes, état de référence et tests de l'IA)
- **Domaine :** Tests
- **Dernière vérification :** 2026-12-13
- **Documents associés :** `tests/strategy.md` (inventaire complet de la suite), `engine/ai.md`, `server/game_manager.md`

## 1. Objectif

Cette suite vérifie la première extraction de l'intelligence artificielle vers
`src/aiematour/server/ai.py` et son intégration dans `src/aiematour/server/moteur/regles.py`.

Elle vise à garantir que :

- l'IA décide des apparitions sans créer elle-même de soldats ;
- le moteur exécute les décisions de l'IA ;
- les temporisations sont propres à chaque partie ;
- les paramètres des profils de difficulté continuent d'être appliqués ;
- l'extraction conserve le comportement historique des apparitions.

Les tests ne lancent aucune fenêtre Pygame ou Tkinter (les tests client fixent `SDL_VIDEODRIVER=dummy` et `SDL_AUDIODRIVER=dummy`).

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
uv run pytest -q tests/server/engine/test_ai.py
uv run pytest -q tests/server/engine/test_ai_rules.py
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

### 2.1. État de référence

Résultat attendu de `python -m pytest -q` sur la branche principale :

| Élément | Valeur attendue |
|---|---|
| Tests réussis | tous ; 636 relevés le 2026-12-11 sur le poste de développement (le total varie avec les dépendances installées) |
| Tests ignorés | 0 ; sans Pygame, `tests/client/test_game.py` est ignoré (`importorskip`) |
| Échecs | 0 |
| Avertissements | 0 avec les dépendances de développement complètes |

Les tests de configuration sont isolés de l'environnement du développeur : une fixture `isoler_environnement` (autouse, dans `tests/config/test_app_config.py`) neutralise `load_dotenv` et les variables `AIEMATOUR_CHEAT` et `CHEAT_KEY`, afin qu'un fichier `.env` local ne fasse pas échouer la suite.

Vérifications statiques complémentaires : `mypy` (0 erreur attendue ; si les imports ne se résolvent pas, `MYPYPATH=src mypy --explicit-package-bases src`) et `ruff check` (des alertes préexistantes subsistent, voir `development/status.md`).

Un test qui lève une exception dans un thread échoue désormais : `pyproject.toml`
transforme `PytestUnhandledThreadExceptionWarning` en erreur. Les tests qui
lancent des threads doivent en outre collecter les exceptions et les asserter
vides (voir `test_simulation_et_poses_concurrentes_gardent_une_energie_coherente`),
car un thread qui plante avant la fin de la boucle ne vérifie plus rien.

## 3. Organisation des tests

| Fichier | Périmètre |
|---|---|
| `tests/conftest.py` | Fixtures partagées (`regles_factory`, `avancer_secondes`) |
| `tests/server/engine/test_ai.py` | Tests unitaires de `IntelligenceArtificielle` |
| `tests/server/engine/test_ai_rules.py` | Intégration entre `Partie`, `Soldat` et l'IA |

Les autres fichiers de `tests/` (moteur, gestionnaire de parties, boucle, sérialiseur, client, configuration, ressources) sont inventoriés dans `tests/strategy.md`.

## 4. Tests de `ai.py`

### 4.1. Temporisation avant apparition

`test_aucune_apparition_avant_le_delai` vérifie qu'aucune décision n'est
produite tant que le délai configuré n'est pas écoulé.

### 4.2. Déclenchement à échéance

`test_apparition_lorsque_le_delai_est_atteint` vérifie qu'une vague est
produite lorsque le compteur atteint zéro et que le délai est réinitialisé.

### 4.3. Nombre d'ennemis

`test_nombre_ennemis_respecte_la_regle` vérifie que le nombre de décisions
correspond à `ParametresIA.nombre_par_vague`, fourni à l’IA via
`Regles.ia`. Le paramètre appartient à `ParametresIA`, pas à `Regles`.

### 4.4. Bornes de position

`test_positions_respectent_les_bornes` vérifie que l'IA tire l'abscisse entre
`ParametresIA.x_min` et `ParametresIA.x_max`. L'ordonnée est calculée à partir
de `ParametresIA.distance_fond` et du camp par `y_depuis_le_fond()`.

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
`IntelligenceArtificielle.decider(dt, energie, cout_de)` ne produit au maximum qu'une vague, même si `dt`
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
des sept profils présents dans `NIVEAUX` : `decouverte` (Découverte),
`facile` (Facile), `normal` (Normal), `difficile` (Difficile), `expert`
(Expert), `cheat` (Cheat) et `duel` (Duel).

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

Les autres sujets (déplacements et collisions, combats, énergie, placement, sérialisation, gestionnaire de parties, boucle à pas fixe) sont couverts par d'autres fichiers décrits dans `tests/strategy.md`, qui signale aussi les manques (tests de contrat du protocole, gestionnaire de ressources, gestionnaire de salons).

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
