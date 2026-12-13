# Migration de la documentation : audit (D1)

- **Statut :** En cours (document de travail, à supprimer à la fin de D8)
- **Domaine :** Documentation
- **Dernière vérification :** 2026-12-12
- **Document associé :** `docs/evolutions/orga_docs.md` (structure cible d'origine, remplacée par ce document)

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

## 5. Écarts avec `orga_docs.md`

| Écart | Décision proposée |
|---|---|
| `evolution_serveurs.md`, `deploiement_android.md`, `cheat_mode.md` n'ont pas de place dans la cible | Dossier `evolution/` conservé. `cheat_mode.md` reste dans `architecture/` |
| `client/deploiement.md` : ambigu (Android ou packaging ?) | Non créé. Android reste dans `evolution/` |
| `client/interface_utilisateur.md` : aucun contenu aujourd'hui | Non créé. À écrire avec l'étape 6 (menu Pygame) |
| `tests/` éclaté en 3 fichiers | `strategy.md` et `engine_tests.md` seulement. Les tests serveur et client viendront avec leur contenu |
| `architecture_jeu_initiale.md` en archives : le fichier n'existe pas | `architecture_jeu.md` est une référence à jour : il devient `architecture/overview.md` |

## 6. Inventaire

| # | Fichier actuel | Lignes | Action | Destination | Étape | Sûr |
|---|---|---:|---|---|---|---|
| 1 | `architecture/architecture_client_serveur.md` | 522 | Remplacer par `todo.md` §1-3, 6, 8, 9 (cible validée). L'ancien contenu est archivé, avec reprise des §7.4, 8.4 et 9 | `architecture/client_server.md` + `archive/client_server_v1.md` | D3 (fait) | oui |
| 2 | `architecture/architecture_jeu.md` | 573 | Garder (renommer) | `architecture/overview.md` | D2 | oui |
| 3 | `architecture/architecture_moteur.md` | 406 | Garder (renommer) | `architecture/engine.md` | D2 | oui |
| 4 | `architecture/cheat_mode.md` | 35 | Fusionner (avec `todo.md` §2.9 et `evolution_serveurs.md` §10) | `architecture/cheat_mode.md` | D3 (fait) | oui |
| 5 | `client/affichage_jeu.md` | 363 | Garder (renommer) | `client/display.md` | D2 | oui |
| 6 | `client/note_ui.md` | 140 | Archiver, après vérification que `resource_architecture.md` couvre la structure de `classic.toml` | `archive/ui_notes.md` | D6 (fait) | oui |
| 7 | `client/tkinter.md` | 72 | Archiver (note générique `tk` / `ttk`, historique selon `todo.md` §7) | `archive/tkinter.md` | D2 | oui |
| 8 | `evolutions/deploiement_android.md` | 109 | Garder (renommer) | `evolution/android_deployment.md` | D2 | oui |
| 9 | `evolutions/evolution_serveurs.md` | 639 | Réduire (retirer ce que reprennent `todo.md` et la v2.0 : §3, 8, 9, 10, 11) | `evolution/server_evolution.md` | D4 (fait) | oui |
| 10 | `evolutions/orga_docs.md` | 69 | Scinder : le formalisme d'en-tête reste, la structure cible disparaît | `development/docs_organization.md` | D7 (fait) | oui |
| 11 | `moteur_jeu/niveaux.md` | 170 | Garder (renommer) | `engine/levels.md` | D2 | oui |
| 12 | `moteur_jeu/personnages.md` | 259 | Garder (renommer) | `engine/characters.md` | D2 | oui |
| 13 | `moteur_jeu/regles.md` | 279 | Garder (renommer) | `engine/rules.md` | D2 | oui |
| 14 | `moteur_jeu/role_ai.md` | 147 | Garder (renommer) | `engine/ai.md` | D2 | oui |
| 15 | `protocole/decisions_protocole_v1.0.md` | 439 | Archiver (la v2.0 le complète et le remplace, `todo.md` §7) | `archive/protocol_decisions_v1.0.md` | D4 | oui |
| 16 | `protocole/protocole_communication.md` | 890 | Réduire (doublons avec le n° 17) | `protocol/specification.md` | D5 (fait) | oui |
| 17 | `protocole/protocole_reseau.md` | 947 | Réduire (garde modèles, codec, état d'implémentation) | `protocol/implementation.md` | D5 (fait) | oui |
| 18 | `protocole/threads_asyncio_websocket.md` | 303 | Garder (renommer, rédiger la conclusion annoncée) | `protocol/websocket_asyncio.md` | D5 (fait) | oui |
| 19 | `resources/resource_architecture.md` | 1601 | Réduire | `resources/architecture.md` | D6 (fait) | oui |
| 20 | `resources/resource_suivi.md` | 199 | Archiver si toutes les étapes sont faites, sinon fusionner dans `development/status.md` | `archive/` ou `development/status.md` | D6 (fait) | oui |
| 21 | `resources/etape2.md` | 783 | Archiver (spécification d'une étape réalisée) | `archive/resources_step2.md` | D6 (fait) | oui |
| 22 | `serveur/architecture_serveur.md` | 556 | Garder (reçoit le contenu propre de `mise_en_place_serveur.md`) | `server/architecture.md` | D4 (fait) | oui |
| 23 | `serveur/boucle_simulation.md` | 336 | Garder (renommer) | `server/simulation_loop.md` | D2 | oui |
| 24 | `serveur/decisions_server_v2.0.md` | 609 | Garder (déplacer). Retirer §11 « ordre d'implémentation » (numérotation 4.0 à 4.6 périmée) et §9 (suivi) | `protocol/decisions.md` | D4 (fait) | oui |
| 25 | `serveur/gestionnaire_parties.md` | 586 | Garder (renommer) | `server/game_manager.md` | D2 | oui |
| 26 | `serveur/gestionnaire_salons.md` | 521 | Garder (renommer, aligner les états avec `messages.py` : `PRET` et `TERMINE`) | `server/lobby_manager.md` | D2 puis D5 (fait) | oui |
| 27 | `serveur/mise_en_place_serveur.md` | 478 | Fusionner puis supprimer | dans les n° 22 et 24 | D4 (fait) | oui |
| 28 | `tests/tests_unitaires.md` | 223 | Garder (renommer, corriger les chemins périmés) | `tests/engine_tests.md` | D2 puis D7 (fait) | oui |
| 29 | `tests/vision_globale_tests.md` | 733 | Garder (renommer) | `tests/strategy.md` | D2 | oui |
| 30 | `todo/todo.md` | 581 | Scinder (voir §7), puis supprimer | voir §7 | D3 (fait) | oui |

## 7. Découpage de `todo.md` (réalisé en D3)

| Section de `todo.md` | Destination |
|---|---|
| §1 à 3, 6, 8, 9 (cible, rationnels, risques, décisions, conclusion) | `architecture/client_server.md` |
| §2.9 (mode triche) | `architecture/cheat_mode.md` |
| §4 (15 sujets de protocole, état) | `development/status.md` |
| §5 (périmètre par version) et §10 (étapes 0 à 9, avec tags git) | `development/roadmap.md` |
| §7 (organisation documentaire) | `development/docs_organization.md` |

Écarts avec le plan initial :

- §5 (périmètre par version) va dans `roadmap.md` plutôt que dans `client_server.md`, car il porte sur le calendrier.
- `docs_organization.md` est réécrit dès D3 (il reçoit le §7 ; l'ancienne arborescence cible, devenue fausse, est supprimée). D7 n'ajoutera que l'index `docs/README.md` et les en-têtes.
- Deux fichiers nouveaux : `archive/client_server_v1.md` (ancienne cible, avec bandeau) et `evolution/deployment.md` (Raspberry Pi, empaquetage Windows, évolutions, repris de l'ancien §10 et §12).
- Décisions de cadrage prises en D3 : le Solo reste sans serveur, et le premier duel est hébergé par le PC d'un joueur ; le serveur embarqué et le Raspberry Pi comme hôte V1 de l'ancienne cible sont écartés.
- Tableaux cassés (§2.6, §3, §6) corrigés ; doublons `- -` corrigés ; `evolution/server_evolution.md` §10 remplacé par un renvoi.

## 8. Références à mettre à jour

| Où | Référence |
|---|---|
| `src/aiematour/server/cli.py` (2 occurrences) | « étape 3 de docs/todo/todo.md » |
| `docs/serveur/architecture_serveur.md` | idem (message de `servir()`) |
| `docs/protocole/decisions_protocole_v1.0.md` | « étape 3 de `docs/todo/todo.md` » |
| `README.md` | tableaux « Documentation » (à remplacer par un lien vers `docs/README.md`) |
| `docs/architecture/architecture_client_serveur.md` | renvoi à `portage_web_solo.md` (n'existe pas) |

## 9. Problèmes relevés à traiter plus tard

- **Trois numérotations d'étapes** coexistent : `todo.md` §10 (la seule qui fait foi), `resource_suivi.md` (étapes 1 à 6, sections numérotées 3, 11, 16, puis 4) et `decisions_server_v2.0.md` §11 (4.0 à 4.6). Le renvoi vers une note en tête de `mise_en_place_serveur.md` (ancien `todo.md` §7) était cassé : `docs_organization.md` renvoie désormais vers `archive/client_server_v1.md` §13.
- **Arborescence périmée** dans `architecture_client_serveur.md` (`ia.py`, `config.py`, `embarque.py`, `etat_client.py`).
- **Tests de contrat absents** : `vision_globale_tests.md` signale l'absence de `tests/commun/test_messages.py` et `test_protocole.py`. C'est un manque réel, à traiter en `feat_protocol_v1`, pas en documentation.
- **Écart de 10 s / 60 s** (`todo.md` §4, point 11) : la doc suspend la simulation dès la déconnexion et abandonne après 60 s, `GestionnaireParties` laisse tourner 10 s.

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
