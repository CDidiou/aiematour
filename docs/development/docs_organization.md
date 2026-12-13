# Organisation de la documentation

- **Statut :** Référence
- **Domaine :** Documentation
- **Dernière vérification :** 2026-12-13
- **Documents associés :** `docs/README.md` (index), `mkdocs.yml` (navigation)

## 1. Nommage

L'index de la documentation est `docs/README.md` ; le `README.md` de la racine n'en reprend que les points d'entrée.

- Tout ce qui est visible est en anglais : dossiers, noms de fichiers, libellés de navigation. Le contenu reste en français jusqu'à sa traduction.
- Noms de fichiers en `snake_case`, sans répéter le nom du dossier (le fichier est `rules.md` dans `engine/`, pas `engine_rules.md`).
- Le code garde ses noms actuels : leur renommage est un chantier séparé.

## 2. Documents de référence par sujet

Chaque sujet a **un seul document de référence**. Les autres documents qui en parlent le résument ou le citent, et ne le contredisent pas.

| Sujet | Document de référence | Documents liés |
|---|---|---|
| Cible, responsabilités client / serveur / moteur, décisions validées | `architecture/client_server.md` | `architecture/overview.md` (modules), `architecture/engine.md` (contrat du moteur) |
| Périmètre par version, ordre des étapes | `development/roadmap.md` | — |
| Sujets de protocole encore à trancher | `development/status.md` | — |
| Mode triche | `architecture/cheat_mode.md` | — |
| Règles du jeu, niveaux, personnages, IA | `engine/rules.md` | `engine/levels.md`, `engine/characters.md`, `engine/ai.md` |
| Enveloppe, messages, conventions applicatives | `protocol/specification.md` | `protocol/implementation.md` (modèles, codec, état de l'implémentation) |
| Règles du protocole : cycle de vie, handshake, reconnexion, séquences, actions, synchronisation | `protocol/decisions.md` | `archive/protocol_decisions_v1.0.md` (principes de départ ; `decisions.md` le complète et, en cas de recouvrement, le remplace) |
| Composants du serveur, transport WebSocket, modules cibles, état du code | `server/architecture.md` | `protocol/decisions.md` (règles de connexion, jetons, salons) |
| Salons | `server/lobby_manager.md` | — |
| Sessions et parties | `server/game_manager.md` | — |
| Horloge et ticks | `server/simulation_loop.md` | `protocol/websocket_asyncio.md` (modèle de threads : conclusion retenue en tête, à confirmer à l'étape 3) |
| Cible serveur et trajectoire | `evolution/server_evolution.md` | `evolution/android_deployment.md` (prototype et stratégie de portage), `evolution/deployment.md` (serveur dédié, empaquetage Windows) |
| Stratégie de tests | `tests/strategy.md` | `tests/engine_tests.md` (commandes et état de référence) |
| Client et ressources | `client/display.md` | `resources/architecture.md` (conception) ; suivi de l'avancement dans `development/status.md` §4 |

Documents historiques, à ne pas utiliser comme référence : `archive/resources_step2.md`, `archive/tkinter.md`, `archive/client_server_v1.md`, `archive/ui_notes.md`.

## 3. Numérotation des étapes

Seule celle de `development/roadmap.md` fait foi. Les mentions « étape 4 » ou « sous-étape 4.x » restantes (notamment dans `server/lobby_manager.md`) viennent de l'ancien plan de migration (`archive/client_server_v1.md` §13). Correspondance : l'ancienne 4.0 (gel du protocole) est l'étape 2 de la roadmap, les anciennes 4.1 à 4.6 sont l'étape 3.

## 4. Règle de mise à jour

Une décision est écrite d'abord dans son document de référence, puis reflétée dans les modèles et les tests. Un écart entre une décision et le code est un défaut à corriger, pas une règle à inventer. Éviter de maintenir plusieurs descriptions concurrentes d'une même règle.

## 5. En-tête des documents de référence

```text
# Titre du document

- Statut : Référence / En cours / Historique
- Domaine : Moteur / Client / Serveur / Protocole
- Dernière vérification : AAAA-MM-JJ
- Documents associés : liens éventuels
```

Les sections recommandées sont : Objectif, Périmètre, Description, État de l'implémentation, Évolutions prévues. Ce plan s'applique aux documents de référence, pas aux archives ni aux notes de décision.

## 6. Construction du site

`mkdocs.yml` définit la navigation (libellés en anglais). Toute page ajoutée doit figurer dans `nav` et dans `docs/README.md`. Contrôle avant chaque tag de documentation :

```bash
mkdocs build --strict
```

Le dossier `site/` est généré et ignoré par git. L'historique de la migration (audit, correspondance ancien/nouveau chemin) reste consultable dans les tags `feat_docs_audit` à `feat_docs_headers`.
