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
| V3 — client pur et serveur indépendant | En cours : étapes 1 et 2 validées par le porteur ; étape 3 implémentée, essais manuels à faire | Le client peut créer un salon solo sur un serveur indépendant, se déclarer prêt automatiquement et jouer via `PartieReseau`. Tests unitaires et intégration réelle en boucle locale exécutés ; reste à vérifier la suite complète, les statistiques et l'essai utilisateur sur les postes cibles. Voir « V3 — suivi » ci-dessous. |

## Clôture de la V2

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

## V3 — suivi

### Étape 0 : état des lieux (20 décembre 2026)

Exécution sur l'archive fournie, sous Linux, Python 3.13, en boucle locale ; Windows n'a pas été essayé. 1 349 tests collectés : 1 347 réussis, 1 échec (`test_theme_classic_livre_avec_le_projet_se_charge`, car `resources/themes` est absent de l'archive) et 1 échec attendu (serveur orphelin, écart accepté dans `decisions.md`). Ce relevé remplace celui de 1 333 réussis cité plus bas, qui ne correspondait pas à l'archive.

Solo côté serveur, constaté sur un vrai serveur et un client WebSocket en boucle locale : salon `solo` créé, partie démarrée au message `pret`, pose acceptée, IA du camp B active en moins de 12 secondes, snapshots à 20 par seconde, difficulté `cheat` refusée (`triche_interdite`) tant que le serveur ne l'autorise pas, abandon suivi de `partie_finished`, salon solo fermé. Le serveur annonce `triche_autorisee` à la connexion.

Écarts relevés, traités à l'étape 1 : le port 0 était refusé par la configuration ; le journal affichait le port demandé et non le port réel ; aucun arrêt automatique n'existait.

### Étape 1 : partie serveur (20 décembre 2026)

Réalisé et testé :

- port 0 accepté, port réel annoncé (journal et rappel `pret`) ;
- arrêt automatique configurable (`idle_shutdown_min`, `max_lifetime_min`, options `--inactivite-min` et `--duree-max-min`), désactivé par défaut ; l'inactivité se mesure en l'absence de toute connexion, y compris si personne ne s'est connecté depuis le démarrage ;
- commande `aiematour-serveur-solo` (ou `python -m aiematour.server.solo`) : écoute sur la boucle locale, port 8766 puis repli sur un port libre s'il est occupé, console ouverte avec l'adresse et le port, arrêt après 60 minutes sans connexion.

Vérifié : suite complète à 1 389 réussis, 1 échec (thème, voir ci-dessus) et 1 échec attendu (serveur orphelin). Essais réels du programme solo : bandeau affiché, repli de port quand 8766 est occupé, arrêt constaté à 60 secondes avec `--inactivite-min 1`, partie solo démarrée contre le programme. Non vérifié : Windows (console, fermeture de la fenêtre, code d'erreur d'un port occupé) et essai sur vos machines.

La partie client de l'étape 1 est maintenant implémentée : `JOUER` demande adresse et port (valeurs solo `127.0.0.1:8766`), crée un salon solo et se déclare prêt automatiquement ; un échec de connexion indique de lancer `aiematour-serveur-solo`. Les préférences solo sont mémorisées séparément du duel. Les résultats `partie_finished` alimentent des agrégats locaux dans `statistiques_solo.yaml`. Des scripts `scripts/lancer_serveur_solo.sh` et `.bat` facilitent le démarrage.

Validation automatisée effectuée par groupes (Python 3.13, Linux) :

- tests unitaires : 615 réussis ; 1 échec préexistant car `resources/themes/classic.toml` et le répertoire `resources/themes` sont absents de l'archive ;
- intégration client : 95 réussis, 4 ignorés ;
- intégration client/serveur : 146 réussis, 2 ignorés ; inclut un vrai serveur WebSocket local, création automatique du salon solo, apparition de soldats IA du camp B, livraison de `partie_finished` et cumul des statistiques locales ;
- intégration serveur (CLI) : 22 réussis ;
- intégration serveur (moteur) : 219 réussis ;
- intégration serveur (réseau) : 225 réussis, 1 ignoré ;
- tests d'architecture : 8 réussis.

Soit 1 330 réussites, 7 tests ignorés et le seul échec connu lié au contenu `resources/themes` manquant. L'exécution monolithique `pytest -q` dépasse la limite d'exécution de cet environnement ; les groupes ci-dessus ont été exécutés séparément. Un défaut de compatibilité WebSocket (`legacy=True`) a été corrigé après l'essai réel. Les cas de difficulté/triche en bout en bout, l'essai sur les postes cibles et la vérification Windows des scripts restent à faire ; l'étape n'est pas encore déclarée terminée.

### Étape 1 : correctifs du salon solo (20 décembre 2026)

- Le salon solo n'est plus fermé par le serveur en fin de partie : il repasse en `attente` (comme le duel) et son joueur en est informé.
- Côté client, quitter ou terminer une partie solo ramène au salon ; le bouton `Jouer` relance une partie sans repasser par le menu. L'auto-« prêt » n'a lieu qu'à la première entrée dans le salon, une fois celui-ci affiché.
- Les statistiques solo sont enregistrées à la fin de chaque partie (et non plus une seule fois à la fermeture).

Validé par groupes (Linux, Python 3.13) : tous les tests passent, hors l'échec connu du thème `classic` absent de l'archive. Non vérifié : essai manuel avec fenêtre graphique et Windows.

### Étape 1 : validation utilisateur (20 décembre 2026)

Essai du solo sous Windows par le porteur : parcours solo conforme après correction du salon. Suite complète exécutée sous Windows : 1 394 réussis, 11 ignorés, 1 xfail.

## V3 — étape 2 (menu en écrans Pygame-ce)

Découpage retenu avec le porteur : lot 1 (socle d'écrans, accueil, saisie, session dans une seule fenêtre), lot 2 (duel et salon), lot 3 (cartes, réglages, retrait de Tkinter et du sous-processus).

### Lot 1 (20 décembre 2026)

Réalisé : `Application` (fenêtre et boucle uniques, navigation par écrans), `EcranAccueil`, `EcranSaisie` (pseudo, adresse, port, difficulté du solo), `EcranSession` (extrait de `executer_duel`, partagé avec le processus de jeu historique), composants bouton et champ de texte. Comme les écrans de salon et de partie existaient déjà, l'accueil ouvre aussi `HÉBERGER` et `REJOINDRE` dans la même fenêtre. `CARTES` et `RÉGLAGES` sont inactifs ; le menu Tkinter reste lançable par `--menu-tk`.

Validé (Linux, Python 3.13, pilote vidéo SDL factice) : 19 nouveaux tests d'application, suites unitaire, architecture, client, client/serveur et serveur sans régression (hors l'échec connu du thème), ruff et mypy sans erreur. Non vérifié : essai à l'écran avec le thème réel et sous Windows (le dossier `resources/themes` est absent de l'archive), essai du duel sur deux machines avec ce menu.

Correctif de palette (essai du porteur) : les écrans du menu Pygame n'utilisent plus les couleurs `[menu]` du thème, jugées trop vives (boutons roses, fond vert). Ils reprennent la palette sobre des écrans de session : fond sombre, boutons secondaires discrets, un seul accent bleu pour l'action principale. La section `[menu]` reste celle du menu Tkinter historique.

### Lot 3 (20 décembre 2026)

Réalisé : écrans `EcranCartes` (catalogue des six personnages) et `EcranReglages` (thème, difficulté, enregistrement dans les préférences), activés sur l'accueil. Retirés : le menu Tkinter (`client/menu/`), l'option `--menu-tk`, le sous-processus de jeu (`--aiematour-jeu`, `executer_duel`, `main_duel`, `arguments_duel`, `commande_jeu`) et les adaptateurs Tkinter de ressources avec leurs tests. Le parcours (accueil, solo, duel, salon, cartes, réglages, résultat) s'exécute dans une fenêtre et un processus uniques, sans Tkinter.

Restent pour clore l'étape 2 : l'essai sur deux machines du même réseau local avec ce menu, et l'essai à l'écran avec le thème réel (Windows). L'étape n'est pas déclarée terminée. Le chemin local historique du solo (`game.main`, `PartieLocale`) et l'hébergement par le client (`ServeurLocal`, `--aiematour-serveur`) relèvent de l'étape 3.

L'essai sur deux machines du même réseau local avec le menu Pygame a été fait par le porteur (20 décembre 2026) : « ça fonctionne ». Les critères de sortie de l'étape 2 sont donc remplis.

## V3 — étape 3 (retrait de l'hébergement par le client)

### Réalisation (20 décembre 2026)

Décisions prises avec le porteur : un seul bouton de duel, et suppression du solo local avec ses tests.

Réalisé :

- le client ne lance plus aucun sous-processus serveur : `client/local_server.py`, `client/hebergement.py` et le marqueur `--aiematour-serveur` de `client/__main__.py` sont supprimés ; `SessionDuel` perd la phase de démarrage, `heberger`, `rejoindre`, `est_hote` et `adresse_partage` ;
- un seul parcours de duel (`SessionDuel.duel`, bouton « DUEL EN RÉSEAU LOCAL » de l'accueil, pseudo + adresse + port) : lister les salons, rejoindre le duel ouvert au plus petit identifiant, sinon créer le sien ; seul dans son salon, le joueur relit la liste toutes les 2 secondes et, si un salon rival d'identifiant plus petit apparaît, quitte le sien pour le rejoindre (deux recherches simultanées convergent) ; un duel rempli entre-temps relance la recherche (3 essais) ;
- le solo local est supprimé : `client/local_game.py` (`PartieLocale`), `game.main`, `executer_boucle`, `selectionner_regles`, l'option `--difficulty` et leurs tests ; `client/game.py` ne garde que la fenêtre, le son de fin et la musique ;
- les exceptions d'architecture du client (`EXCEPTIONS_CLIENT`) disparaissent : le client n'importe plus rien du serveur ;
- les tests de bout en bout lancent le serveur par un utilitaire de test (`tests/support/network/serveur_processus.py`), comme le ferait l'utilisateur ; l'écart « serveur orphelin » (échec attendu) disparaît avec l'hébergement par le client ;
- documentation alignée : `decisions.md`, `network/architecture.md`, `deployment/deployment.md`, `architecture/target.md`, `architecture/current.md`, `client/menu.md`, `client/interaction.md`, `testing/`, `README.md`.

Vérifié (Linux, Python 3.13, pilote vidéo SDL factice) : suite complète, 1 327 réussis et le seul échec connu (thème `classic`, `resources/themes` absent de l'archive) ; mypy sans erreur sur les 62 fichiers de `src`. Un test existant (`test_network_graphics_loop`) cliquait en coordonnées absolues pour le camp B ; il clique maintenant dans le repère du joueur (terrain retourné), ce qui est le comportement réel.

Non vérifié : essai manuel du duel avec le nouveau parcours sur deux PC, essai du solo sous Windows après retrait du chemin local, essai à l'écran avec le thème réel. L'étape n'est pas déclarée terminée tant que ces essais ne sont pas faits.

Note : la documentation cite `scripts/lancer_serveur_solo.sh` et `.bat`, absents de l'archive fournie.
