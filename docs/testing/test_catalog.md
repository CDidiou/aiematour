# Catalogue des tests

Ce catalogue sert à retrouver les tests et à comprendre leur niveau dominant ; il ne remplace ni les tests ni la stratégie décrite dans [`testing.md`](testing.md).

## État de l'inventaire

Inventaire du 28 décembre 2026, avec les spectateurs (V6, étape 1).

| Indicateur | Valeur |
|---|---:|
| Fichiers `test_*.py` | 47 |
| Lignes dans les fichiers `test_*.py` | 9279 |
| Fonctions et méthodes nommées `test_*` | 585 |
| Cas collectés par pytest | 846 |

## Règles de classement

- **`unit/`** : responsabilité isolée, avec dépendances contrôlées ; les tests de contrat simples sont rangés au niveau du composant concerné.
- **`integration/`** : collaboration entre composants, processus ou transport réseau.
- **`architecture/`** : contraintes structurelles et règles de dépendances entre paquets.
- **`support/`** : doubles et bancs réutilisables ; ce ne sont pas des tests autonomes.

## Catalogue par niveau

### Architecture

| Fichier | Lignes | Fonctions | Périmètre |
|---|---:|---:|---|
| `architecture/test_dependencies.py` | 114 | 4 | Frontières d'import entre serveur, moteur et paquet neutre ; aucune bibliothèque graphique. |

### Tests unitaires

#### Contrat et éléments partagés

| Fichier | Lignes | Fonctions | Périmètre |
|---|---:|---:|---|
| `unit/common/test_contrats.py` | 289 | 29 | Contrat publié dans `contracts/` : exemples valides et invalides, schémas et constantes identiques au code. |
| `unit/common/test_messages.py` | 174 | 15 | Validation des messages et données partagées. |
| `unit/common/test_protocol.py` | 105 | 12 | Encodage/décodage et garanties du protocole. |
| `unit/common/test_timing.py` | 75 | 9 | Constantes et règles temporelles partagées. |

#### Serveur

| Fichier | Lignes | Fonctions | Périmètre |
|---|---:|---:|---|
| `unit/server/test_protection.py` | 78 | 7 | Limiteur de débit, origine d'une connexion, code d'accès et essais répétés. |
| `unit/server/test_config_arret_automatique.py` | 45 | 5 | Port libre et limites d'arrêt automatique. |
| `unit/server/test_config_server.py` | 51 | 6 | Chargement et validation de la configuration serveur. |
| `unit/server/test_connection_manager.py` | 124 | 8 | Séquences, handshake et isolation des connexions. |
| `unit/server/test_logging_setup.py` | 70 | 6 | Réglage du journal du serveur : fichier, niveau, désactivation. |
| `unit/server/test_lobby_manager.py` | 71 | 7 | Création, capacité, appartenance et transfert de propriété du salon. |

#### Moteur

| Fichier | Lignes | Fonctions | Périmètre |
|---|---:|---:|---|
| `unit/server/engine/test_ai.py` | 203 | 12 | Décisions de l'IA. |
| `unit/server/engine/test_ai_reference.py` | 121 | 3 | Vérifications de référence du comportement de l'IA. |
| `unit/server/engine/test_ai_rules.py` | 234 | 15 | Règles et paramètres de décision de l'IA. |
| `unit/server/engine/test_damage.py` | 35 | 2 | Forces et faiblesses, pose aux coordonnées invalides. |
| `unit/server/engine/test_entity_ids.py` | 137 | 10 | Identifiants d'entités et garanties associées. |
| `unit/server/engine/test_fixed_step.py` | 81 | 5 | Progression déterministe par pas fixes. |
| `unit/server/engine/test_game_states.py` | 173 | 10 | États et transitions du moteur. |
| `unit/server/engine/test_player_actions.py` | 103 | 8 | Acceptation/refus métier des placements. |
| `unit/server/engine/test_seed.py` | 121 | 10 | Graine aléatoire et reproductibilité. |
| `unit/server/engine/test_shots.py` | 44 | 3 | Identifiants et cycle de vie des tirs. |

### Tests d'intégration

#### Parties de bout en bout et ligne de commande

| Fichier | Lignes | Fonctions | Périmètre |
|---|---:|---:|---|
| `integration/server/test_cli.py` | 131 | 14 | Entrée CLI serveur, configuration, options et codes de sortie. |
| `integration/server/test_cli_arret_automatique.py` | 74 | 7 | Options d'arrêt automatique et de port libre. |
| `integration/server/test_coupures_reelles.py` | 159 | 7 | Coupures réseau pendant un duel réel (relais TCP). |
| `integration/server/test_parties_reelles.py` | 127 | 5 | Parties de bout en bout avec un serveur en sous-processus. |

#### Gestion des parties

| Fichier | Lignes | Fonctions | Périmètre |
|---|---:|---:|---|
| `integration/server/games/test_deserializer.py` | 445 | 37 | Validation et conversion des données entrantes de partie. |
| `integration/server/games/test_duel_session.py` | 503 | 35 | Session de duel, participants, état, actions et cycle de vie. |
| `integration/server/games/test_game_loop.py` | 172 | 13 | Boucle de simulation et progression d'une partie. |
| `integration/server/games/test_game_manager.py` | 391 | 20 | Création, gestion et cycle de vie des parties. |
| `integration/server/games/test_game_manager_actions.py` | 396 | 25 | Programmation, application et résultats des actions via le gestionnaire. |
| `integration/server/games/test_serializer.py` | 313 | 19 | Sérialisation des données de partie et snapshots. |

#### Réseau

| Fichier | Lignes | Fonctions | Périmètre |
|---|---:|---:|---|
| `integration/server/network/test_acceptance_lan.py` | 427 | 18 | Acceptation du sous-système serveur avec WebSockets locaux et deux clients ; pas de parcours graphique ni de deux machines physiques. |
| `integration/server/network/test_arret_automatique.py` | 139 | 10 | Arrêt automatique sur inactivité ou durée de vie, port réellement écouté. |
| `integration/server/network/test_client_channel.py` | 207 | 9 | Canal d'envoi, ordre, tâches de fond et fermeture. |
| `integration/server/network/test_decouverte.py` | 136 | 7 | Découverte UDP : annonce, datagrammes étrangers, adresses publiques, port occupé. |
| `integration/server/network/test_game_exchanges.py` | 513 | 31 | Échanges en partie, snapshots, actions, déduplication et fin. |
| `integration/server/network/test_game_resume.py` | 286 | 16 | Suspension et reprise d'une partie après déconnexion. |
| `integration/server/network/test_game_start.py` | 246 | 17 | Démarrage duel/solo, état du salon et premier snapshot. |
| `integration/server/network/test_hardening_protocol.py` | 389 | 16 | Étape 3 : actions non autorisées, resynchronisation en rafale, message trop gros, arrêt du serveur en pleine partie, expiration en temps réel. |
| `integration/server/network/test_hardening_reconnection.py` | 259 | 12 | Étape 3 : bornes de la fenêtre de reprise, coupures répétées, deux joueurs absents, absence de reste en mémoire. |
| `integration/server/network/test_lobby_broadcast.py` | 258 | 16 | Notifications d'arrivée, prêt, départ, déconnexion et reprise. |
| `integration/server/network/test_lobby_manager_start.py` | 206 | 16 | Conditions de démarrage, liaison salon-partie et libération du salon. |
| `integration/server/network/test_message_handling.py` | 326 | 21 | Traitement des commandes reçues et erreurs de protocole. |
| `integration/server/network/test_protection_reseau.py` | 133 | 5 | Code d'accès, motif avant fermeture, débit, plafonds de connexions et de parties, sur de vraies sockets. |
| `integration/server/network/test_server_resume.py` | 323 | 17 | Identité, jetons, remplacement de connexion et expiration. |
| `integration/server/network/test_spectateurs.py` | 197 | 4 | Suivre un duel et sa revanche, arrivée en cours, droits, reprise, refus et fermeture du salon. |
| `integration/server/network/test_websocket_server.py` | 75 | 2 | Handshake WebSocket et refus d'un premier message incorrect. |

## Fichiers auxiliaires et fixtures

| Fichier | Rôle |
|---|---|
| `tests/conftest.py` | Fixtures pytest partagées : progression en pas fixes, fabrique de règles, aide à appliquer une pose. |
| `tests/support/network/client_test.py` | Client de test minimal qui parle le protocole. |
| `tests/support/network/ws_bench.py` | Banc WebSocket partagé : vrais sockets locaux, clients et horloge contrôlée. |
| `tests/support/network/live_server.py` | Serveur démarré par son chemin de production (`demarrer()`), horloge réelle, fenêtre de reprise courte. |
| `tests/support/network/serveur_processus.py` | Lance et arrête un vrai serveur en sous-processus. |
| `tests/support/network/tcp_proxy.py` | Relais TCP qui coupe et rétablit les connexions. |

## Commandes de vérification

Depuis la racine du dépôt :

```powershell
uv run pytest --collect-only -q
uv run pytest -q
```
