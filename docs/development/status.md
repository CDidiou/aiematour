# État du projet

Ce document est l'unique référence de l'état constaté du projet. Il distingue l'objectif décidé, sa réalisation dans le code et sa validation. Une fonctionnalité implémentée n'est pas considérée comme validée tant que les tests ou essais prévus n'ont pas été exécutés.

## Synthèse

| Élément | État connu | Commentaire |
|---|---|---|
| V1 — jeu solo contre l'IA | Réalisée | Le mode solo est la base fonctionnelle à préserver. |
| V2 — démonstrateur de duel LAN | Close (19 décembre 2026) | Clôture par arbitrage du porteur, avec écarts acceptés dans `decisions.md`. Voir « Clôture de la V2 » ci-dessous. |
| Préparation des contrats (étape 0) | Référencée dans la roadmap | Pas de vérification dédiée consignée ici ; couverte par la clôture de la V2. |
| Abstraction de partie et intégration réseau (étape 1) | Réalisée selon le suivi de réalisation | Le parcours utilisateur complet de salon est couvert par l'étape 2. |
| Parcours complet du duel (étape 2) | Réalisée ; essai sur deux PC effectué | Hébergement, jonction, salon, partie, retour au salon, états de connexion : testés en boucle locale, puis essayés sur deux PC du même réseau local. |
| Durcissement V2 (étape 3) | Tests automatisés exécutés ; clôturée avec écarts acceptés | Voir « Étape 3 : tests automatisés » ci-dessous. Essai LAN hors cas nominal non consigné ; écart de processus orphelin accepté. |
| V3 — client pur et serveur indépendant | Décidée, non commencée | Voir `decisions.md` et `roadmap.md`. |

## Clôture de la V2

Constat du 19 décembre 2026, rapporté par le porteur du projet : essai sur deux PC du même réseau local. Le serveur a été lancé sur le premier PC avec le bouton « héberger une partie ». Le jeu fonctionne.

Non consigné à ce jour : le détail du déroulé (version des machines, système d'exploitation, adresse utilisée) et tout scénario hors cas nominal (déconnexion, fermeture de l'hôte). Le fichier `docs/testing/lan-trial.md`, cité par `testing.md`, n'est pas présent dans l'archive examinée.

Points de validation de la V2 :

| Point | État |
|---|---|
| Création d'un salon et jonction par un second joueur invité | Constaté lors de l'essai sur deux PC |
| Déroulement complet d'une partie à deux joueurs | Constaté lors de l'essai sur deux PC (« le jeu fonctionne », détail non consigné) |
| Affichage cohérent des résultats et des refus métier | Couvert par les tests automatisés ; non détaillé dans l'essai |
| Suspension, reprise et expiration après déconnexion | Couvert par les tests automatisés en boucle locale ; non essayé sur deux PC |
| Séquences, snapshots, resynchronisation | Couvert par les tests automatisés |
| Absence de régression du mode solo | Suite existante réexécutée (voir ci-dessous) |
| Tests automatisés nécessaires passants | 1 333 réussis ; 1 échec attendu (orphelin) et 1 échec préexistant (thème absent de l'archive) |
| Essai réel sur deux machines physiques du même réseau | Réalisé |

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

- **Serveur local orphelin après arrêt brutal de l'application hôte.** Si l'application est tuée (kill -9, plantage), le serveur qu'elle a lancé continue d'écouter : seule la fin normale est couverte par le nettoyage de sortie. Vérifié à la main et consigné par un test en échec attendu strict. Le critère de sortie « sans processus orphelin côté client local » n'est donc tenu que pour les arrêts ordinaires. L'écart est accepté explicitement dans `decisions.md` (clôture de la V2), le lancement du serveur par le client étant supprimé en V3.
- **Attente de l'hôte quand son propre serveur meurt.** La session hôte ne surveille pas le processus : elle ne s'arrête que lorsque sa liaison épuise sa fenêtre de reprise (60 s par défaut). Les tests réduisent ce délai ; l'effet visible pour un joueur n'a pas été mesuré avec la valeur par défaut.
- **Test préexistant en échec :** `test_theme_classic_livre_avec_le_projet_se_charge`, car le dossier `resources/themes` est absent de l'archive fournie. Sans rapport avec le duel ; à revérifier sur le dépôt complet.

L'essai sur deux machines physiques est réalisé, sans scénario hors cas nominal consigné. L'étape est close avec les écarts acceptés dans `decisions.md` (« Clôture de la V2 »).

## Limites de l'état documenté

Les anciens relevés de tests, nombres de tests, dates de vérification, inventaires de classes et listes détaillées de tâches ne constituent pas une preuve d'état actuel et ne sont pas reconduits ici. Les résultats doivent être actualisés à partir d'une exécution réelle de la suite et des essais d'acceptation avant toute annonce de validation.
