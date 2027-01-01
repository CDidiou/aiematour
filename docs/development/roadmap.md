# Feuille de route

La V2 (démonstrateur de duel LAN à deux joueurs invités) et la V3 (client pur et serveur indépendant) sont closes, avec des écarts acceptés consignés dans `decisions.md` et `status.md`.
Le développement se concentre désormais sur la V5 : une connexion unique à un serveur, des salons pour le solo comme pour le duel, puis la découverte sur le réseau local et l'accès Internet. Les versions suivantes restent des intentions jusqu'à arbitrage.

## V3 — Client pur et serveur indépendant (close)

**Objectif :** le client ne lance plus de serveur ; solo et duel suivent le même chemin (rejoindre un serveur désigné par une adresse et un port), avec un menu en écrans Pygame-ce. Voir `decisions.md` pour la décision et ses conséquences.

### Étape 0 — État des lieux

**Objectif :** établir la base de départ avant de modifier le client.

**Critères de sortie :** suite de tests exécutée sur le dépôt complet, écarts connus listés ; solo côté serveur vérifié (salon solo, IA, difficulté, mode triche) ; points ouverts tranchés.

### Étape 1 — Solo via le serveur

**Objectif :** le solo passe par le serveur, avec le même écran de connexion que le duel.

Travaux attendus :
- serveur : annonce de l'adresse et du port réellement utilisés, arrêt sur inactivité, point d'entrée solo avec console ouverte ;
- client : une session réseau valable pour le solo (création du salon solo et démarrage automatiques), écran adresse et port commun au solo et au duel, message clair si le serveur est injoignable, enregistrement local des statistiques du solo à partir du résultat serveur ; scripts simples de lancement du serveur solo.

**Critères de sortie :** une partie solo complète jouable contre un serveur en écoute locale ; règles et IA équivalentes au solo V1 ; arrêt du serveur sur inactivité constaté ; tests de non-régression du moteur confirmés.

### Étape 2 — Menu en écrans Pygame-ce

**Objectif :** remplacer le menu Tkinter par des écrans Pygame-ce, dans un seul processus et une seule fenêtre.

**Critères de sortie :** parcours complet (serveur, accueil, solo, duel, salon, cartes, réglages, résultat) sans Tkinter ; essai sur deux machines du même réseau local.

### Étape 3 — Retrait de l'hébergement par le client

**Objectif :** supprimer le lancement du serveur par le client et le chemin local historique du solo.

**Critères de sortie :** plus aucun lancement de sous-processus serveur côté client ; chemin local retiré après non-régression du solo vérifiée (faite) ; packaging et documentation (`network/architecture.md`, `deployment.md`, `architecture/target.md`, `client/menu.md`) cohérents avec la V3.

## V4 — Client Godot (close)

Close avec les limitations listées dans `status.md`. Les objectifs ci-dessous sont conservés pour mémoire.

**Objectif :** un client Godot (GDScript) à parité avec le client Pygame-ce, sur PC et sur Android, après validation sur prototype. Le serveur Python et le protocole VP1.0 ne changent pas ; le solo continue d'exiger un serveur qui tourne.

### G0 — Clore la V3 et figer le client Pygame-ce

**Critères de sortie :** essais manuels de la V3 faits (duel sur deux PC, solo sous Windows) ; `status.md` à jour ; décisions Godot consignées dans `decisions.md` ; Pygame-ce reste le client PC de référence, modifié uniquement pour des corrections.

### G1 — Figer et publier le contrat

**Critères de sortie :** `network/protocol.md` complet (catégories de données, champs du snapshot, repères, cadence, fenêtre de reprise, ordre du handshake, codes d'erreur) ; dossier `contracts/` avec schémas JSON, constantes du terrain (rivière comprise), table des identifiants logiques de ressources, exemples valides et invalides ; tests qui échouent si `contracts/` diverge du code ; un développeur qui ne connaît pas Python peut écrire un client à partir de ces seuls documents.

### G2 — Prototype (close)

**Objectif :** un projet Godot 4.x séparé, en GDScript, un seul écran, `WebSocketPeer`, sans interface soignée.

**Critères de sortie :** sur PC (serveur en `localhost`) et sur Android (APK, même Wi-Fi) : handshake, salon solo, snapshots interpolés sans saccade, pose d'un personnage avec `action_result`, réaction avec les deux images, les deux camps (terrain tourné), coupure réseau de quelques secondes puis reprise de la partie. Un relevé chiffré de ce qui marche et de ce qui pose problème (trafic `ws://` en clair, tactile, mise en arrière-plan, permissions réseau) et une estimation du reste à faire.

### G3 — Décision de migration

**Critères de sortie :** décision consignée dans `decisions.md` : engager G4 ou rester sur Pygame-ce et archiver le prototype.

### G4 à G6 — Engagées par la décision G3

- **G4 :** parité avec le client Pygame-ce, dans l'ordre proposé :
    1. thèmes : images, couleurs, polices et sons désignés par le thème, choix du thème dans des réglages (réalisé) ;
    2. écrans manquants : catalogue des six personnages et réglages (réalisés, à valider sur Android et PC), rejoindre un salon par son code ;
    3. partie : zones d'identité des deux joueurs, caractéristiques de la carte choisie, portées (réalisés, à valider), musique et sons de fin ;
    4. enregistrement local des statistiques du solo.

    Critère : chaque point est observable sur PC et sur Android, sans Pygame.
- **G5 :** adapter au mobile (tactile, orientations, mise en arrière-plan, saisie de l'adresse du serveur) ; critère : duel Android contre PC sur le même réseau local.
- **G6 :** exports, documentation, tests de bout en bout ; décider du sort du client Pygame-ce et du découpage en dépôts.

L'ordre interne de G4 et le découpage de G5 et G6 restent ajustables (voir Gouvernance).

## V5 — Connexion unique, salons, réseau

**Objectif :** le joueur se connecte à un serveur, puis choisit solo ou duel. Godot est le seul client.

Les étapes se suivent dans cet ordre.

### Étape 1 — Connexion unique

Travaux attendus : client Godot avec une seule adresse (réglée et mémorisée une fois), le choix solo ou duel après la connexion, puis les salons ; retrait du serveur solo (`aiematour-serveur-solo`, marqueur `--server-solo`, `serveur_solo_win.bat`), `aiematour-serveur` acceptant déjà les salons solo.

**Critères de sortie :** depuis un PC et un téléphone, avec le seul `aiematour-serveur` : connexion, partie solo, retour au choix sans ressaisie ni reconnexion, partie duel ; aucune mention du serveur solo dans le code et la documentation d'exploitation.

### Étape 2 — Retrait de Pygame-ce

Préalable : les tests d'intégration du serveur qui passent par le client Python sont réécrits avec un client de test minimal, pour ne pas perdre la couverture du serveur. Un tag git marque le dernier état avec Pygame-ce.

Travaux attendus : retrait du client, du chargeur de ressources Python, de leurs tests et de la dépendance `pygame-ce` ; `launcher.py` et le `.spec` ne produisent plus qu'un serveur.

**Critères de sortie :** suite de tests réussie sans `pygame-ce` installé ; l'exécutable lance le serveur ; documentation sans le client Pygame-ce.

### Étape 3 — Découverte du serveur sur le réseau local

Mécanisme proposé, à confirmer par un prototype sur Android : le client diffuse une demande en UDP à l'ouverture de l'écran de connexion (puis sur « Actualiser »), chaque serveur répond au seul demandeur avec son nom, son port et sa version de protocole. La saisie manuelle de l'adresse reste possible.

**Critères de sortie :** un téléphone du même Wi-Fi voit le serveur sans saisir d'adresse ; le message de découverte est décrit dans le contrat publié.

### Étape 4 — Accès Internet par un proxy inverse

Un proxy inverse termine le `wss://` et relaie en `ws://` vers le serveur. Préalables à l'exposition : nom de domaine et certificat ; contrôle d'accès au serveur (à arbitrer, sans attendre les comptes de la V7) ; limites de débit et de sessions réellement appliquées (clés `max_messages_per_second`, `max_sessions` et `max_connections`) ; adresse `wss://` acceptée par le client.

**Critères de sortie :** une partie solo et une partie duel depuis un réseau extérieur, avec coupure et reprise ; une connexion non autorisée ou trop bavarde est refusée.

## V7 — Comptes, invités et serveur de joueurs

**Objectif :** jouer avec un compte et conserver ses statistiques de duel, sans rendre le compte obligatoire, tous les joueurs passant par le serveur de joueurs. Description : `authentification/tokens.md` ; arbitrages : `decisions.md`.

Les étapes se suivent dans cet ordre.

Cadre retenu :

- un seul serveur de joueurs est actif, dans une version fixe ; il fait référence pour les versions des autres composants ;
- rien n'est encore déployé auprès de joueurs : aucune rétrocompatibilité n'est nécessaire ;
- l'annuaire des instances reste un fichier YAML, modifié par le seul administrateur ;
- les comptes et les sessions sont en SQLite, isolés dans un module ;
- une session expire au bout de 90 jours, sans renouvellement ;
- le client conserve la session dans ses données d'application, sans protection supplémentaire ;
- le jeton de reprise circule en clair en `ws://` sur le réseau local : compromis accepté.

### Étape 1 — Remise à niveau

**Critères de sortie :** suite de tests réussie, code d'accès lu depuis `.env` et refusé dans le YAML ; chaque dépôt annonce sa version à partir d'une seule source ; la CI d'intégration du client teste le serveur courant.

### Étape 2 — Refactorisation de `websocket_server.py`

Séparer l'admission, l'identification et la reprise, les salons et la diffusion des parties.

**Critères de sortie :** comportement et protocole inchangés ; les tests existants passent.

### Étape 3 — Contrat

**Critères de sortie :** format du ticket (compte et invité) et API du serveur de joueurs publiés, avec des exemples ; évolution du protocole de jeu décrite.

### Étape 4 — Tranche de bout en bout en invité

**Critères de sortie :** le client Godot obtient du serveur de joueurs une adresse et un ticket invité, puis lance une partie solo ; un ticket absent, expiré, réutilisé ou destiné à une autre instance est refusé ; la découverte et la saisie d'adresse sont retirées du client, du serveur et des contrats.

### Étape 5 — Règles des invités

**Critères de sortie :** pseudo imposé ; invités acceptés ou refusés selon l'instance ; code, limites par adresse IP et délai avant `connexion` appliqués ; duel entre deux invités.

### Étape 6 — Comptes et annuaire

**Critères de sortie :** comptes créés par l'administrateur, premier écran, session conservée et révocable, instances à plusieurs adresses, instance privée.

### Étape 7 — Résultats et statistiques

Travaux attendus, dans l'ordre :

1. **Trace des tickets** : le serveur de joueurs enregistre les tickets qu'il délivre, pour n'accepter un résultat que sur des joueurs envoyés à l'instance qui le transmet.
2. **Clés des instances** : générer une paire de clés par serveur de jeu ; ajouter la clé publique à la déclaration de l'instance dans `joueurs.yaml` ; la clé privée reste sur le serveur de jeu.
3. **Réception des résultats** : résultat signé par l'instance, enregistré une seule fois pour un couple `(instance_id, partie_id)`, même retransmis.
4. **File d'attente côté serveur de jeu** (*outbox*) : un résultat est écrit sur disque avant l'envoi, et y reste jusqu'à l'accusé de réception ; les envois reprennent après un redémarrage.
5. **Statistiques** : calculées par une requête SQL sur le journal des résultats, sans compteurs ni table de statistiques ; affichage dans le client.

**Critères de sortie :** résultats signés enregistrés une seule fois ; résultat conservé quand le serveur de joueurs est arrêté ou que le serveur de jeu redémarre, puis transmis ; résultat refusé s'il porte sur un joueur sans ticket pour l'instance ; duels interrompus comptés à part ; annulation des résultats d'une instance et recalcul vérifiés.

### Étape 8 — Versions et compatibilité

Travaux attendus : un document `development/versions.md` qui liste les versions du client, du serveur de jeu, du serveur de joueurs et du protocole, et indique lesquelles sont compatibles ; le serveur de joueurs impose la version minimale du client et du serveur de jeu. La version de contrat reste une information (avertissement du client) ; une version de protocole différente est déjà refusée au `hello`.

Tranché à l'engagement : le serveur de joueurs indique au client la version minimale à exiger du serveur de jeu (`decisions.md`).

Il faut distinguer trois versions indépendantes :
- Version logicielle : client Godot, serveur Python, Players.
- Version du protocole : compatibilité des échanges.
- Version des contenus : publications des thèmes et portraits (introduite avec le socle graphique, après l'étape 9).
Une modification d'un portrait ne doit pas nécessiter une nouvelle version du client.

Inversement, une modification du fonctionnement du chargeur de thèmes peut nécessiter une version minimale du client.

**Critères de sortie :** document publié ; un client trop ancien reçoit un message demandant la mise à jour ; un serveur de jeu trop ancien n'est pas utilisable.

### Étape 9 — Inscription et gestion du compte par le joueur

Travaux attendus :

- inscription par le joueur depuis le client, activable dans la configuration du serveur de joueurs (`inscription.autorisee`) ;
- adresse e-mail facultative à l'inscription, pour annoncer les nouvelles versions ; elle n'est montrée à aucun autre joueur et peut être retirée ;
- changement de mot de passe par le joueur, avec l'ancien mot de passe ; ses autres sessions sont fermées ;
- `authentification/tokens.md`, qui réserve la création des comptes à l'administrateur, mis à jour.

L'inscription demande un **code d'invitation**, unique et partagé, que l'administrateur peut changer : un compte dispense du code d'accès, une inscription libre laisserait donc entrer n'importe qui. Le code ne sert qu'à l'inscription ; il n'est pas écrit dans les fichiers versionnés, et les essais sont limités par adresse. La longueur minimale du mot de passe est de 8 caractères.

**Critères de sortie :** un nouveau joueur crée son compte et joue sans intervention de l'administrateur ; inscription refusée quand elle est désactivée ou sans le bon code d'invitation ; mot de passe changé par le joueur ; l'administrateur peut lister les adresses e-mail et désactiver un compte.

## Socle de ressources graphiques (après la V7, étape 9)

**Objectif :** un thème publié par le serveur de joueurs est utilisable sans nouvel export du client. Ni portraits communautaires ni Mode amusant. Description : `explorations/display/theme_communautaire.md` ; arbitrages : `decisions.md`.

### Phase A — Distribuer et appliquer un thème

Travaux attendus :
- catalogue de thèmes par serveur de jeu, avec le thème classique intégré au client (jamais téléchargé) ;
- publication en ligne de commande sur le serveur de joueurs ; une publication est immuable ;
- un manifeste par publication : identifiant logique, format, taille et empreinte SHA-256 de chaque ressource ;
- choix du thème sur l'écran solo ou duel, mémorisé par serveur de jeu ;
- téléchargement du thème choisi dès la sélection du serveur, ou au changement de thème ;
- cache adressé par empreinte : fichier temporaire, vérification de la taille et de l'empreinte, puis mise à disposition ;
- chargement des ressources embarquées et téléchargées derrière la même interface (`ThemeStore`) ;
- limites de format, de dimensions et de poids fixées, et images du thème `medieval` mises à ces limites.

**Critères de sortie :** sur PC et Android, le thème `medieval`, retiré de l'APK et publié par le serveur de joueurs, est listé, téléchargé, vérifié et appliqué ; il est réutilisé depuis le cache, y compris quand le téléchargement est impossible ; une publication défectueuse ou indisponible est signalée et le jeu reste jouable avec le thème classique ; le choix fait pour un serveur ne change pas celui d'un autre ; une nouvelle publication ne modifie pas les fichiers d'une partie en cours. Le serveur de jeu Python est inchangé.

### Phase B — Confort

Changement de thème depuis le salon (« Prêt » inactif pendant un téléchargement, aucun changement en partie), administration des thèmes en ligne de commande, aperçu du thème dans le client, retour à une publication précédente.

## Mode amusant

**Objectif :** les personnages prennent le visage des joueurs, au choix de chacun. Description : `resources/portraits.md` et `explorations/display/theme_communautaire.md`.

1. **Affichage.** Portraits préparés à la main, publiés par commande, autorisés par serveur de jeu ; case « Mode amusant » dans le client. *Critères de sortie :* sur PC et Android, la case est grisée sans autorisation ; cochée, les portraits remplacent les images sur les cartes, le terrain et le catalogue ; un personnage sans portrait garde l'image du thème ; un portrait retiré disparaît à la synchronisation suivante.
2. **Joueurs** (réalisée). Âge à l'inscription ; envoi du selfie par un compte majeur ; acceptation ou refus des portraits proposés ; autorisation par serveur de jeu ; choix des représentants ; conservation 90 jours et effacement. *Critères de sortie :* un invité ne voit aucun portrait ; un mineur n'envoie rien ; rien n'est montré sans accord et autorisation ; l'effacement ne laisse aucun fichier. Vérifiés sous Linux, **pas sur téléphone** (choix de la photo en particulier).
3. **Blocage** entre joueurs. Non engagée.

La génération des portraits par un service d'IA intégré n'est pas planifiée.

## Versions ultérieures — non planifiées

| Version | Intention | Condition préalable à la planification |
|---|---|---|
| V6 | Spectateurs | Définir rôles, autorisations et données diffusées |
| V8 | IA moins aléatoire | Définir le comportement attendu et ses critères d'évaluation |
| V9 | Plusieurs cartes | Définir le contenu, la sélection et la compatibilité des cartes |
| V10 | Accès aux tickets et aux résultats derrière un *repository* dans le serveur de joueurs | Étape 7 de la V7 terminée |

## Gouvernance

- Une étape n'est engagée que si son objectif, ses dépendances et ses critères de sortie sont compréhensibles.
- Les critères décrivent des résultats observables, pas des classes, fichiers ou méthodes à créer.
- Les changements de périmètre et les arbitrages structurants sont consignés dans `decisions.md`.
- L'état constaté, les validations et les écarts sont consignés uniquement dans `status.md`.
- Une étape n'est pas déclarée terminée sur la seule base de l'existence de code : les critères de sortie doivent être vérifiés.
