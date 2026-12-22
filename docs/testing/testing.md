# Stratégie de test

La suite de tests protège les comportements observables, les contrats entre domaines et les invariants de l'application. Elle doit rester indépendante autant que possible des horloges réelles, du hasard global et des détails internes de l'implémentation.

## Périmètre de validation

La stratégie couvre les domaines suivants :

- **Jeu :** règles, états de partie, énergie, placements, déplacements, combats et conditions de fin.
- **IA :** décisions d'apparition, profils, budget énergétique, isolation entre parties et reproductibilité.
- **Simulation :** progression par ticks, ordre d'application des actions et cohérence temporelle.
- **Serveur :** isolation des parties, concurrence, cycle de vie des salons et parties, autorisations et gestion des connexions.
- **Réseau :** validation des messages, compatibilité de version, séquences, déduplication, sérialisation, snapshots, reconnexion et refus métier.
- **Client :** commandes du joueur, présentation des états et résultats, comportement des parcours locaux et réseau.
- **Configuration et ressources :** valeurs valides et invalides, chargement des thèmes, chemins et ressources manquantes.

## Niveaux de test

1. **Tests unitaires :** vérifier une règle ou une responsabilité isolée avec des dépendances contrôlées.
2. **Tests de contrat :** vérifier que deux domaines interprètent de la même façon les données et messages échangés.
3. **Tests d'intégration :** vérifier les interactions réelles entre client, serveur, moteur, ressources et configuration.
4. **Tests d'acceptation :** vérifier les parcours visibles, notamment un duel complet entre deux clients.
5. **Essais manuels ciblés :** vérifier les aspects difficiles à automatiser, en particulier le comportement graphique et le réseau sur deux machines physiques.

## Invariants de qualité

- Toute règle métier nouvelle ou modifiée doit avoir des cas positifs et négatifs.
- Toute correction de défaut doit ajouter un test de non-régression.
- Les modifications du protocole doivent vérifier validation, sérialisation et désérialisation.
- Le hasard doit être contrôlé par une graine ou un générateur déterministe lorsque la reproductibilité est attendue.
- Les tests temporels privilégient les ticks déterministes ; le temps réel est réservé aux comportements qui le nécessitent réellement.
- Les tests de concurrence vérifient des invariants observables, sans supposer un ordre d'ordonnancement non garanti.
- Chaque test doit isoler son état mutable et ne pas dépendre de l'ordre d'exécution.
- Les tests graphiques et audio utilisent des doubles lorsque le rendu réel n'est pas l'objet du test.

## Exécution

Depuis la racine du dépôt, avec les dépendances de développement installées :

```bash
uv sync --group dev
uv run pytest -q
```

Pour cibler un domaine ou un fichier :

```bash
uv run pytest -q tests/server
uv run pytest -q tests/client
uv run pytest -q tests/server/engine/test_ai.py
```

La suite complète est la vérification automatisée de référence. Un résultat ponctuel ne doit être publié comme état courant qu'après exécution sur la révision concernée ; le résultat et les écarts sont alors consignés dans `development/status.md`.

## Duel LAN (étape 2)

- `tests/client/test_session_duel.py` : parcours de la session avec liaison, serveur et partie factices (`fake_duel.py`) ;
- `tests/client/test_ecrans_duel.py`, `test_cli_jeu.py`, `test_parametres_duel.py` : écrans, sortie de partie, arguments du processus de jeu, validation des saisies ;
- `tests/client/test_duel_reel.py` : deux sessions réelles contre un vrai serveur en sous-processus (boucle locale), jusqu'à l'arrêt du serveur ;
- les écrans Pygame sont testés sans fenêtre réelle (pilote vidéo SDL factice) ; le rendu avec le thème réel et l'essai sur deux machines suit `docs/testing/lan-trial.md`.

## Durcissement du duel LAN (étape 3)

Cas limites au-delà du parcours nominal de l'étape 2. Chaque fichier cible un des travaux de l'étape 3 de la roadmap :

- `tests/integration/server/network/test_hardening_reconnection.py` : bornes exactes de la fenêtre de reprise (dernière milliseconde, instant exact), coupures répétées qui ne s'additionnent pas, deux joueurs absents (le premier déconnecté perd), purge complète sans reste en mémoire, destruction de la partie abandonnée après sa conservation. Horloge simulée.
- `tests/integration/server/network/test_hardening_protocol.py` : actions non autorisées (tiers identifié, pose hors de sa zone, actions mal formées), rafale de `resync_request` (`seq` contigus, état courant), message au-delà de la taille maximale, arrêt du serveur en pleine partie (thread de simulation arrêté, plus rien n'écoute), expiration et reprise en temps réel. Utilise le banc `ws_bench` et, pour ce qui dépend du démarrage de production, `tests/support/network/live_server.py`.
- `tests/integration/client_server/test_lan_hardening_live.py` : deux `SessionDuel` réelles (Alice crée, Bob rejoint par le code) et un vrai serveur en sous-processus (fenêtre de reprise réduite à quelques secondes). Le serveur est lancé par `tests/support/network/serveur_processus.py` (comme le ferait l'utilisateur, indépendamment des clients). Bob passe par `tests/support/network/tcp_proxy.py`, un relais TCP coupé puis rétabli par le test. Couvre coupure courte puis reprise, coupure plus longue que le délai (abandon, session refusée, salon d'Alice) et processus serveur tué (les deux sessions se ferment, sans processus orphelin).

Le parcours d'un duel complet (deux joueurs qui cherchent en même temps convergent vers le même salon) est dans `tests/integration/client_server/test_live_duel.py`. L'ancien test d'« orphelin » (serveur lancé par le client) a disparu avec l'hébergement par le client.

Ces tests restent sur la boucle locale : ils ne remplacent pas l'essai sur deux machines, qui doit inclure au moins un scénario hors cas nominal.

## Limites et validation de la V2

Les tests automatisés ne remplacent pas l'essai d'acceptation sur deux machines physiques. La validation du duel doit notamment couvrir le parcours de création et de jonction d'un salon, une partie complète, les interruptions réseau, la reprise, la fin de partie et le maintien du mode solo.
