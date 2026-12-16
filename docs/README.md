# Documentation AieMaTour

- **Statut :** Référence (index)
- **Domaine :** Documentation
- **Dernière vérification :** 2026-12-13
- **Documents associés :** [`development/docs_organization.md`](development/docs_organization.md) (conventions, document de référence par sujet)

Un seul document de référence par sujet. Pour savoir lequel fait foi et quel document le complète, voir le tableau de [`development/docs_organization.md`](development/docs_organization.md). Les noms de dossiers et de fichiers sont en anglais ; le contenu est rédigé en français en attendant sa traduction.

## Par où commencer

| Je veux… | Lire |
|---|---|
| Comprendre la cible du projet | [`architecture/client_server.md`](architecture/client_server.md) |
| Savoir ce qui est prévu et dans quel ordre | [`development/roadmap.md`](development/roadmap.md) |
| Voir ce qui reste ouvert | [`development/status.md`](development/status.md) |
| Connaître l'organisation du code | [`architecture/overview.md`](architecture/overview.md) |
| Comprendre le protocole réseau | [`protocol/specification.md`](protocol/specification.md), puis [`protocol/decisions.md`](protocol/decisions.md) |

## Architecture

| Document | Contenu |
|---|---|
| [`architecture/client_server.md`](architecture/client_server.md) | Architecture cible et décisions validées |
| [`architecture/overview.md`](architecture/overview.md) | Organisation actuelle du code |
| [`architecture/engine.md`](architecture/engine.md) | Conception du moteur de simulation |
| [`architecture/cheat_mode.md`](architecture/cheat_mode.md) | Mode triche (référence unique) |

## Moteur et règles du jeu

| Document | Contenu |
|---|---|
| [`engine/rules.md`](engine/rules.md) | Règles du jeu |
| [`engine/characters.md`](engine/characters.md) | Caractéristiques et équilibrage des personnages |
| [`engine/levels.md`](engine/levels.md) | Niveaux de difficulté |
| [`engine/ai.md`](engine/ai.md) | Intelligence artificielle |

## Serveur

| Document | Contenu |
|---|---|
| [`server/architecture.md`](server/architecture.md) | Composants du serveur, transport, état d'implémentation |
| [`server/game_manager.md`](server/game_manager.md) | Gestionnaire de parties |
| [`server/lobby_manager.md`](server/lobby_manager.md) | Gestionnaire de salons (conception) |
| [`server/simulation_loop.md`](server/simulation_loop.md) | Boucle de simulation à pas fixe |

## Protocole

| Document | Contenu |
|---|---|
| [`protocol/specification.md`](protocol/specification.md) | Enveloppe, messages et sémantique |
| [`protocol/implementation.md`](protocol/implementation.md) | Modèles, codec et état du code |
| [`protocol/websocket_asyncio.md`](protocol/websocket_asyncio.md) | Thread de simulation et boucle `asyncio` |

## Client et ressources

| Document | Contenu |
|---|---|
| [`client/display.md`](client/display.md) | Affichage et interface graphique |
| [`resources/architecture.md`](resources/architecture.md) | Ressources et thèmes |

## Développement et tests

| Document | Contenu |
|---|---|
| [`development/vision.md`](development/vision.md) | Évolution moyen terme |
| [`development/roadmap.md`](development/roadmap.md) | Étapes et tags git |
| [`development/status.md`](development/status.md) | Sujets de protocole et chantier ressources encore ouverts |
| [`development/docs_organization.md`](development/docs_organization.md) | Conventions de la documentation |
| [`development/decisions.md`](development/decisions.md) | Règles de cycle de vie : handshake, jetons, reconnexion, synchronisation |
| [`tests/strategy.md`](tests/strategy.md) | Stratégie et inventaire des tests |
| [`tests/engine_tests.md`](tests/engine_tests.md) | Commandes, état de référence, tests de l'IA |

## Évolutions

| Document | Contenu |
|---|---|
| [`evolution/server_evolution.md`](evolution/server_evolution.md) | Serveurs de parties et de comptes, scénarios |
| [`evolution/deployment.md`](evolution/deployment.md) | Serveur dédié, empaquetage Windows |
| [`evolution/android_deployment.md`](evolution/android_deployment.md) | Prototype Android |

## Archives

Documents historiques, à ne pas utiliser comme référence : [`archive/client_server_v1.md`](archive/client_server_v1.md), [`archive/protocol_decisions_v1.0.md`](archive/protocol_decisions_v1.0.md), [`archive/resources_step2.md`](archive/resources_step2.md), [`archive/tkinter.md`](archive/tkinter.md), [`archive/ui_notes.md`](archive/ui_notes.md).
