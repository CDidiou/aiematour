# La Bataille des Tours

**La Bataille des Tours** (projet `aiematour`) est un jeu de stratégie en temps réel développé en Python avec Pygame. Deux camps s'affrontent en déployant des personnages pour détruire les tours adverses.

Le joueur choisit ses unités, gère son énergie et compose avec les forces et les faiblesses de chaque personnage. Dans l'état actuel du projet, il affronte une intelligence artificielle.

Le projet évolue vers une architecture client/serveur afin de permettre des parties multijoueurs sur un réseau local (voir [État du développement](#état-du-développement)).

## Fonctionnalités

### Jeu

- Deux camps symétriques, identifiés par `Camp.A` et `Camp.B`.
- Six personnages aux caractéristiques et capacités différentes.
- Trois tours par camp.
- Gestion individuelle de l'énergie de chaque camp.
- Déplacements et combats automatiques.
- Système d'avantages et de faiblesses entre personnages.
- Intelligence artificielle qui déploie des renforts.
- Cinq niveaux de difficulté accessibles depuis le menu.
- Détection des victoires, défaites et égalités.
- Thème graphique configurable (`resources/themes/`).

### Menu d'accueil

- Choix du niveau de difficulté et lancement d'une partie (`JOUER`).
- Consultation des caractéristiques des personnages (`CARTES`).
- Réglages (`SETTINGS`) : thème, difficulté par défaut et serveur, enregistrés dans `config/config_user.yaml`.

### Architecture et simulation

- Simulation à pas fixe de **20 Hz** (`DT = 0,05 s`).
- Rendu graphique indépendant de la fréquence de simulation.
- Moteur de jeu indépendant de Pygame.
- Deux camps gérés selon les mêmes règles.
- Gestionnaire permettant d'isoler plusieurs parties.
- Générateur aléatoire initialisé avec une graine propre à chaque partie.
- Protocole réseau V1.0 : modèles de messages validés (Pydantic), sérialisation et désérialisation des états.

## Prérequis

- Python 3.11 à 3.15.
- pip.
- Pygame-ce pour le client graphique.
- Tkinter pour le menu d'accueil (généralement inclus dans les distributions Python de bureau ; sous certaines distributions Linux, il faut installer le paquet `python3-tk`).

Le projet utilise notamment :

- [Pygame-ce](https://pyga.me/) pour le jeu graphique.
- [Pydantic](https://docs.pydantic.dev/) pour la validation des données.
- [PyYAML](https://pyyaml.org/) pour les fichiers de configuration.
- [python-dotenv](https://pypi.org/project/python-dotenv/) pour le fichier `.env` facultatif.
- [websockets](https://websockets.readthedocs.io/) pour la future communication réseau.

## Installation

Cloner le dépôt :

```bash
git clone <URL_DU_DEPOT>
cd AieMaTour
```

Créer un environnement virtuel :

```bash
python -m venv .venv
```

Activer l'environnement :

**Windows (PowerShell)**

```powershell
.venv\Scripts\Activate.ps1
```

**Linux / macOS**

```bash
source .venv/bin/activate
```

Installer le projet en mode développement avec les dépendances du client :

```bash
python -m pip install --upgrade pip
python -m pip install -e ".[client]"
```

Cette installation déclare les commandes `aiematour` et `aiematour-serveur` (voir `pyproject.toml`).

Sur une machine qui n'exécute que le serveur (par exemple un Raspberry Pi), l'installation sans l'option `[client]` suffit : Pygame n'est pas nécessaire.

## Lancement du jeu

### Menu d'accueil

```bash
aiematour
```

Ou directement avec Python :

```bash
python -m aiematour
```

Le menu permet de consulter les caractéristiques des personnages, de choisir un niveau de difficulté, de modifier les réglages et de lancer une partie. La partie s'ouvre dans un processus séparé.

### Lancement direct d'une partie

Il est également possible de lancer directement le jeu sans passer par le menu :

```bash
python -m aiematour.client.jeu
```

Pour choisir une difficulté :

```bash
python -m aiematour.client.jeu --difficulty normal
```

Les niveaux proposés par le menu sont `decouverte`, `facile`, `normal`, `difficile` et `expert`. La ligne de commande accepte en plus des profils de développement (`cheat`, `duel`). Leurs paramètres sont décrits dans [`docs/engine/levels.md`](docs/engine/levels.md).

### Serveur (en développement)

```bash
aiematour-serveur
# ou
python -m aiematour.server
```

Le point d'entrée existe et accepte `--config <fichier.yaml>`, mais le démarrage du serveur n'est pas encore implémenté : la commande journalise une erreur explicite et se termine avec le code de sortie 2. Voir [État du développement](#état-du-développement).

## Règles du jeu

### Objectif

Chaque camp possède trois tours. Le but est de détruire toutes les tours adverses avant de perdre les siennes.

### Déploiement

Le joueur pilote habituellement le camp A, situé dans la moitié basse du terrain.

- Cliquer sur une carte de personnage pour le sélectionner.
- Utiliser les touches `1` à `6` pour sélectionner un personnage.
- Cliquer dans sa zone de terrain pour le déployer.
- Chaque personnage consomme une quantité d'énergie.

Le camp B est piloté par l'intelligence artificielle en mode Solo.

### Personnages

Les six personnages disponibles sont :

| Personnage | Coût en énergie |
|---|---:|
| Golem | 5 |
| Ninja | 3 |
| Archer | 3 |
| Dragon | 5 |
| Pirate | 4 |
| Mage | 4 |

Chaque personnage possède ses propres points de vie, dégâts, vitesse, portée et relations d'avantage ou de faiblesse. Le détail figure dans [`docs/engine/characters.md`](docs/engine/characters.md).

### Commandes

| Commande | Action |
|---|---|
| Clic sur une carte | Sélectionner un personnage |
| Touches `1` à `6` | Sélectionner un personnage |
| Clic dans sa zone | Déployer le personnage sélectionné |
| `P` | Afficher ou masquer les portées d'attaque |
| `Ctrl` + `P` | Mettre la partie en pause ou la relancer (mode triche uniquement) |
| `Espace` | Relancer une partie lorsqu'elle est terminée |
| `Échap` | Quitter la partie |

Pour les règles détaillées, consulter [`docs/engine/rules.md`](docs/engine/rules.md).

## Configuration

Les fichiers de configuration sont regroupés dans `config/`.

| Fichier | Rôle |
|---|---|
| `config_app.yaml` | Configuration générale : application, journaux, dossier de ressources, fenêtre |
| `config_user.yaml` | Préférences de l'utilisateur (thème, difficulté par défaut…). Créé automatiquement s'il est absent, et modifié par la fenêtre `SETTINGS` du menu |
| `.env` (facultatif, à la racine) | Variables d'environnement locales, lues par `python-dotenv` |

`config_user.yaml` est fusionné avec `config_app.yaml` : les valeurs de l'utilisateur l'emportent. Le chargement est assuré par le module `aiematour.config`.

Le mode triche du solo local s'active avec `game.cheat: true` dans `config_user.yaml`, ou avec la variable d'environnement `AIEMATOUR_CHEAT=1` (par exemple dans `.env`), qui l'emporte sur le YAML. Ce n'est pas un secret : il ne sert qu'en solo. En réseau, seul le serveur décidera. L'ancienne variable `CHEAT_KEY` est ignorée.

Exemple de `config_user.yaml` :

```yaml
display:
  theme: classic
```

Les journaux se règlent dans la section `logging` de `config_app.yaml` (`level`, `format`, `output: console | file`).

Les ressources se trouvent dans `resources/` : images, polices, sons et thèmes (`resources/themes/classic.toml`). La structure d'un thème est décrite dans [`docs/resources/architecture.md`](docs/resources/architecture.md).

Les fichiers `client.yaml` et `config_server.yaml`, prévus par l'architecture cible pour l'adresse du serveur et ses limites, n'existent pas encore : ils accompagneront le serveur réseau.

## Architecture du projet

```text
AieMaTour/
├── config/
│   ├── config_app.yaml
│   └── config_user.yaml
│
├── docs/
│   ├── architecture/      # architecture du jeu, du moteur, client/serveur
│   ├── client/            # affichage, interface, Tkinter
│   ├── evolutions/        # pistes futures (serveurs, Android)
│   ├── moteur_jeu/        # règles, personnages, niveaux, IA
│   ├── protocole/         # protocole réseau V1.0
│   ├── resources/         # ressources et thèmes
│   ├── serveur/           # serveur, parties, salons, boucle de simulation
│   └── tests/             # stratégie et organisation des tests
│
├── resources/
│   ├── images/
│   ├── polices/
│   ├── sounds/
│   └── themes/
│
├── src/
│   └── aiematour/
│       ├── client/        # menu, rendu Pygame, contrôles
│       ├── commun/        # camps, personnages, terrain, temps, messages, protocole
│       ├── config/        # chargement et validation de la configuration
│       ├── resources/     # thèmes, chargement et gestion des ressources
│       └── server/        # parties, IA, boucle, sérialisation, connexions
│           └── moteur/    # règles et simulation
│
├── tests/
│   ├── client/
│   ├── commun/
│   ├── config/
│   ├── resources/
│   └── server/
│
└── pyproject.toml
```

### `client`

Contient l'interface graphique, le menu d'accueil (Tkinter), les contrôles du joueur et le rendu Pygame.

### `commun`

Contient les éléments partagés entre le client et le serveur : camps, personnages, terrain, gestion du temps de simulation, modèles de messages (`messages.py`) et encodage du protocole (`protocole.py`).

### `config`

Charge, fusionne et valide les fichiers de configuration, et initialise les journaux.

### `resources`

Charge les thèmes TOML, vérifie les chemins de ressources et fournit images, polices et sons aux interfaces Pygame et Tkinter.

### `server`

Contient le moteur de jeu (`moteur/`), l'intelligence artificielle, le gestionnaire de parties, la boucle de simulation, la gestion des connexions, la sérialisation et la désérialisation des messages.

Le moteur est indépendant de l'affichage graphique et fait évoluer une partie par pas fixes.

## État du développement

Le projet est en cours de migration vers une architecture client/serveur.

| Fonctionnalité | État |
|---|---|
| Jeu Solo contre l'IA | Disponible |
| Deux camps symétriques | Implémenté |
| Simulation à pas fixe de 20 Hz | Implémentée |
| Gestion de plusieurs parties côté moteur | Implémentée |
| Modèles de messages du protocole V1.0 | Implémentés |
| Sérialisation et désérialisation | Implémentées |
| Gestion des connexions et numéros de séquence | Implémentée (sans transport) |
| Point d'entrée `aiematour-serveur` | Présent, démarrage non implémenté |
| Transport WebSocket | À développer |
| Gestionnaire de salons | À développer (conception rédigée) |
| Client multijoueur | À développer |
| Parties à deux joueurs sur réseau local | À développer |
| Duel hébergé par un joueur (bouton « Héberger ») | À développer |

L'architecture cible prévoit :

- Un serveur autoritatif qui valide les actions et fait évoluer les parties.
- Un client graphique qui envoie des intentions et affiche les états reçus.
- Un mode Solo autonome, sans serveur : le client appelle directement le gestionnaire de parties local.
- Un premier mode multijoueur : un duel sur le réseau local, hébergé par le PC d'un joueur. Un serveur dédié (par exemple sur Raspberry Pi) viendra ensuite, avec le même programme serveur.

Les choix architecturaux sont détaillés dans [`docs/architecture/client_server.md`](docs/architecture/client_server.md) et les étapes dans [`docs/development/roadmap.md`](docs/development/roadmap.md). L'état réel du serveur est résumé dans [`docs/server/architecture.md`](docs/server/architecture.md).

**Important :** le serveur réseau n'est pas encore opérationnel. La commande `aiematour-serveur` existe, mais `servir()` n'est pas implémentée.

## Tests

Les tests automatisés utilisent pytest.

Installer les dépendances de test :

```bash
python -m pip install pytest pytest-asyncio
```

Les outils de développement (pytest, pytest-asyncio, ruff, PyInstaller) sont aussi déclarés dans le groupe `dev` de `pyproject.toml`.

Exécuter toute la suite :

```bash
python -m pytest
```

Exécuter une catégorie de tests :

```bash
python -m pytest tests/commun
python -m pytest tests/server
python -m pytest tests/client
python -m pytest tests/resources
python -m pytest tests/config
```

Exécuter un fichier particulier :

```bash
python -m pytest tests/server/test_pas_fixe.py
```

Les tests couvrent notamment :

- Les règles et le comportement de l'intelligence artificielle.
- La simulation à pas fixe et la boucle de simulation.
- La gestion et l'isolation des parties.
- Les graines aléatoires et les identifiants des entités.
- La sérialisation et la désérialisation.
- Les connexions et les numéros de séquence.
- Les interactions du client.
- Les thèmes, les chemins et le chargement des ressources.
- La configuration et le point d'entrée du serveur.

Certains tests de ressources s'appuient sur Tkinter : ils nécessitent un Python qui l'inclut.

Consulter [`docs/tests/engine_tests.md`](docs/tests/engine_tests.md) et [`docs/tests/strategy.md`](docs/tests/strategy.md) pour davantage de détails.

## Documentation

Tous les documents se trouvent dans `docs/`, classés par thème.

### Architecture

| Document | Contenu |
|---|---|
| [`architecture/client_server.md`](docs/architecture/client_server.md) | Architecture cible et décisions validées |
| [`architecture/overview.md`](docs/architecture/overview.md) | Organisation générale du code |
| [`architecture/engine.md`](docs/architecture/engine.md) | Conception du moteur de simulation |

### Règles et moteur de jeu

| Document | Contenu |
|---|---|
| [`engine/rules.md`](docs/engine/rules.md) | Règles détaillées du jeu |
| [`engine/characters.md`](docs/engine/characters.md) | Caractéristiques des personnages |
| [`engine/levels.md`](docs/engine/levels.md) | Paramètres et difficultés |
| [`engine/ai.md`](docs/engine/ai.md) | Fonctionnement de l'intelligence artificielle |

### Serveur

| Document | Contenu |
|---|---|
| [`server/architecture.md`](docs/server/architecture.md) | Vue d'ensemble et état d'implémentation du serveur |
| [`server/game_manager.md`](docs/server/game_manager.md) | Gestion des parties |
| [`server/lobby_manager.md`](docs/server/lobby_manager.md) | Conception des salons (non implémentés) |
| [`server/simulation_loop.md`](docs/server/simulation_loop.md) | Boucle de simulation à pas fixe |
| [`protocol/decisions.md`](docs/protocol/decisions.md) | Décisions de conception du serveur |
| [`server/mise_en_place_serveur.md`](docs/server/mise_en_place_serveur.md) | Mise en place du serveur (ancienne « étape 4 », étapes 1 à 3 du todo) |

### Protocole

| Document | Contenu |
|---|---|
| [`protocol/specification.md`](docs/protocol/specification.md) | Spécification des échanges |
| [`protocol/implementation.md`](docs/protocol/implementation.md) | Modèles de messages et état d'implémentation |
| [`archive/protocol_decisions_v1.0.md`](docs/archive/protocol_decisions_v1.0.md) | Décisions du protocole V1.0 |
| [`protocol/websocket_asyncio.md`](docs/protocol/websocket_asyncio.md) | Thread de simulation et boucle `asyncio` |

### Client et ressources

| Document | Contenu |
|---|---|
| [`client/display.md`](docs/client/display.md) | Affichage et interface graphique |
| [`client/note_ui.md`](docs/client/note_ui.md) | Notes sur le thème et l'interface |
| [`archive/tkinter.md`](docs/archive/tkinter.md) | Différences entre `tk` et `ttk` |
| [`resources/architecture.md`](docs/resources/architecture.md) | Architecture des ressources et des thèmes |
| [`resources/resource_suivi.md`](docs/resources/resource_suivi.md) | Suivi de la gestion des ressources |
| [`archive/resources_step2.md`](docs/archive/resources_step2.md) | Étape 2 : gestionnaire central des ressources |

### Tests et évolutions

| Document | Contenu |
|---|---|
| [`tests/engine_tests.md`](docs/tests/engine_tests.md) | Tests unitaires de l'IA et du moteur |
| [`tests/strategy.md`](docs/tests/strategy.md) | Stratégie globale de test |
| [`evolution/server_evolution.md`](docs/evolution/server_evolution.md) | Architecture des serveurs : évolutions possibles |
| [`evolution/android_deployment.md`](docs/evolution/android_deployment.md) | Feuille de route : déploiement sur Android |

## Technologies

- **Python** : langage principal.
- **Pygame-ce** : interface graphique et rendu.
- **Tkinter** : menu d'accueil.
- **Pydantic** : validation des modèles de données.
- **PyYAML** et **TOML** : configuration et thèmes.
- **pytest** : tests automatisés.
- **ruff** : analyse statique du code.
- **asyncio / websockets** : future couche de communication réseau.

---

*Projet en développement — La Bataille des Tours.*
