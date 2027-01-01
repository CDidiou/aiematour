# Documentation AieMaTour

Documentation du projet AieMaTour (La Bataille des Tours).

## Par où commencer

| Besoin | Document |
|---|---|
| Comprendre le projet | [`project/vision.md`](project/vision.md) |
| Comprendre l'architecture actuelle | [`architecture/current.md`](architecture/current.md) |
| Comprendre l'architecture visée | [`architecture/target.md`](architecture/target.md) |
| Connaître les travaux prévus | [`development/roadmap.md`](development/roadmap.md) |
| Connaître l'état réel du projet | [`development/status.md`](development/status.md) |
| Savoir quelles versions vont ensemble | [`development/versions.md`](development/versions.md) |
| Consulter les règles et l'équilibrage | [`game/rules.md`](game/rules.md), [`game/balance.md`](game/balance.md) |
| Comprendre le réseau et son protocole | [`network/architecture.md`](network/architecture.md), [`network/protocol.md`](network/protocol.md) |
| Écrire un client tiers (schémas, exemples, constantes) | dossier `contracts/` à la racine du dépôt |
| Comprendre les interactions du client | [`client/interaction.md`](client/interaction.md) |
| Comprendre les thèmes et ressources | [`resources/themes.md`](resources/themes.md) |
| Mode amusant et portraits | [`resources/portraits.md`](resources/portraits.md) |
| Comprendre la stratégie de validation | [`testing/testing.md`](testing/testing.md) |
| Construire et déployer l’application | [`deployment/deployment.md`](deployment/deployment.md) |

## Organisation documentaire cible

La documentation est organisée par domaines conceptuels, et non par modules ou classes Python.

| Domaine | Responsabilité |
|---|---|
| `project/` | Vision et périmètre du produit |
| `architecture/` | Architecture existante et architecture cible, clairement séparées |
| `game/` | Règles du jeu, équilibrage et intelligence artificielle |
| `network/` | Architecture des échanges et contrat du protocole |
| `client/` | Interaction et comportement visible du client Godot |
| `resources/` | Organisation et utilisation des thèmes et ressources |
| `deployment/` | Construction, installation et déploiement |
| `development/` | Roadmap, état d'avancement et décisions |
| `testing/` | Stratégie et procédures de validation |

Cette organisation constitue la structure documentaire de référence. Les documents décrivent les responsabilités et contrats, pas les détails des modules Python.

## Règles documentaires

1. **Une information, une référence.** Chaque règle, contrat ou description possède un seul emplacement de référence.
2. **Existant et cible sont séparés.** Une intention ne doit jamais être présentée comme une fonctionnalité disponible.
3. **Pas de documentation d'implémentation.** Les classes, attributs, méthodes et détails internes sont documentés dans le code, pas dans les pages du projet.
4. **L'état est centralisé.** Seul `development/status.md` décrit l'état réel d'avancement.
5. **La roadmap planifie.** `development/roadmap.md` décrit les objectifs, dépendances et critères de sortie, sans recopier les spécifications.
6. **Les décisions sont uniques et concises.** `development/decisions.md` conserve les arbitrages et leurs conséquences, pas les spécifications complètes.
7. **Les références croisées restent rares.** Un document doit être compréhensible de manière autonome ; un lien sert uniquement à accéder à un approfondissement ou à un contrat distinct.

## Principes de rédaction

- Décrire les responsabilités, règles métier, contrats, invariants et choix structurants.
- Ne pas recopier le code, les tests, les valeurs déjà définies dans une source de référence ou l'état d'avancement.
- Supprimer les historiques, propositions abandonnées et descriptions devenues obsolètes.
- Ne créer un document que si son sujet constitue un besoin de lecture autonome.
- Garder les documents aussi courts que possible sans perdre les informations nécessaires à la compréhension, à l'utilisation ou à l'évolution du système.

## Construction

```bash
mkdocs build --strict
```

Le site généré dans `site/` n'est pas une source documentaire et ne doit pas être versionné.
