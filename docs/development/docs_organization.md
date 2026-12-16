# Organisation de la documentation

- **Statut :** Référence
- **Domaine :** Documentation
- **Dernière vérification :** 2026-12-15
- **Documents associés :** `README.md` (index documentaire), navigation MkDocs (configuration)

## 1. Nommage

- Dossiers et noms de fichiers en anglais, en `snake_case` ; le contenu peut rester en français.
- Un sujet possède un document de référence clairement identifié.
- Les documents spécialisés (`architecture/`, `protocol/`, `server/`, `client/`, `engine/`) décrivent les contrats et conceptions techniques de leur domaine.

## 2. Documents de pilotage du développement

| Sujet | Document de référence | Responsabilité |
|---|---|---|
| Ambition, périmètre produit et versions fonctionnelles | `development/vision.md` | Pourquoi et quoi construire à long terme |
| Ordre des chantiers, dépendances, critères de sortie et tags Git | `development/roadmap.md` | Quand et dans quel ordre réaliser |
| Arbitrages actés et invariants fonctionnels/techniques | `development/decisions.md` | Ce qui est décidé et normatif pour le projet |
| Propositions et études d’évolutions futures | `evolution/evolution_*.md` | Ce qui est exploré, proposé ou reste à arbitrer |
| État du code, des tests et écarts constatés | `development/status.md` | Ce qui est effectivement implémenté et vérifié |
| Règles d’organisation documentaire | `development/docs_organization.md` | Comment maintenir la documentation |

## 3. Références techniques spécialisées

| Sujet | Document de référence | Documents liés |
|---|---|---|
| Architecture client / serveur / moteur | `architecture/client_server.md` | `architecture/overview.md`, `architecture/engine.md` |
| Mode triche | `architecture/cheat_mode.md` | `development/decisions.md`, `development/status.md` |
| Règles du jeu, niveaux, personnages, IA | `engine/rules.md` | `engine/levels.md`, `engine/characters.md`, `engine/ai.md` |
| Enveloppe, messages et conventions applicatives | `protocol/specification.md` | `protocol/implementation.md` |
| Décisions de cycle de vie, handshake, jetons, séquences, actions et synchronisation | `development/decisions.md` | `protocol/specification.md`, `protocol/implementation.md` |
| Implémentation des modèles et codec | `protocol/implementation.md` | `protocol/specification.md`, `development/status.md` |
| Composants serveur et transport | `server/architecture.md` | `server/game_manager.md`, `server/lobby_manager.md`, `server/simulation_loop.md` |
| Salons | `server/lobby_manager.md` | `development/decisions.md` |
| Sessions et parties | `server/game_manager.md` | `development/decisions.md` |
| Horloge et ticks | `server/simulation_loop.md` | `protocol/websocket_asyncio.md` |
| Client et affichage | `client/display.md` | `resources/architecture.md`, `development/status.md` |
| Stratégie de tests | `tests/strategy.md` | `tests/engine_tests.md`, `development/status.md` |
| Évolution du serveur et déploiement | `evolution/server_evolution.md` | `evolution/android_deployment.md`, `evolution/deployment.md` |

## 4. Cycle de vie d’une proposition

1. Une idée ou un besoin non arbitré est documenté dans `evolution/evolution_*.md`.
2. L’étude expose le périmètre, les alternatives, les impacts, les risques et les questions ouvertes.
3. Un arbitrage explicite est pris. Les règles et invariants retenus sont transférés dans `development/decisions.md`.
4. Les travaux retenus sont inscrits dans `development/roadmap.md`, avec dépendances, critères de sortie et tag Git si pertinent.
5. L’implémentation et les tests sont suivis dans `development/status.md`.
6. L’étude reste utile comme historique de conception ; elle indique les décisions issues de l’arbitrage et ne fait plus autorité sur les règles actées.

La vision (`vision.md`) fixe la direction produit. Elle n’est pas réécrite à chaque tâche technique.

## 5. Règles de cohérence

- Ne pas dupliquer une règle normative : la documenter dans son document de référence et y renvoyer depuis les autres.
- Une décision actée peut évoluer, mais seulement par un nouvel arbitrage explicite.
- Une proposition d’évolution ne modifie pas implicitement les décisions existantes.
- L’état du code ne constitue pas une décision ; un écart entre décision et code est suivi comme travail restant.
- La roadmap ne doit pas présenter une piste non arbitrée comme un engagement.
- Les versions fonctionnelles ne sont pas des numéros d’étapes techniques.

## 6. En-tête des documents de référence

```text
# Titre du document

- Statut : Référence / En cours / Étude / Historique
- Domaine : Produit / Développement / Client / Serveur / Protocole
- Dernière vérification : AAAA-MM-JJ
- Documents associés : liens éventuels
```

## 7. Construction du site documentaire

```bash
mkdocs build --strict
```

Le dossier `site/` est généré et doit rester ignoré par Git.
