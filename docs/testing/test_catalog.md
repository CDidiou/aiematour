# Catalogue des tests

Ce document inventorie la suite présente dans le dépôt et indique le rôle principal de chaque fichier. Il sert à choisir les tests à consulter et à préparer une éventuelle réorganisation ; il ne remplace pas les tests et ne constitue pas un rapport d'exécution.

La stratégie générale et les niveaux de validation sont définis dans [`testing.md`](testing.md).

## État de l'inventaire

Inventaire statique réalisé à partir de l'archive du projet fournie le 18 décembre 2026.

| Indicateur | Valeur |
|---|---:|
| Fichiers `test_*.py` | 53 |
| Lignes dans ces fichiers | 12 379 |
| Fonctions et méthodes nommées `test_*` | 749 |
| Fichiers auxiliaires Python sous `tests/` (hors `test_*.py` et `conftest.py`) | 4 |
| `conftest.py` | 1 |

Les 749 fonctions sont un décompte syntaxique : ce n'est pas le nombre de cas effectivement exécutés. Les tests paramétrés peuvent produire plusieurs cas. Les lignes sont comptées physiquement, commentaires et lignes vides compris. Aucun résultat d'exécution pytest n'est affirmé ici.

### Répartition par domaine actuel

| Domaine | Fichiers | Lignes | Fonctions `test_*` |
|---|---:|---:|---:|
| `architecture/` | 1 | 198 | 8 |
| `client/` | 10 | 2 455 | 152 |
| `common/` | 3 | 354 | 36 |
| `config/` | 2 | 286 | 18 |
| `resources/` | 7 | 2 414 | 124 |
| `server/` (général) | 2 | 182 | 20 |
| `server/engine/` | 8 | 1 114 | 68 |
| `server/games/` | 6 | 2 220 | 149 |
| `server/network/` | 14 | 3 156 | 174 |
| **Total** | **53** | **12 379** | **749** |

## Comment lire la classification

Le niveau indiqué est le niveau dominant ou le meilleur emplacement probable dans une organisation cible. Certains fichiers mélangent plusieurs niveaux : la classification est donc une proposition de travail, à confirmer en examinant les fixtures et les dépendances avant tout déplacement.

- **Unitaire** : vérifie une responsabilité isolée, généralement avec dépendances contrôlées.
- **Contrat** : vérifie une interface ou un format partagé entre implémentations/domaines.
- **Intégration** : fait collaborer plusieurs composants, parfois avec de vrais sockets ou processus.
- **Fonctionnel** : valide un parcours utilisateur complet et observable, de bout en bout.
- **Architecture** : vérifie des contraintes structurelles et les dépendances entre paquets.

Un test utilisant un vrai WebSocket n'est pas automatiquement un test fonctionnel. De même, un test portant un nom « acceptance » peut vérifier l'acceptation d'un sous-système plutôt que le parcours complet dans l'application graphique.

## Catalogue par domaine

### Architecture

| Fichier | Lignes | Fonctions | Niveau dominant | Périmètre / observation |
|---|---:|---:|---|---|
| `architecture/test_dependances.py` | 198 | 8 | Architecture | Vérifie les frontières d'import entre client, serveur, moteur, réseau, interface et paquets neutres. À conserver dans un groupe dédié. |

### Client

| Fichier | Lignes | Fonctions | Niveau dominant | Périmètre / observation |
|---|---:|---:|---|---|
| `client/test_buffer.py` | 222 | 17 | Unitaire | Tampon de snapshots, interpolation, retard, gigue, trous, retour de tick et bornes mémoire. |
| `client/test_display.py` | 80 | 2 | Unitaire / intégration légère | Vérifie le rendu d'une vue et l'affichage des résultats sans modifier le moteur. |
| `client/test_game.py` | 265 | 17 | Intégration client | Contrôles, événements clavier/souris, boucle graphique, refus métier et chemin solo réel. |
| `client/test_game_client.py` | 90 | 6 | Contrat | Vérifie la forme et les garanties de l'abstraction `PartieClient`, notamment état et refus de connexion. |
| `client/test_link.py` | 186 | 10 | Intégration réseau client | Envoi ordonné, séquences, doublons, reprise, fermeture et adresse injoignable. |
| `client/test_local_game.py` | 244 | 16 | Intégration client | Adaptateur local, simulation à pas fixes, poses, résultats, fin de partie, fermeture et isolation des sessions. |
| `client/test_local_server.py` | 262 | 19 | Intégration système | Commande de lancement, port, sous-processus, disponibilité, timeout, arrêt et démarrage d'un vrai serveur local. Important pour 2.1. |
| `client/test_network_game.py` | 603 | 34 | Intégration client | Adaptateur réseau : snapshots, actions, resynchronisation, reconnexion, erreurs, fermeture et interpolation. |
| `client/test_player_actions.py` | 103 | 8 | Unitaire / métier | Acceptation et refus des placements selon position, personnage, énergie et état de partie. |
| `client/test_view.py` | 400 | 23 | Unitaire / contrat | Construction de la vue, parité local/réseau, immutabilité, camps et interpolation. |

### Common

| Fichier | Lignes | Fonctions | Niveau dominant | Périmètre / observation |
|---|---:|---:|---|---|
| `common/test_messages.py` | 174 | 15 | Unitaire / contrat | Validation des messages, champs, types, capacité de salon, actions et données de début de partie. |
| `common/test_protocol.py` | 105 | 12 | Unitaire / contrat | Encodage/décodage, directions, séquences, tailles et rejets du protocole. |
| `common/test_timing.py` | 75 | 9 | Unitaire | Constantes et règles temporelles partagées. |

### Configuration

| Fichier | Lignes | Fonctions | Niveau dominant | Périmètre / observation |
|---|---:|---:|---|---|
| `config/test_app_config.py` | 50 | 3 | Unitaire | Chargement et validation de la configuration applicative. |
| `config/test_user_config.py` | 236 | 15 | Unitaire | Valeurs utilisateur, défauts, validation et cas de configuration incorrecte. |

### Ressources

| Fichier | Lignes | Fonctions | Niveau dominant | Périmètre / observation |
|---|---:|---:|---|---|
| `resources/test_pygame_adapter.py` | 140 | 9 | Intégration adaptateur | Comportement de l'adaptateur de ressources Pygame. |
| `resources/test_resource_loader.py` | 307 | 18 | Unitaire / intégration | Chargement des ressources, erreurs et formats pris en charge. |
| `resources/test_resource_manager.py` | 119 | 6 | Unitaire | Gestion et accès aux ressources chargées. |
| `resources/test_resource_paths.py` | 436 | 20 | Unitaire | Résolution des chemins, emplacements et ressources absentes. |
| `resources/test_theme.py` | 611 | 34 | Unitaire | Valeurs, structure et règles des thèmes. Fichier volumineux à examiner pour d'éventuels groupes de cas répétitifs, sans présumer de doublons. |
| `resources/test_theme_loader.py` | 639 | 27 | Unitaire / intégration | Lecture, validation et erreurs de chargement des thèmes. À comparer à `test_theme.py` pour vérifier la frontière entre modèle et chargement. |
| `resources/test_tkinter_audio_adapter.py` | 162 | 10 | Intégration adaptateur | Comportement de l'adaptateur audio Tkinter. |

### Serveur — moteur

| Fichier | Lignes | Fonctions | Niveau dominant | Périmètre / observation |
|---|---:|---:|---|---|
| `server/engine/test_ai.py` | 203 | 12 | Unitaire / métier | Décisions de l'IA et comportements associés. |
| `server/engine/test_ai_reference.py` | 121 | 3 | Unitaire / référence | Vérifications de référence pour le comportement de l'IA. |
| `server/engine/test_ai_rules.py` | 234 | 15 | Unitaire / métier | Règles et paramètres de décision de l'IA. |
| `server/engine/test_entity_ids.py` | 137 | 10 | Unitaire | Identifiants d'entités et garanties associées. |
| `server/engine/test_fixed_step.py` | 81 | 5 | Unitaire | Progression déterministe par pas fixes. |
| `server/engine/test_game_states.py` | 173 | 10 | Unitaire / métier | États et transitions du moteur de jeu. |
| `server/engine/test_seed.py` | 121 | 10 | Unitaire | Graine aléatoire et reproductibilité. |
| `server/engine/test_tirs.py` | 44 | 3 | Unitaire / métier | Comportement des tirs. |

### Serveur — gestion des parties

| Fichier | Lignes | Fonctions | Niveau dominant | Périmètre / observation |
|---|---:|---:|---|---|
| `server/games/test_deserializer.py` | 445 | 37 | Unitaire / contrat | Validation et conversion des données entrantes de partie. |
| `server/games/test_duel_session.py` | 503 | 35 | Intégration métier | Session de duel, participants, état, actions et cycle de vie. À préserver ; examiner les recouvrements avec les tests du gestionnaire. |
| `server/games/test_game_loop.py` | 172 | 13 | Intégration | Boucle de simulation et progression d'une partie. |
| `server/games/test_game_manager.py` | 391 | 20 | Intégration métier | Création, gestion et cycle de vie des parties. |
| `server/games/test_game_manager_actions.py` | 396 | 25 | Intégration métier | Programmation, application, résultats et règles des actions via le gestionnaire. À comparer à `test_duel_session.py` pour vérifier que chaque niveau teste sa propre responsabilité. |
| `server/games/test_serializer.py` | 313 | 19 | Unitaire / contrat | Sérialisation des données de partie et snapshots. |

### Serveur — réseau

| Fichier | Lignes | Fonctions | Niveau dominant | Périmètre / observation |
|---|---:|---:|---|---|
| `server/network/test_acceptance_lan.py` | 427 | 18 | Intégration réseau / acceptation serveur | Scénarios avec vrais WebSockets locaux, deux clients, salon/partie et horloge contrôlée. Bonne base de tests d'acceptation du sous-système serveur ; ne couvre pas le parcours graphique complet ni deux machines physiques. |
| `server/network/test_client_channel.py` | 207 | 9 | Unitaire / intégration concurrente | Canal d'envoi, ordre des séquences, tâches de fond, fermeture et erreurs. |
| `server/network/test_connection_manager.py` | 124 | 8 | Unitaire | Attribution et progression des séquences, état du handshake et isolation des connexions. |
| `server/network/test_game_exchanges.py` | 462 | 29 | Intégration réseau | Échanges en partie, snapshots, actions, déduplication, resynchronisation, abandon et fin de partie. |
| `server/network/test_game_resume.py` | 284 | 16 | Intégration réseau | Suspension et reprise d'une partie après déconnexion, expiration et conséquences métier. |
| `server/network/test_game_start.py` | 246 | 17 | Intégration réseau | Démarrage duel/solo, état du salon, affectation des camps et premier snapshot. |
| `server/network/test_lobby_broadcast.py` | 256 | 16 | Intégration réseau | Notifications d'arrivée, prêt, départ, déconnexion, reprise et ordre d'émission. |
| `server/network/test_lobby_manager.py` | 44 | 5 | Unitaire / métier | Création, liste, capacité, appartenance et transfert de propriété du salon. |
| `server/network/test_lobby_manager_start.py` | 130 | 10 | Unitaire / métier | Conditions de démarrage, liaison salon-partie et fin/libération du salon. |
| `server/network/test_message_handling.py` | 310 | 20 | Intégration protocole / réseau | Traitement des commandes reçues : identification, création/rejoindre/quitter salon, prêt, erreurs et incompatibilité de protocole. |
| `server/network/test_network_game_live.py` | 186 | 6 | Intégration réseau de bout en bout | Deux joueurs et partie vivante : vues, actions, reprise, fin et arrêt serveur. Candidat important pour la couche fonctionnelle, après vérification de son périmètre exact. |
| `server/network/test_network_graphics_loop.py` | 85 | 1 | Intégration client/serveur/interface | Relie un clic dans la boucle graphique à une action serveur et au rendu. Scénario transversal existant, à préserver. |
| `server/network/test_server_resume.py` | 322 | 17 | Intégration réseau | Identité, jetons, remplacement de connexion, délai de reprise et expiration. |
| `server/network/test_websocket_server.py` | 73 | 2 | Intégration transport | Handshake WebSocket et refus d'un premier message incorrect. |

### Serveur — général

| Fichier | Lignes | Fonctions | Niveau dominant | Périmètre / observation |
|---|---:|---:|---|---|
| `server/test_cli.py` | 131 | 14 | Intégration système | Entrée CLI, configuration, options, codes de sortie et points d'entrée. Pertinent pour l'orchestration 2.1. |
| `server/test_config_server.py` | 51 | 6 | Unitaire | Chargement et validation de la configuration serveur. |

## Fichiers auxiliaires et fixtures

Ces fichiers ne sont pas des modules `test_*.py`, mais ils font partie du dispositif de test et doivent être pris en compte avant un déplacement.

| Fichier | Rôle | Précaution |
|---|---|---|
| `tests/conftest.py` | Fixtures partagées : progression en pas fixes, fabrique de règles et aide à appliquer une pose. | Vérifier les portées pytest et les imports si les dossiers sont déplacés. |
| `tests/client/fake_game.py` | Double de `PartieClient` sans moteur, réseau ni thread ; fournit aussi une vue minimale. | Utilisé par les tests du client et des contrôles. À placer dans un emplacement de support clairement importable, pas à classer comme test fonctionnel. |
| `tests/client/game_client_contract.py` | Suite réutilisable de tests de contrat pour les adaptateurs `PartieClient`. | Élément important : vérifier ses classes héritées et son mode de collecte pytest avant migration. |
| `tests/client/scene_server.py` | Serveur WebSocket de scène utilisé pour simuler des messages, coupures et anomalies côté client. | Support de tests réseau client ; préserver son import et son cycle de vie. |
| `tests/server/network/ws_bench.py` | Banc WebSocket partagé : vrais sockets locaux, clients, horloge contrôlée et opérations de test. | Support commun à plusieurs tests réseau ; ne pas le confondre avec un test ni avec un benchmark de performance autonome. |

## Premières conclusions et points à examiner

### À préserver en priorité

- Les contrats communs (`common/`) et le contrat `PartieClient`.
- Les tests du moteur qui protègent règles, états, ticks et reproductibilité.
- Les tests de cycle de vie du salon, de la partie, des échanges et de la reprise réseau.
- Les tests du lancement et de l'arrêt du serveur local.
- Les scénarios transversaux `test_acceptance_lan.py`, `test_network_game_live.py` et `test_network_graphics_loop.py`.

### Candidats à une revue de rationalisation — sans suppression décidée

1. `resources/test_theme.py` et `resources/test_theme_loader.py` : vérifier la séparation entre validation du modèle de thème et chargement depuis les ressources, puis rechercher les cas effectivement répétés.
2. `resources/test_resource_paths.py` et `resources/test_resource_loader.py` : vérifier que les tests de résolution de chemin et de chargement couvrent des responsabilités distinctes.
3. `server/games/test_duel_session.py`, `test_game_manager.py` et `test_game_manager_actions.py` : vérifier que session, orchestration et actions sont testées à leur bon niveau, sans répétition des mêmes assertions.
4. `server/network/test_game_exchanges.py`, `test_game_resume.py` et `test_server_resume.py` : garder les responsabilités séparées (échanges de partie, reprise de partie, identité/connexion serveur) et vérifier les recouvrements réels.
5. `client/test_network_game.py` : fichier le plus volumineux côté client ; envisager un découpage interne par comportement seulement si cela améliore la lecture, sans réduire la couverture.

Le volume d'un fichier n'est pas une preuve de redondance. Aucune suppression ne doit être décidée sur le seul nombre de lignes ou de fonctions.

### Parcours fonctionnels à rendre visibles

La base contient déjà des tests d'intégration transversaux, mais les parcours ci-dessous ne sont pas identifiés comme une suite fonctionnelle complète et cohérente au niveau application :

- héberger depuis le menu : démarrage du processus, attente de disponibilité, connexion de l'hôte et création du salon ;
- rejoindre depuis l'interface en saisissant adresse et port ;
- salon à deux joueurs : présence, états prêt et démarrage ;
- duel complet depuis deux clients jusqu'à la fin ;
- retour au salon après la fin, puis sortie du salon et arrêt du serveur hébergeur ;
- états déconnecté/reconnexion et reprise visibles côté client ;
- validation sur deux machines physiques du même réseau local.

Cette liste indique les parcours à vérifier ou compléter ; elle ne signifie pas que chaque sous-comportement est actuellement absent des tests techniques.

## Proposition de classement cible (option C)

La cible recommandée est une séparation simple par niveau, en gardant les domaines comme sous-dossiers lorsque cela aide à retrouver les tests :

```text
tests/
├── conftest.py
├── unit/
│   ├── client/
│   ├── common/
│   ├── config/
│   ├── resources/
│   └── server/
│       └── engine/
├── integration/
│   ├── client/
│   ├── client_server/
│   └── server/
│       ├── games/
│       └── network/
├── functional/
│   ├── solo/
│   ├── duel_lan/
│   └── navigation/
└── architecture/
```

Il s'agit d'une cible indicative, pas d'une instruction de déplacement immédiat. Les tests fonctionnels du duel LAN seront ajoutés seulement lorsqu'ils vérifient un parcours utilisateur réellement observable ; les tests réseau actuels ne seront pas renommés artificiellement « fonctionnels ».

## Étape suivante

Avant toute migration : confirmer cette classification fichier par fichier, notamment pour les tests mixtes et les fichiers auxiliaires. Ensuite, ajouter les marqueurs pytest (`unit`, `integration`, `functional`, éventuellement `acceptance`) et déplacer les fichiers par petits lots, en vérifiant la collecte et l'exécution après chaque lot.

Aucune suppression ni réécriture de test n'est requise pour créer ce catalogue.
