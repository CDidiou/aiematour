# Registre des décisions et suivi de leur réalisation

- **Statut :** Référence de suivi — décisions V1 actées ; réalisation et validation à suivre séparément
- **Domaine :** Protocole, serveur et ressources du client
- **Dernière vérification :** 2026-12-15
- **Documents associés :** `protocol/decisions.md`, `protocol/specification.md`, `protocol/implementation.md`, `protocol/websocket_asyncio.md`, `development/roadmap.md`, `resources/architecture.md`

## 1. Objet et règle de lecture

Les arbitrages fonctionnels et techniques des quinze sujets de protocole sont désormais **actés pour la V1**. Le présent document ne sert plus à rouvrir ces choix : il permet de suivre leur traduction dans la documentation, leur implémentation et leur couverture de tests.

Trois états doivent être distingués :

- **Décision actée** : le choix fonctionnel ou technique est fixé dans un document de référence.
- **Implémenté** : le code réalise ce comportement.
- **Testé** : des tests automatisés couvrent le comportement attendu.

Une décision actée n'implique donc pas que le code soit déjà aligné ni que les tests existent. Les éventuels écarts entre la décision et le code sont des travaux de réalisation, pas des décisions encore ouvertes.

Toute modification ultérieure d'une décision V1 doit faire l'objet d'une décision explicite et d'une mise à jour coordonnée de `protocol/decisions.md`, de la spécification, de l'implémentation et des tests concernés.

## 2. Décisions actées — les quinze sujets

| # | Sujet | Décision V1 | Référence principale | Réalisation / validation restante |
|---|---|---|---|---|
| 1 | Cycle de vie connexion, session, salon et partie | Actée | `protocol/decisions.md` §2 à §5 | Fait : `test_acceptance_lan.py` et tests de salons |
| 2 | Cardinalités des salons | Deux joueurs maximum par salon ; un seul salon actif par joueur ; aucun spectateur ; aucun troisième joueur | `protocol/decisions.md` §2 et §11.1 | Fait : `capacite_non_supportee`, troisième joueur refusé (`salon_complet`) |
| 3 | États et transitions des salons | États `attente`, `en_cours`, `ferme` ; transfert de propriété au joueur restant si le propriétaire quitte un salon en attente ; annulation du prêt à la déconnexion ; fermeture lorsque les deux joueurs ont quitté | `protocol/decisions.md` §2 et §11.1 | Fait : `test_lobby_manager.py` et tests réseau de salons |
| 4 | Handshake `hello`, `welcome`, `connexion`, `connecte` | Actée : version vérifiée au handshake ; refus et fermeture si incompatible ; connexion par création ou reprise ; nouveau jeton remis après reprise | `protocol/decisions.md` §4 | Fait |
| 5 | Jetons | Jetons opaques générés par `secrets.token_urlsafe(32)` ; un jeton de session par joueur ; jeton propriétaire distinct ; durée explicite ; révocation à la fermeture de session ; rotation après reconnexion réussie ; aucun jeton révoqué réutilisé ; reprise valable 60 s | `protocol/decisions.md` §5 et §11.2 | Fait côté serveur (rotation, expiration à 60 s, remplacement de connexion code 4001) ; jeton propriétaire distinct sans message réseau |
| 6 | Typage des payloads | Compléter les modèles Pydantic pour `game_event.data`, `statistiques`, `mode`, `difficulte` et `reason` ; modèles spécifiques par type d'événement ; codes `reason` stables | `protocol/decisions.md` §11.3 | Compléter les modèles et les tests |
| 7 | Séquencement et doublons | Actée | `protocol/decisions.md` §6 et §7 | Doublons testés ; trous de `seq` : côté client à venir |
| 8 | Tick et application des actions | Actée : simulation et séquencement des messages restent distincts ; application des commandes au tick défini | `protocol/decisions.md` §6 ; `server/simulation_loop.md` | Fait : `applied_tick` |
| 9 | Snapshots et resynchronisation | Actée : snapshot complet ; `resync_request` côté client, réponse par `snapshot`, sans message serveur `Resync` dédié | `protocol/decisions.md` §8 | Fait côté serveur ; critère 11 : moitié serveur seulement, la détection de trou de `seq` revient au client |
| 10 | Catalogue des erreurs | Trois catégories : erreur de protocole, refus métier, erreur serveur ; un refus métier ne ferme pas automatiquement la connexion ; une violation grave peut entraîner sa fermeture | `protocol/decisions.md` §11.4 | Catalogue des refus au §4.5 ; conséquences testées |
| 11 | Heartbeat, déconnexion, reconnexion et abandon | Suspension immédiate de la simulation dès la déconnexion ; partie conservée 60 s ; reprise avant expiration ; abandon à 60 s ; heartbeat distinct de l'activité métier et ne prolongeant pas seul le délai | `protocol/decisions.md` §5 et §11.2 | Fait : suspension immédiate, reprise, abandon à 60 s, déconnexion des deux joueurs |
| 12 | Compatibilité des versions | Pour la V1, version incompatible : `version_acceptee = false`, puis fermeture ; évolution postérieure à la 1.0 hors périmètre | `protocol/decisions.md` §4 | Fait |
| 13 | Tests de contrat | Tests indépendants du moteur pour messages valides/invalides, champs obligatoires/inconnus, types, limites, versions, séquences, transitions et sérialisation | `protocol/decisions.md` §11.5 | Fait |
| 14 | Résultats classés, invités et solo | Solo : statistiques locales ; duel entre joueurs identifiés : statistiques serveur ; duel invité : non classé, sans statistiques officielles ; triche : jamais classée | `protocol/decisions.md` §11.6 | Implémenter et tester la séparation des statistiques |
| 15 | Autorisation du mode triche | `features.cheat_mode` dans `config/serveur.yaml` (exposé sous le nom `triche_autorisee`), annoncé dans `welcome` ; choix à la création du salon, figé pour la partie ; refus avec deux joueurs humains ; pause réservée au propriétaire ; serveur seul autorisateur ; partie non classée irréversiblement | `protocol/decisions.md` §11.7 | Fait : `triche_interdite`, annonce dans `welcome` ; pause réseau non implémentée |

## 3. Choix de transport client/serveur

Le choix d'architecture est acté :

- **Serveur :** Python `asyncio` avec `websockets`.
- **Client :** bibliothèque indépendante du serveur ; un client synchrone, notamment `websocket-client`, reste acceptable si ses opérations sont isolées afin de ne jamais bloquer la boucle graphique Pygame. Un client asynchrone compatible peut également être retenu.
- `websocket-client` n'est pas une dépendance obligatoire du moteur ni du mode solo.
- `BoucleServeur` conserve son thread à 20 Hz ; les échanges avec la boucle `asyncio` passent par des snapshots indépendants et un transfert thread-safe, notamment `loop.call_soon_threadsafe`.

Référence : `protocol/decisions.md` §11.8 et `protocol/websocket_asyncio.md`.

## 4. Suivi de réalisation

Les points ci-dessous ne sont pas des arbitrages supplémentaires. Ils indiquent ce qui doit être fait pour rendre les décisions effectives.

### 4.1. Tests de contrat et de protocole

À couvrir :

- modèles de messages valides et invalides ;
- champs obligatoires, inconnus, types incorrects et valeurs hors limites ;
- versions incompatibles ;
- doublons et trous de séquence ;
- transitions de connexion ;
- sérialisation et désérialisation ;
- handshake, tick, snapshots et resynchronisation.

Fichiers prévus :

- `tests/commun/test_messages.py` ;
- `tests/commun/test_protocol.py`.

### 4.2. Déconnexion et reconnexion

À couvrir :

- suspension immédiate ;
- absence de progression du tick pendant la suspension ;
- reconnexion avant 60 secondes ;
- expiration et abandon à 60 secondes ;
- déconnexion des deux joueurs ;
- refus d'un ancien jeton révoqué ;
- heartbeat qui ne repousse pas indéfiniment l'échéance.

### 4.3. Placement différé

Le client programme une commande ; l'accusé de mise en file ne vaut pas acceptation du placement. Le résultat métier doit être communiqué après l'exécution effective de la commande, qu'elle soit acceptée ou refusée. Ce contrat doit être testé avant son intégration au transport réseau.

### 4.5. Codes de refus du serveur

Un `refus` ne ferme pas la connexion. Codes émis :

- identification : `non_identifie`, `deja_identifie`, `jeton_invalide` ;
- salons : `mode_invalide`, `deja_dans_un_salon`, `salon_introuvable`, `salon_complet`, `salon_solo_prive`, `pas_dans_un_salon`, `salon_non_disponible`, `capacite_non_supportee`, `triche_interdite`, `partie_en_cours` ;
- parties : `partie_non_demarree`, `partie_inconnue`, `action_id_reutilise` ;
- divers : `operation_non_supportee`.

### 4.4. Ressources du client

Le suivi détaillé des ressources et thèmes est conservé ci-dessous. Il relève du chantier client et ne modifie pas les décisions de protocole.

## 4. Ressources et thèmes du client

Conception : `resources/architecture.md`. Ce tableau remplace l'ancien suivi des ressources (étapes 1 à 6, dernier test daté du 08/12/2026) ; l'état ci-dessous a été relevé dans le code, pas repris des anciennes cases.

| Étape d'origine | État | Constat dans le code | Reste à faire |
|---|---|---|---|
| 1. Socle des thèmes | Fait | `theme.py`, `theme_loader.py`, tests dans `tests/resources/` (chemins, liens symboliques, six images obligatoires) | Exécuter Ruff sur le paquet ; évaluer la course entre validation et ouverture d'un fichier (faible priorité) |
| 2. Gestionnaire central | Implémenté, test manquant | `GestionnaireRessources` (`image`, `police`, `son`, `precharger`, `fermer`), `ChargeurRessources`, adaptateurs Pygame et Tkinter | **Aucun test du gestionnaire** dans `tests/resources/` (le chargeur est testé) : écrire `test_gestionnaire.py` (caches, préchargement, fermeture idempotente, refus après fermeture) |
| 3. Intégration du menu Tkinter | Partielle | `client/menu/menu.py` construit le gestionnaire et dérive sa palette du thème (`_palette_menu`) | Vérifier les styles encore codés en dur. Le menu sera remplacé par un menu Pygame à l'étape 6 de la roadmap |
| 4. Intégration du jeu Pygame | Partielle | `client/game.py` crée le gestionnaire ; `client/display.py` lit le thème mais garde des couleurs de repli (`defaut=`) | Retirer ou justifier les couleurs de repli ; intégrer les sons du jeu |
| 5. Thèmes multiples | Non commencé | Un seul thème (`resources/themes/classic.toml`) ; sélection par `display.theme` | Deuxième thème (idées de palettes : `archive/ui_notes.md`), test de changement au redémarrage |
| 6. Packaging | Non vérifié | Aiguillage `--aiematour-jeu` dans `client/__main__.py` pour l'exécutable | Inclusion de `resources/`, chemins sous PyInstaller, lancement depuis un autre répertoire (`evolution/deployment.md`) |
| (hors étapes) | À faire | `client/resolution.py` : résolution logique du terrain | Revoir le nom des constantes (taille physique ou logique) |
