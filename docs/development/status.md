# Suivi des sujets ouverts

- **Statut :** En cours (tableaux à tenir à jour à chaque décision)
- **Domaine :** Protocole (§1 à §3) et ressources du client (§4)
- **Dernière vérification :** 2026-12-13
- **Documents associés :** `protocol/decisions.md`, `protocol/specification.md`, `protocol/implementation.md`, `development/roadmap.md` (étape 2), `resources/architecture.md`

## 1. Objet

Quinze sujets de protocole devaient être tranchés avant de considérer le contrat réseau comme figé. Beaucoup l'ont été depuis dans `protocol/decisions.md` ; la liste d'origine (`archive/protocol_decisions_v1.0.md` §9) n'en tient pas compte. Le tableau ci-dessous donne l'état.

Ce document suit aussi, en §4, le chantier ressources et thèmes du client.

Légende : **Décidé** = règle écrite dans un document de référence ; **Partiel** = une partie est décidée, le reste est nommé ; **Ouvert** = rien d'arrêté. « Code à aligner » signale une décision documentée dont `messages.py` ou `protocole.py` ne reflète pas encore le contenu.

## 2. État des sujets

| # | Sujet | Statut | Référence | Reste à faire |
|---|---|---|---|---|
| 1 | Cycle de vie d'une connexion, d'une session, d'un salon et d'une partie | Décidé | `protocol/decisions.md` §2 et §3 | — |
| 2 | Cardinalités : salons par joueur, joueurs par salon, spectateurs | Ouvert | `server/lobby_manager.md` §5.3 (« pas de politique générale de capacité ») | Proposition V1 : 2 places, un salon par joueur, pas de spectateur |
| 3 | États d'un salon et transitions | Partiel | `protocol/decisions.md` §2 (`attente`, `en_cours`, `ferme`) | `server/lobby_manager.md` est aligné sur `attente` / `en_cours` / `ferme` (D5). Transitions exceptionnelles (départ d'un joueur « prêt », connexion perdue avant le lancement) à spécifier |
| 4 | Contenu de `hello`, `welcome`, `connexion`, `connecte` | Décidé, aligné | `protocol/decisions.md` §4 et §11 | Vérifié dans `messages.py` ; reste à couvrir par des tests de contrat (étape 2) |
| 5 | Jetons : format, portée, durée de vie, révocation | Partiel | `protocol/decisions.md` §5 (reprise sous 60 s, deux connexions sur un même jeton) ; `server/game_manager.md` §5.1 (`secrets.token_urlsafe(32)` pour `owner_token`) | Format des jetons joueur, révocation explicite, durée au-delà du délai de reprise |
| 6 | Payloads de chaque commande et notification | Partiel | `protocol/implementation.md` §3 (modèles typés) ; `protocol/specification.md` §15 | Typer `game_event.data`, `statistiques`, valeurs de `mode` et `difficulte`, motifs de `reason` (étape 2) |
| 7 | Séquencement, doublons, trous de séquence | Décidé | `protocol/decisions.md` §6 et §7 | — |
| 8 | Sémantique du `tick` et moment d'application des actions | Décidé | `protocol/decisions.md` §6 ; `server/simulation_loop.md` | — |
| 9 | Contenu d'un snapshot et resynchronisation | Décidé, aligné | `protocol/decisions.md` §8 (pas de type `resync`) | `resync_request` est le message client légitime ; aucun modèle `Resync` côté serveur (réponse par `snapshot`). Reste à couvrir par des tests de contrat (étape 2) |
| 10 | Catalogue des erreurs et conséquences sur la connexion | Ouvert | `protocol/specification.md` §13.2 et §15, `protocol/implementation.md` §6.3 (base de travail) | Catalogue complet, distinction `error` / `refus` |
| 11 | Heartbeat, délais, reconnexion, abandon | Partiel | `protocol/decisions.md` §5 (60 s) ; types `ping` / `pong` existants | Intervalle et délai d'expiration du heartbeat. Écart à résoudre : la doc suspend la simulation dès la déconnexion et abandonne la partie après 60 s, alors que `GestionnaireParties` laisse tourner la simulation 10 s (`pause_sans_connexion_secondes`) |
| 12 | Compatibilité entre versions | Décidé pour la V1 | `protocol/decisions.md` §4 (version incompatible : `version_acceptee = false`, puis fermeture) | Stratégie d'évolution après la 1.0, hors périmètre V1 |
| 13 | Tests de contrat | Ouvert | `archive/protocol_decisions_v1.0.md` §9 | Livrable de l'étape 2 : messages valides, invalides, transitions |
| 14 | Résultats classés, invités, solo | Partiel | `architecture/client_server.md` §2.8 et §5 | Statistiques d'un invité « sauf politique explicite » ; conservation des statistiques solo (décision produit) |
| 15 | Autorisation du mode triche | Partiel | `architecture/cheat_mode.md` ; solo implémenté (`game.cheat`, contrôle dans `GestionnaireParties`) | Modalités réseau proposées, à valider : `triche_autorisee` dans `config_server.yaml` annoncé dans `welcome`, `cheat_mode` demandé à la création du salon et figé ensuite, pause réservée au propriétaire, option refusée dès qu'un salon compte deux humains |

## 3. Bilan

6 sujets décidés, 6 partiels, 3 ouverts. Le travail restant se concentre sur les points 6, 10 et 13 (étape 2) et sur les arbitrages 2, 3, 5, 11, 14 et 15.

Ces décisions doivent être reportées dans les documents de référence du protocole et accompagnées de tests (règle de mise à jour : `development/docs_organization.md`).

## 4. Ressources et thèmes du client

Conception : `resources/architecture.md`. Ce tableau remplace l'ancien suivi des ressources (étapes 1 à 6, dernier test daté du 08/12/2026) ; l'état ci-dessous a été relevé dans le code, pas repris des anciennes cases.

| Étape d'origine | État | Constat dans le code | Reste à faire |
|---|---|---|---|
| 1. Socle des thèmes | Fait | `theme.py`, `chargeur_theme.py`, tests dans `tests/resources/` (chemins, liens symboliques, six images obligatoires) | Exécuter Ruff sur le paquet ; évaluer la course entre validation et ouverture d'un fichier (faible priorité) |
| 2. Gestionnaire central | Implémenté, test manquant | `GestionnaireRessources` (`image`, `police`, `son`, `precharger`, `fermer`), `ChargeurRessources`, adaptateurs Pygame et Tkinter | **Aucun test du gestionnaire** dans `tests/resources/` (le chargeur est testé) : écrire `test_gestionnaire.py` (caches, préchargement, fermeture idempotente, refus après fermeture) |
| 3. Intégration du menu Tkinter | Partielle | `client/menu/menu.py` construit le gestionnaire et dérive sa palette du thème (`_palette_menu`) | Vérifier les styles encore codés en dur. Le menu sera remplacé par un menu Pygame à l'étape 6 de la roadmap |
| 4. Intégration du jeu Pygame | Partielle | `client/jeu.py` crée le gestionnaire ; `client/affichage.py` lit le thème mais garde des couleurs de repli (`defaut=`) | Retirer ou justifier les couleurs de repli ; intégrer les sons du jeu |
| 5. Thèmes multiples | Non commencé | Un seul thème (`resources/themes/classic.toml`) ; sélection par `display.theme` | Deuxième thème (idées de palettes : `archive/ui_notes.md`), test de changement au redémarrage |
| 6. Packaging | Non vérifié | Aiguillage `--aiematour-jeu` dans `client/__main__.py` pour l'exécutable | Inclusion de `resources/`, chemins sous PyInstaller, lancement depuis un autre répertoire (`evolution/deployment.md`) |
| (hors étapes) | À faire | `client/resolution.py` : résolution logique du terrain | Revoir le nom des constantes (taille physique ou logique) |
