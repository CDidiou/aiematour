# Stratégie de test

La suite de tests protège les comportements observables, les contrats entre domaines et les invariants de l'application. Elle doit rester indépendante autant que possible des horloges réelles, du hasard global et des détails internes de l'implémentation.

## Périmètre de validation

La stratégie couvre les domaines suivants :

- **Jeu :** règles, états de partie, énergie, placements, déplacements, combats et conditions de fin.
- **IA :** décisions d'apparition, profils, budget énergétique, isolation entre parties et reproductibilité.
- **Simulation :** progression par ticks, ordre d'application des actions et cohérence temporelle.
- **Serveur :** isolation des parties, concurrence, cycle de vie des salons et parties, autorisations et gestion des connexions.
- **Réseau :** validation des messages, compatibilité de version, séquences, déduplication, sérialisation, snapshots, reconnexion et refus métier.
- **Configuration :** valeurs valides et invalides de la configuration du serveur, options de ligne de commande.

Le client Godot a ses propres tests, dans son dépôt.

## Niveaux de test

1. **Tests unitaires :** vérifier une règle ou une responsabilité isolée avec des dépendances contrôlées.
2. **Tests de contrat :** vérifier que deux domaines interprètent de la même façon les données et messages échangés.
3. **Tests d'intégration :** vérifier les interactions réelles entre serveur, moteur, configuration et clients de test.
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

## Exécution

Depuis la racine du dépôt, avec les dépendances de développement installées :

```bash
uv sync --group dev
uv run pytest -q
```

Pour cibler un domaine ou un fichier :

```bash
uv run pytest -q tests/unit/server
uv run pytest -q tests/integration/server
uv run pytest -q tests/unit/server/engine/test_ai.py
```

La suite complète est la vérification automatisée de référence. Un résultat ponctuel ne doit être publié comme état courant qu'après exécution sur la révision concernée ; le résultat et les écarts sont alors consignés dans `development/status.md`.

## Parties de bout en bout

`tests/support/network/client_test.py` fournit un client de test minimal : il parle le protocole, sans logique de jeu.

- `tests/integration/server/test_parties_reelles.py` : vrai serveur en sous-processus ; duel et revanche, plusieurs salons, code inconnu, arrêt du serveur, partie solo jusqu'à la victoire puis nouvelle partie ;
- `tests/integration/server/test_coupures_reelles.py` : le second joueur passe par `tests/support/network/tcp_proxy.py`, un relais TCP coupé puis rétabli ; reprise, coupures répétées, abandon après le délai, action renvoyée appliquée une seule fois, fin de partie pendant une coupure, serveur tué.

## Durcissement du duel LAN

- `tests/integration/server/network/test_hardening_reconnection.py` : bornes exactes de la fenêtre de reprise, coupures répétées qui ne s'additionnent pas, deux joueurs absents, purge complète, destruction de la partie abandonnée. Horloge simulée.
- `tests/integration/server/network/test_hardening_protocol.py` : actions non autorisées, rafale de `resync_request`, message trop gros, arrêt du serveur en pleine partie, expiration et reprise en temps réel. Utilise `ws_bench.py` et `live_server.py`.

Ces tests restent sur la boucle locale : ils ne remplacent pas l'essai sur deux machines, qui doit inclure au moins un scénario hors cas nominal.

## Accès Internet

`tests/unit/server/test_protection.py` couvre le limiteur de débit, l'origine d'une connexion et le code d'accès ; `tests/integration/server/network/test_protection_reseau.py` les vérifie sur de vraies sockets, le proxy étant simulé par son en-tête. Le vrai proxy, le certificat public et la box relèvent des essais manuels.

## Essais manuels

Les tests automatisés ne remplacent pas l'essai sur appareils réels. La validation doit notamment couvrir la création et la jonction d'un salon, une partie complète, les interruptions réseau, la reprise, la fin de partie et le mode solo.
