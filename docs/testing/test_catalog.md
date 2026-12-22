# Catalogue des tests

Ce catalogue décrit la suite de tests après migration vers le classement cible **Option C**. Il sert à retrouver les tests et à comprendre leur niveau dominant ; il ne remplace ni les tests ni la stratégie décrite dans [`testing.md`](testing.md).

## État de l'inventaire

> Les chiffres de ce tableau décrivent l'inventaire du 19 décembre 2026, avant les ajouts du durcissement de l'étape 3 (3 fichiers de tests et 2 fichiers de support, listés plus bas). Ils n'ont pas été recalculés.

Inventaire statique réalisé à partir de l'archive AieMaTour fournie le 19 décembre 2026.

| Indicateur | Valeur |
|---|---:|
| Fichiers `test_*.py` | 59 |
| Lignes dans les fichiers `test_*.py` | 14 014 |
| Fonctions et méthodes nommées `test_*` | 854 |
| Fichiers auxiliaires Python sous `tests/` (hors tests et `conftest.py`) | 5 |
| `conftest.py` | 1 |
| Cas collectés par pytest (`PYTHONPATH=src python -m pytest --collect-only -q`) | 1 231 |

Les 854 fonctions/méthodes sont un décompte syntaxique ; les 1 231 cas sont le résultat de la collecte pytest et tiennent compte notamment des paramétrisations. **Aucun test n'a été exécuté dans le cadre de cette migration.**

## Règles de classement

- **`unit/`** : responsabilité isolée, avec dépendances contrôlées ; les tests de contrat simples sont rangés au niveau du composant concerné.
- **`integration/`** : collaboration entre composants, adaptateurs, processus ou transport réseau. Un vrai WebSocket ne suffit pas à qualifier un test de fonctionnel.
- **`functional/`** : parcours observable de l'application du point de vue utilisateur. Aucun fichier actuel ne répond suffisamment à ce critère ; le dossier sera créé avec les premiers vrais parcours fonctionnels, notamment duel LAN depuis l'interface.
- **`architecture/`** : contraintes structurelles et règles de dépendances entre paquets.
- **`support/`** : doubles, bancs et suites de contrat réutilisables ; ce ne sont pas des tests autonomes.

La classification est maintenant appliquée dans l'arborescence. Elle reste révisable si le rôle réel d'un fichier évolue, sans que cela justifie de réduire la couverture.

## Arborescence cible appliquée

```text
tests/
├── __init__.py
├── conftest.py
├── architecture/
├── unit/
│   ├── client/
│   ├── common/
│   ├── config/
│   ├── resources/
│   └── server/
├── integration/
│   ├── client/
│   ├── client_server/
│   └── server/
│       ├── games/
│       └── network/
└── support/
    ├── client/
    └── network/
```

`functional/` n'est pas créé vide : il sera ajouté avec les premiers tests qui valident effectivement un parcours utilisateur complet.

## Catalogue par niveau

### Architecture

| Fichier | Lignes | Fonctions | Périmètre |
|---|---:|---:|---|
| `architecture/test_dependencies.py` | 198 | 8 | Frontières d'import entre client, serveur, moteur, réseau, interface et paquets neutres. |

### Tests unitaires

#### Client

| Fichier | Lignes | Fonctions | Périmètre |
|---|---:|---:|---|
| `unit/client/test_buffer.py` | 222 | 17 | Snapshots, interpolation, retard, gigue, trous et bornes mémoire. |
| `unit/client/test_effets.py` | 81 | 8 | Effets d'emoji : âge, progression, expiration, coexistence et colonnes. |
| `unit/client/test_emoji.py` | 102 | 6 | Rendu des emoji : repli ASCII quand le glyphe manque, cache et réduction. |
| `unit/client/test_duel_parameters.py` | 82 | 6 | Validation des paramètres de connexion, pseudo, adresse et port. |
| `unit/client/test_player_actions.py` | 103 | 8 | Acceptation/refus métier des placements. |
| `unit/client/test_view.py` | 400 | 23 | Construction de la vue, parité local/réseau, immutabilité, camps et interpolation. |

#### Common et configuration

| Fichier | Lignes | Fonctions | Périmètre |
|---|---:|---:|---|
| `unit/common/test_contrats.py` | 275 | 27 | Contrat publié dans `contracts/` : exemples valides et invalides, schémas et constantes identiques au code. |
| `unit/common/test_messages.py` | 174 | 15 | Validation des messages et données partagées. |
| `unit/common/test_protocol.py` | 105 | 12 | Encodage/décodage et garanties du protocole. |
| `unit/common/test_timing.py` | 75 | 9 | Constantes et règles temporelles partagées. |
| `unit/config/test_app_config.py` | 50 | 3 | Chargement et validation de la configuration applicative. |
| `unit/config/test_user_config.py` | 262 | 17 | Valeurs utilisateur, défauts et validation. |

#### Ressources

| Fichier | Lignes | Fonctions | Périmètre |
|---|---:|---:|---|
| `unit/resources/test_resource_loader.py` | 307 | 18 | Chargement des ressources, erreurs et formats. |
| `unit/resources/test_resource_manager.py` | 119 | 6 | Gestion et accès aux ressources chargées. |
| `unit/resources/test_resource_paths.py` | 436 | 20 | Résolution des chemins et ressources absentes. |
| `unit/resources/test_theme.py` | 611 | 34 | Valeurs, structure et règles des thèmes. |
| `unit/resources/test_theme_loader.py` | 639 | 27 | Lecture, validation et erreurs de chargement des thèmes. |

#### Serveur et moteur

| Fichier | Lignes | Fonctions | Périmètre |
|---|---:|---:|---|
| `unit/server/engine/test_ai.py` | 203 | 12 | Décisions de l'IA. |
| `unit/server/engine/test_ai_reference.py` | 121 | 3 | Vérifications de référence du comportement de l'IA. |
| `unit/server/engine/test_ai_rules.py` | 234 | 15 | Règles et paramètres de décision de l'IA. |
| `unit/server/engine/test_entity_ids.py` | 137 | 10 | Identifiants d'entités et garanties associées. |
| `unit/server/engine/test_fixed_step.py` | 81 | 5 | Progression déterministe par pas fixes. |
| `unit/server/engine/test_game_states.py` | 173 | 10 | États et transitions du moteur. |
| `unit/server/engine/test_seed.py` | 121 | 10 | Graine aléatoire et reproductibilité. |
| `unit/server/engine/test_shots.py` | 44 | 3 | Identifiants et cycle de vie des tirs. |
| `unit/server/test_config_server.py` | 51 | 6 | Chargement et validation de la configuration serveur. |
| `unit/server/test_connection_manager.py` | 124 | 8 | Séquences, handshake et isolation des connexions. |
| `unit/server/test_lobby_manager.py` | 44 | 5 | Création, capacité, appartenance et transfert de propriété du salon. |

### Tests d'intégration

#### Client

| Fichier | Lignes | Fonctions | Périmètre |
|---|---:|---:|---|
| `integration/client/test_display.py` | 103 | 3 | Rendu d'une vue et affichage des résultats. |
| `integration/client/test_application.py` | 521 | 27 | Application Pygame : navigation, accueil, accueil des salons (créer, rejoindre), saisie solo, créer et rejoindre, cartes, réglages et écran de session sans fenêtre réelle. |
| `integration/client/test_duel_screens.py` | 258 | 14 | Écrans du duel, salon, attente, fin et interactions sans fenêtre réelle. |
| `integration/client/test_game.py` | 137 | 10 | Contrôles, événements et son de fin de partie. |
| `integration/client/test_pygame_adapter.py` | 140 | 9 | Adaptateur de ressources Pygame. |

#### Client-serveur

| Fichier | Lignes | Fonctions | Périmètre |
|---|---:|---:|---|
| `integration/client_server/test_client_duel_session.py` | 953 | 60 | Orchestration de session : créer, rejoindre (code ou liste), attente d'un serveur pas encore lancé, solo, salon, partie, retour, sortie et reprise ; dépendances simulées. |
| `integration/client_server/test_game_client.py` | 90 | 6 | Contrat de l'abstraction `PartieClient` et garanties de connexion. |
| `integration/client_server/test_lan_hardening_live.py` | 387 | 8 | Duels réels hors cas nominal (relais TCP coupable, serveur indépendant en sous-processus, serveur tué). |
| `integration/client_server/test_link.py` | 197 | 11 | Liaison réseau côté client : ordre, séquences, reprise et fermeture. |
| `integration/client_server/test_live_duel.py` | 140 | 5 | Sessions réelles sur un serveur indépendant en sous-processus : duel complet par code, plusieurs salons sur un serveur, choix dans la liste, code inconnu, serveur lancé après le client ; parcours logiciel local, pas test LAN sur deux machines. |
| `integration/client_server/test_network_game.py` | 603 | 34 | Adaptateur réseau : snapshots, actions, resynchronisation, reconnexion et fermeture. |

#### Serveur — gestion des parties

| Fichier | Lignes | Fonctions | Périmètre |
|---|---:|---:|---|
| `integration/server/games/test_deserializer.py` | 445 | 37 | Validation et conversion des données entrantes de partie. |
| `integration/server/games/test_duel_session.py` | 503 | 35 | Session de duel, participants, état, actions et cycle de vie. |
| `integration/server/games/test_game_loop.py` | 172 | 13 | Boucle de simulation et progression d'une partie. |
| `integration/server/games/test_game_manager.py` | 391 | 20 | Création, gestion et cycle de vie des parties. |
| `integration/server/games/test_game_manager_actions.py` | 396 | 25 | Programmation, application et résultats des actions via le gestionnaire. |
| `integration/server/games/test_serializer.py` | 313 | 19 | Sérialisation des données de partie et snapshots. |

#### Serveur — réseau et CLI

| Fichier | Lignes | Fonctions | Périmètre |
|---|---:|---:|---|
| `integration/server/network/test_acceptance_lan.py` | 427 | 18 | Acceptation du sous-système serveur avec WebSockets locaux et deux clients ; pas de parcours graphique ni de deux machines physiques. |
| `integration/server/network/test_client_channel.py` | 207 | 9 | Canal d'envoi, ordre, tâches de fond et fermeture. |
| `integration/server/network/test_game_exchanges.py` | 507 | 31 | Échanges en partie, snapshots, actions, déduplication et fin. |
| `integration/server/network/test_game_resume.py` | 286 | 16 | Suspension et reprise d'une partie après déconnexion. |
| `integration/server/network/test_game_start.py` | 246 | 17 | Démarrage duel/solo, état du salon et premier snapshot. |
| `integration/server/network/test_lobby_broadcast.py` | 258 | 16 | Notifications d'arrivée, prêt, départ, déconnexion et reprise. |
| `integration/server/network/test_lobby_manager_start.py` | 202 | 16 | Conditions de démarrage, liaison salon-partie et libération du salon. |
| `integration/server/network/test_message_handling.py` | 312 | 20 | Traitement des commandes reçues et erreurs de protocole. |
| `integration/server/network/test_hardening_protocol.py` | 348 | 15 (20 cas) | Étape 3 : actions non autorisées, resynchronisation en rafale, message trop gros, arrêt du serveur en pleine partie, expiration en temps réel. |
| `integration/server/network/test_hardening_reconnection.py` | 259 | 12 (15 cas) | Étape 3 : bornes de la fenêtre de reprise, coupures répétées, deux joueurs absents, absence de reste en mémoire. |
| `integration/server/network/test_network_game_live.py` | 186 | 6 | Deux joueurs et partie vivante via interfaces programmatiques ; intégration de bout en bout, pas parcours UI. |
| `integration/server/network/test_network_graphics_loop.py` | 85 | 1 | Relie un clic dans la boucle graphique à une action serveur et au rendu. |
| `integration/server/network/test_server_resume.py` | 323 | 17 | Identité, jetons, remplacement de connexion et expiration. |
| `integration/server/network/test_websocket_server.py` | 73 | 2 | Handshake WebSocket et refus d'un premier message incorrect. |
| `integration/server/test_cli.py` | 131 | 14 | Entrée CLI serveur, configuration, options et codes de sortie. |

## Fichiers auxiliaires et fixtures

| Fichier | Rôle |
|---|---|
| `tests/conftest.py` | Fixtures pytest partagées, notamment progression en pas fixes, fabrique de règles et aide à appliquer une pose. |
| `tests/support/client/fake_duel.py` | Doubles et bancs de session de duel, utilisés par les tests d'écran et de session (duel : premier ou second joueur au salon). |
| `tests/support/client/fake_game.py` | Double de `PartieClient` et vue minimale. |
| `tests/support/client/game_client_contract.py` | Suite réutilisable de tests de contrat pour les adaptateurs `PartieClient`. |
| `tests/support/client/scene_server.py` | Serveur WebSocket de scène pour les tests du client. |
| `tests/support/network/ws_bench.py` | Banc WebSocket partagé : vrais sockets locaux, clients et horloge contrôlée. |
| `tests/support/network/live_server.py` | Serveur démarré par son chemin de production (`demarrer()`), horloge réelle, fenêtre de reprise courte. |
| `tests/support/network/serveur_processus.py` | Lance et arrête un vrai serveur en sous-processus (comme le ferait l'utilisateur), pour les tests de bout en bout. |
| `tests/support/network/tcp_proxy.py` | Relais TCP qui coupe et rétablit les connexions pour simuler une coupure réseau. |

Les utilitaires ont été déplacés sous `support/` et les imports des tests ont été actualisés. `tests/__init__.py` et les `__init__.py` des sous-dossiers de support rendent ces imports explicites et stables.

## Renommages de fichiers français vers anglais

| Ancien nom | Nouveau nom |
|---|---|
| `architecture/test_dependances.py` | `architecture/test_dependencies.py` |
| `client/test_cli_jeu.py` | `integration/client/test_game_cli.py` |
| `client/test_duel_reel.py` | `integration/client_server/test_live_duel.py` |
| `client/test_ecrans_duel.py` | `integration/client/test_duel_screens.py` |
| `client/test_parametres_duel.py` | `unit/client/test_duel_parameters.py` |
| `client/test_session_duel.py` | `integration/client_server/test_client_duel_session.py` |
| `server/engine/test_tirs.py` | `unit/server/engine/test_shots.py` |

Les noms des fonctions de test et le contenu métier des tests restent en français : seul le nom des fichiers a été demandé en anglais.

## Points de vigilance conservés

- Ne pas confondre `test_acceptance_lan.py` avec un test fonctionnel de l'application graphique ou une validation sur deux machines.
- Les scénarios `test_live_duel.py`, `test_client_duel_session.py` et `test_network_game_live.py` couvrent des niveaux différents ; ils ne sont pas interchangeables.
- Les tests des thèmes et des ressources restent distincts tant que leur éventuel recouvrement n'a pas été démontré assertion par assertion.
- Aucun test n'a été supprimé, réécrit ou allégé. Les déplacements et renommages conservent le contenu des fichiers ; seuls les imports rendus nécessaires par le déplacement des utilitaires ont été modifiés.

## Commandes de vérification

Depuis la racine du dépôt :

```powershell
uv run pytest --collect-only -q
uv run pytest -q
```

Le premier contrôle vérifie la découverte et les imports ; le second exécute la suite complète. La collecte vérifiée lors de la préparation du patch a trouvé **1 231 cas**. L'exécution complète reste à faire dans l'environnement du projet.
