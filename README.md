# La Bataille des Tours

**La Bataille des Tours** (projet `aiematour`) est un jeu de stratégie en temps réel. Deux camps s'affrontent en déployant des personnages pour détruire les tours adverses.

Le joueur choisit ses unités, gère son énergie et compose avec les forces et les faiblesses de chaque personnage, seul contre l'intelligence artificielle ou à deux, sur un réseau local ou par Internet.

Ce dépôt contient le **serveur** (Python). Le client de jeu est développé avec Godot, pour PC et Android, dans un dépôt séparé (voir [État du développement](#état-du-développement)).

## Fonctionnalités

### Jeu

- Deux camps symétriques, identifiés par `Camp.A` et `Camp.B`.
- Six personnages aux caractéristiques et capacités différentes.
- Trois tours par camp.
- Gestion individuelle de l'énergie de chaque camp.
- Déplacements et combats automatiques.
- Système d'avantages et de faiblesses entre personnages.
- Intelligence artificielle qui déploie des renforts.
- Cinq niveaux de difficulté en solo.
- Détection des victoires, défaites et égalités.

### Architecture et simulation

- Simulation à pas fixe de **20 Hz** (`DT = 0,05 s`).
- Serveur autoritaire : les clients transmettent des commandes et affichent l'état reçu.
- Moteur de jeu indépendant de toute interface graphique.
- Deux camps gérés selon les mêmes règles.
- Gestionnaire permettant d'isoler plusieurs parties.
- Générateur aléatoire initialisé avec une graine propre à chaque partie.
- Protocole réseau 2.0 : modèles de messages validés (Pydantic), contrat publié dans `contracts/`.

## Prérequis

- Python 3.11 à 3.15.
- pip.

Le projet utilise notamment :

- [Pydantic](https://docs.pydantic.dev/) pour la validation des données.
- [PyYAML](https://pyyaml.org/) pour les fichiers de configuration.
- [websockets](https://websockets.readthedocs.io/) pour la communication réseau.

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

Installer le projet en mode développement :

```bash
python -m pip install --upgrade pip
python -m pip install -e .
```

Cette installation déclare la commande `aiematour-serveur` (voir `pyproject.toml`).

## Lancement du serveur

```bash
aiematour-serveur
# ou
python -m aiematour.server --config config/serveur.yaml
```

Le serveur écoute en WebSocket (par défaut sur `0.0.0.0:8765`, réglable dans `config/serveur.yaml`). Il sert le solo contre l'IA et le duel, et peut héberger plusieurs salons : identification, salons, démarrage de la partie quand les joueurs sont prêts, simulation à 20 Hz, snapshots, actions, abandon et reprise après une coupure (60 s).

Les options `--host` et `--port` remplacent `network.address` et `network.port` du fichier. Si le fichier par défaut `config/serveur.yaml` est absent, les valeurs par défaut s'appliquent avec un avertissement. Si un fichier demandé avec `--config` est introuvable, ou si la configuration est invalide, la commande journalise l'erreur et se termine avec le code de sortie 2.

Pour jouer, il faut aussi le serveur de joueurs ([AieMaTour-Players](https://github.com/CDidiou/AieMaTour-Players)) : copier sa clé publique dans `config/cles/`, le lancer, puis saisir son adresse dans le client Godot (`127.0.0.1` sur le même PC). Le parcours est décrit dans [`docs/client/interaction.md`](docs/client/interaction.md).

Pour jouer par Internet, placer le serveur derrière un proxy inverse (`deploy/Caddyfile`) et définir un code d'accès : voir [`docs/deployment/deployment.md`](docs/deployment/deployment.md).

## Règles du jeu

### Objectif

Chaque camp possède trois tours. Le but est de détruire toutes les tours adverses avant de perdre les siennes.

### Déploiement

Le joueur sélectionne une carte de personnage puis touche ou clique sa zone de terrain pour le déployer. Chaque personnage consomme une quantité d'énergie.

En solo, le camp B est piloté par l'intelligence artificielle.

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

Chaque personnage possède ses propres points de vie, dégâts, vitesse, portée et relations d'avantage ou de faiblesse. Le détail figure dans [`docs/game/balance.md`](docs/game/balance.md).

Pour les règles détaillées, consulter [`docs/game/rules.md`](docs/game/rules.md).

## Configuration

La configuration du serveur est dans `config/serveur.yaml` : adresse et port d'écoute, salons, délais de reprise, arrêt automatique, journal (section `logging` : niveau, format, console ou fichier) et autorisation du mode triche du solo (`features.cheat_mode`).

## Architecture du projet

```text
AieMaTour/
├── config/
│   └── serveur.yaml
├── contracts/             # schémas, constantes et exemples pour les clients
├── docs/
├── src/
│   └── aiematour/
│       ├── common/        # camps, personnages, terrain, temps, messages, protocole
│       └── server/        # parties, IA, boucle, sérialisation, connexions
│           └── engine/    # règles et simulation
├── tests/
│   ├── architecture/
│   ├── integration/
│   ├── support/
│   └── unit/
└── pyproject.toml
```

### `common`

Contient les éléments partagés et la source du contrat publié : camps, personnages, terrain, temps de simulation, modèles de messages (`messages.py`) et encodage du protocole (`protocol.py`).

### `server`

Contient le moteur de jeu (`engine/`), l'intelligence artificielle, le gestionnaire de parties, la boucle de simulation, la gestion des connexions, la sérialisation et la désérialisation des messages.

Le moteur est indépendant de l'affichage et du réseau et fait évoluer une partie par pas fixes.

## État du développement

L’état constaté, les validations réalisées et les points restant à traiter sont centralisés dans [la page d’état du projet](docs/development/status.md). La [feuille de route](docs/development/roadmap.md) décrit les objectifs et critères de sortie ; l’[architecture cible](docs/architecture/target.md) présente les responsabilités visées.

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
python -m pytest tests/unit
python -m pytest tests/integration
python -m pytest tests/architecture
```

Exécuter un fichier particulier :

```bash
python -m pytest tests/unit/server/engine/test_fixed_step.py
```

Les tests couvrent notamment :

- Les règles et le comportement de l'intelligence artificielle.
- La simulation à pas fixe et la boucle de simulation.
- La gestion et l'isolation des parties.
- Les graines aléatoires et les identifiants des entités.
- La sérialisation, la désérialisation et le contrat publié.
- Les salons, le démarrage de partie, les échanges de jeu, la déconnexion et la reprise (vrais sockets locaux).
- Des parties complètes contre un vrai serveur, avec un client de test minimal.
- La configuration et le point d'entrée du serveur.

Consulter [`docs/testing/testing.md`](docs/testing/testing.md) et [`docs/testing/test_catalog.md`](docs/testing/test_catalog.md) pour davantage de détails.

## Documentation

La documentation de référence se trouve dans `docs/`. Commencer par [l’index documentaire](docs/README.md). Les principaux points d’entrée sont :

- [Vision du produit](docs/project/vision.md) ;
- [Architecture actuelle](docs/architecture/current.md) et [architecture cible](docs/architecture/target.md) ;
- [Règles du jeu](docs/game/rules.md), [équilibrage](docs/game/balance.md) et [IA](docs/game/ai.md) ;
- [Architecture réseau](docs/network/architecture.md) et [protocole](docs/network/protocol.md) ;
- [Stratégie de test](docs/testing/testing.md) ;
- [Construction et déploiement](docs/deployment/deployment.md).

## Technologies

- **Python** : langage du serveur.
- **Godot / GDScript** : client de jeu (dépôt séparé).
- **Pydantic** : validation des modèles de données.
- **PyYAML** : configuration.
- **pytest** : tests automatisés.
- **ruff** : analyse statique du code.
- **asyncio / websockets** : couche de communication réseau.

---

*Projet en développement — La Bataille des Tours.*
