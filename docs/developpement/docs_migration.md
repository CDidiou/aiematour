# Migration de la documentation : audit (D1)

- **Statut :** En cours (document de travail, à supprimer à la fin de D8)
- **Domaine :** Documentation
- **Dernière vérification :** 2026-12-12
- **Document associé :** `docs/development/docs_organization.md` (structure cible d'origine, remplacée par ce document)

## 1. Objectif

Donner à chacun des 30 documents de `docs/` une destination et une action, avant de déplacer quoi que ce soit.

## 2. Convention de nommage

- **Tout ce qui est visible est en anglais** : dossiers, noms de fichiers, libellés du menu `mkdocs.yml`, intitulés de l'index `docs/README.md`, noms de branches et de tags git.
- **Le contenu reste en français** jusqu'à sa traduction. Les titres internes (H1, H2) sont traduits avec le contenu, document par document.
- Noms de fichiers en `snake_case`, sans le nom du dossier répété (`engine/rules.md`, pas `engine/engine_rules.md`).
- Le code garde ses noms actuels (`commun`, `moteur`, `gestionnaire_*`). Leur renommage est un chantier séparé, hors de cette migration.

## 3. Légende

| Action | Sens |
|---|---|
| **Garder** | Contenu conservé. Éventuellement renommé ou déplacé |
| **Fusionner** | Le contenu utile est repris dans un autre document, puis le fichier est supprimé (l'historique reste dans git) |
| **Scinder** | Le fichier alimente plusieurs destinations |
| **Réduire** | Le fichier reste, mais les doublons et le contenu périmé sont retirés |
| **Archiver** | Déplacé dans `archive/` : plus une référence |

La colonne **Sûr** vaut `oui` quand la décision découle de ce qu'on a lu, et `à lire` quand elle dépend d'une lecture plus fine à l'étape indiquée.

## 4. Dossiers

| Actuel | Cible |
|---|---|
| `architecture/` | `architecture/` |
| `moteur_jeu/` | `engine/` |
| `client/` | `client/` |
| `serveur/` | `server/` |
| `protocole/` | `protocol/` |
| `resources/` | `resources/` (déjà le nom du paquet de code) |
| `tests/` | `tests/` |
| `todo/` | `development/` |
| `evolutions/` | `evolution/` |
| (nouveau) | `archive/` |

## 5. Écarts avec `development/docs_organization.md`

| Écart | Décision proposée |
|---|---|
| `evolution/server_evolution.md`, `evolution/android_deployment.md`, `architecture/cheat_mode.md` n'ont pas de place dans la cible | Dossier `evolution/` conservé. `architecture/cheat_mode.md` reste dans `architecture/` |
| `client/deploiement.md` : ambigu (Android ou packaging ?) | Non créé. Android reste dans `evolution/` |
| `client/interface_utilisateur.md` : aucun contenu aujourd'hui | Non créé. À écrire avec l'étape 6 (menu Pygame) |
| `tests/` éclaté en 3 fichiers | `strategy.md` et `engine_tests.md` seulement. Les tests serveur et client viendront avec leur contenu |
| `architecture_jeu_initiale.md` en archives : le fichier n'existe pas | `architecture/overview.md` est une référence à jour : il devient `architecture/overview.md` |

## 6. Inventaire

| # | Fichier actuel | Lignes | Action | Destination | Étape | Sûr |
|---|---|---:|---|---|---|---|
| 1 | `architecture/client_server.md` | 522 | Fusionner (reçoit `development/todo.md` §1-3, 5, 6, 8, 9) | `architecture/client_server.md` | D3 | à lire |
| 2 | `architecture/overview.md` | 573 | Garder (renommer) | `architecture/overview.md` | D2 | oui |
| 3 | `architecture/engine.md` | 406 | Garder (renommer) | `architecture/engine.md` | D2 | oui |
| 4 | `architecture/cheat_mode.md` | 35 | Fusionner (avec `development/todo.md` §2.9 et `evolution/server_evolution.md` §10) | `architecture/cheat_mode.md` | D3 | oui |
| 5 | `client/display.md` | 363 | Garder (renommer) | `client/display.md` | D2 | oui |
| 6 | `client/note_ui.md` | 140 | Archiver, après vérification que `resources/architecture.md` couvre la structure de `classic.toml` | `archive/ui_notes.md` | D6 | à lire |
| 7 | `archive/tkinter.md` | 72 | Archiver (note générique `tk` / `ttk`, historique selon `development/todo.md` §7) | `archive/tkinter.md` | D2 | oui |
| 8 | `evolution/android_deployment.md` | 109 | Garder (renommer) | `evolution/android_deployment.md` | D2 | oui |
| 9 | `evolution/server_evolution.md` | 639 | Réduire (retirer ce que reprennent `development/todo.md` et la v2.0 : §3, 8, 9, 10, 11) | `evolution/server_evolution.md` | D4 | à lire |
| 10 | `development/docs_organization.md` | 69 | Scinder : le formalisme d'en-tête reste, la structure cible disparaît | `development/docs_organization.md` | D7 | oui |
| 11 | `engine/levels.md` | 170 | Garder (renommer) | `engine/levels.md` | D2 | oui |
| 12 | `engine/characters.md` | 259 | Garder (renommer) | `engine/characters.md` | D2 | oui |
| 13 | `engine/rules.md` | 279 | Garder (renommer) | `engine/rules.md` | D2 | oui |
| 14 | `engine/ai.md` | 147 | Garder (renommer) | `engine/ai.md` | D2 | oui |
| 15 | `archive/protocol_decisions_v1.0.md` | 439 | Archiver (la v2.0 le complète et le remplace, `development/todo.md` §7) | `archive/protocol_decisions_v1.0.md` | D4 | oui |
| 16 | `protocol/specification.md` | 890 | Réduire (doublons avec le n° 17) | `protocol/specification.md` | D5 | à lire |
| 17 | `protocol/implementation.md` | 947 | Réduire (garde modèles, codec, état d'implémentation) | `protocol/implementation.md` | D5 | à lire |
| 18 | `protocol/websocket_asyncio.md` | 303 | Garder (renommer, rédiger la conclusion annoncée) | `protocol/websocket_asyncio.md` | D5 | à lire |
| 19 | `resources/architecture.md` | 1601 | Réduire | `resources/architecture.md` | D6 | à lire |
| 20 | `resources/resource_suivi.md` | 199 | Archiver si toutes les étapes sont faites, sinon fusionner dans `development/status.md` | `archive/` ou `development/status.md` | D6 | à lire |
| 21 | `archive/resources_step2.md` | 783 | Archiver (spécification d'une étape réalisée) | `archive/resources_step2.md` | D6 | oui |
| 22 | `server/architecture.md` | 556 | Garder (reçoit le contenu propre de `server/mise_en_place_serveur.md`) | `server/architecture.md` | D4 | à lire |
| 23 | `server/simulation_loop.md` | 336 | Garder (renommer) | `server/simulation_loop.md` | D2 | oui |
| 24 | `protocol/decisions.md` | 609 | Garder (déplacer). Retirer §11 « ordre d'implémentation » (numérotation 4.0 à 4.6 périmée) et §9 (suivi) | `protocol/decisions.md` | D4 | oui |
| 25 | `server/game_manager.md` | 586 | Garder (renommer) | `server/game_manager.md` | D2 | oui |
| 26 | `server/lobby_manager.md` | 521 | Garder (renommer, aligner les états avec `messages.py` : `PRET` et `TERMINE`) | `server/lobby_manager.md` | D2 puis D5 | oui |
| 27 | `server/mise_en_place_serveur.md` | 478 | Fusionner puis supprimer | dans les n° 22 et 24 | D4 | à lire |
| 28 | `tests/engine_tests.md` | 223 | Garder (renommer, corriger les chemins périmés) | `tests/engine_tests.md` | D2 puis D7 | oui |
| 29 | `tests/strategy.md` | 733 | Garder (renommer) | `tests/strategy.md` | D2 | oui |
| 30 | `development/todo.md` | 581 | Scinder (voir §7) | voir §7 | D3 | oui |

## 7. Découpage de `development/todo.md`

| Section de `development/todo.md` | Destination |
|---|---|
| §1 à 3, 5, 6, 8, 9 (cible, rationnels, périmètres, risques, décisions, conclusion) | `architecture/client_server.md` |
| §2.9 (mode triche) | `architecture/cheat_mode.md` |
| §4 (15 sujets de protocole, état) | `development/status.md` |
| §7 (organisation documentaire) | `development/docs_organization.md` |
| §10 (étapes 0 à 9) | `development/roadmap.md` |

Corriger au passage les 3 tableaux cassés (§2.6, §3, §6) et les `- -` en double dans les critères de sortie.

## 8. Références à mettre à jour

| Où | Référence |
|---|---|
| `src/aiematour/server/cli.py` (2 occurrences) | « étape 3 de docs/development/todo.md » |
| `docs/server/architecture.md` | idem (message de `servir()`) |
| `docs/archive/protocol_decisions_v1.0.md` | « étape 3 de `docs/development/todo.md` » |
| `README.md` | tableaux « Documentation » (à remplacer par un lien vers `docs/README.md`) |
| `docs/architecture/client_server.md` | renvoi à `archives_old/portage_web_solo.md` (n'existe pas) |

## 9. Problèmes relevés à traiter plus tard

- **Trois numérotations d'étapes** coexistent : `development/todo.md` §10 (la seule qui fait foi), `resources/resource_suivi.md` (étapes 1 à 6, sections numérotées 3, 11, 16, puis 4) et `protocol/decisions.md` §11 (4.0 à 4.6). Le renvoi vers la note en tête de `server/mise_en_place_serveur.md` (`development/todo.md` §7) est cassé : cette note n'existe pas.
- **Arborescence périmée** dans `architecture/client_server.md` (`ia.py`, `config.py`, `embarque.py`, `etat_client.py`).
- **Tests de contrat absents** : `tests/strategy.md` signale l'absence de `tests/commun/test_messages.py` et `test_protocole.py`. C'est un manque réel, à traiter en `feat_protocol_v1`, pas en documentation.
- **Écart de 10 s / 60 s** (`development/todo.md` §4, point 11) : la doc suspend la simulation dès la déconnexion et abandonne après 60 s, `GestionnaireParties` laisse tourner 10 s.

## 10. Bilan prévu

| | Avant | Après |
|---|---:|---:|
| Documents actifs (hors README et archives) | 30 | 25, plus 4 ou 5 en archives |
| Dossiers | 9 | 9 (`architecture`, `engine`, `client`, `server`, `protocol`, `resources`, `tests`, `development`, `evolution`) + `archive` |

Le gain de volume vient de D4 à D6 (fusions et réductions), pas des déplacements.

## 11. Tags git

Les tags et branches sont en anglais aussi. Branche de travail : `wip/feat_xxx`. Tag posé après le merge : `feat_xxx`.

| Étape | Tag |
|---|---|
| 0a, 0b | `feat_baseline_tests`, `feat_entrypoints` |
| D1 à D8 | `feat_docs_audit`, `feat_docs_skeleton`, `feat_docs_todo_split`, `feat_docs_server_merge`, `feat_docs_protocol_merge`, `feat_docs_resources_trim`, `feat_docs_headers`, `feat_docs_check` |
| 1 à 9 du plan de développement | `feat_duel_session`, `feat_protocol_v1`, `feat_lan_server` (sous-tags : `feat_ws_transport`, `feat_lobbies`, `feat_reconnection`), `feat_game_client`, `feat_lan_duel_hardening`, `feat_pygame_menu`, `feat_accounts`, `feat_android_prototype`, `feat_internet` |
