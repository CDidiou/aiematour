# État du projet

Ce document est l'unique référence de l'état constaté du projet. Il distingue l'objectif décidé, sa réalisation dans le code et sa validation. Une fonctionnalité implémentée n'est pas considérée comme validée tant que les tests ou essais prévus n'ont pas été exécutés.

## Synthèse

| Élément | État connu | Commentaire |
|---|---|---|
| V1 — jeu solo contre l'IA | Réalisée | Le mode solo est la base fonctionnelle à préserver. |
| V2 — démonstrateur de duel LAN | En cours | C'est la priorité actuelle. |
| Préparation des contrats (étape 0) | Référencée dans la roadmap | Les validations effectives doivent être confirmées avant clôture. |
| Abstraction de partie et intégration réseau (étape 1) | Réalisée selon le suivi de réalisation | Le parcours utilisateur complet de salon reste distinct. |
| Parcours complet du duel (étape 2) | Implémenté ; essai deux machines (2.6) à réaliser | Hébergement, jonction, salon, partie, retour au salon, états de connexion : codés et testés en boucle locale (voir `docs/testing/lan-trial.md` pour l'essai restant). |
| Durcissement V2 (étape 3) | Tests automatisés écrits et exécutés ; vérification non terminée | Voir « Étape 3 : tests automatisés » ci-dessous. Essai LAN hors cas nominal et écart de processus orphelin restants. |

## Points de validation de la V2

La livraison ne peut être déclarée terminée qu'après vérification des points suivants :

- création d'un salon par un joueur et jonction par un second joueur invité ;
- déroulement complet d'une partie à deux joueurs ;
- affichage cohérent des résultats et des refus métier ;
- suspension, reprise et expiration après déconnexion ;
- cohérence des séquences, snapshots et mécanismes de resynchronisation ;
- absence de régression du mode solo ;
- tests automatisés nécessaires passants ;
- essai réel sur deux machines physiques du même réseau local.

## Étape 3 : tests automatisés

Exécution du 19 décembre 2026 sur l'archive fournie, Python 3.13, boucle locale : `PYTHONPATH=src python -m pytest -q` donne 1 333 réussis, 1 échec attendu (voir ci-dessous) et 1 échec préexistant. Les 45 tests ajoutés pour l'étape 3 passent, sur trois exécutions consécutives pour les deux fichiers temps réel. Les 1 289 tests déjà présents avant l'ajout, y compris le moteur et le solo, passent toujours, à l'exception du test d'environnement signalé ci-dessous.

| Travail de l'étape 3 | Couverture automatisée |
|---|---|
| Déconnexion, suspension, reprise, expiration | Bornes exactes du délai, coupures répétées, deux joueurs absents, coupure courte et longue sur duels réels (`test_hardening_reconnection.py`, `test_lan_hardening_live.py`). |
| Perte de l'hébergeur | Fermeture de l'application hôte et serveur tué : l'invité voit la session se fermer avec un message, aucune migration, aucun processus restant. |
| Séquences, snapshots, resynchronisation, actions non autorisées | Rafale de `resync_request`, tiers identifié, pose hors zone, actions mal formées, message trop gros (`test_hardening_protocol.py`). |
| Arrêts et erreurs serveur | Arrêt en pleine partie, configuration refusée, port occupé, fin normale de l'application hôte (`test_lan_hardening_live.py`). |
| Non-régression moteur et solo | Suite existante inchangée et réexécutée. |

Écarts constatés :

- **Serveur local orphelin après arrêt brutal de l'application hôte.** Si l'application est tuée (kill -9, plantage), le serveur qu'elle a lancé continue d'écouter : seule la fin normale est couverte par le nettoyage de sortie. Vérifié à la main et consigné par un test en échec attendu strict. Le critère de sortie « sans processus orphelin côté client local » n'est donc tenu que pour les arrêts ordinaires ; il faut soit traiter l'écart, soit l'accepter explicitement dans `decisions.md`.
- **Attente de l'hôte quand son propre serveur meurt.** La session hôte ne surveille pas le processus : elle ne s'arrête que lorsque sa liaison épuise sa fenêtre de reprise (60 s par défaut). Les tests réduisent ce délai ; l'effet visible pour un joueur n'a pas été mesuré avec la valeur par défaut.
- **Test préexistant en échec :** `test_theme_classic_livre_avec_le_projet_se_charge`, car le dossier `resources/themes` est absent de l'archive fournie. Sans rapport avec le duel ; à revérifier sur le dépôt complet.

Restent à faire pour clore l'étape : l'essai sur deux machines physiques incluant au moins un scénario hors cas nominal, et l'arbitrage de l'écart ci-dessus. L'étape n'est pas déclarée terminée.

## Limites de l'état documenté

Les anciens relevés de tests, nombres de tests, dates de vérification, inventaires de classes et listes détaillées de tâches ne constituent pas une preuve d'état actuel et ne sont pas reconduits ici. Les résultats doivent être actualisés à partir d'une exécution réelle de la suite et des essais d'acceptation avant toute annonce de validation.
