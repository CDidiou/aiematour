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

### Préalable aux étapes 7 à 9 — Socle de ressources graphiques

Avant d'engager les étapes 7 à 9, mettre en place et valider le socle de distribution des ressources graphiques, sans encore développer les portraits communautaires ni le Mode amusant.

Travaux attendus :
- définir un catalogue de thèmes par serveur, avec un thème classique intégré au client comme solution de repli ;
- publier les thèmes sous forme de publications immuables et identifiables ; une modification produit une nouvelle publication plutôt que de modifier les fichiers déjà publiés ;
- fournir un manifeste par publication, avec pour chaque ressource son identifiant logique, son format, sa taille et son empreinte SHA-256 ;
- faire gérer par Godot le téléchargement, la vérification et le cache local, adressé par empreinte de contenu ;
- télécharger dans des fichiers temporaires, vérifier taille et empreinte, puis rendre les ressources disponibles de façon atomique ;
- valider le parcours sur PC et Android, y compris le retour au thème classique en cas d'indisponibilité ou d'échec ;
- prévoir un comportement hors ligne explicite : réutiliser les ressources déjà vérifiées et ne pas considérer une ressource absente comme disponible.

Le client Godot est responsable de l'affichage, du téléchargement et du cache. Players est responsable des publications, des manifestes, des autorisations et de la distribution. Le serveur de jeu Python ne connaît pas les thèmes ni les ressources graphiques.

Les formats chargés dynamiquement doivent rester simples et contrôlés (images et données de thème validées). Ne pas charger de scènes `.tscn`, de ressources `.tres` ou de scripts arbitraires fournis par un serveur.

**Critères de sortie :** un thème publié par Players est listé puis téléchargé par Godot sur PC et Android ; les fichiers sont vérifiés avant utilisation et réutilisés depuis le cache lorsqu'ils sont inchangés ; une publication défectueuse ou indisponible ne bloque pas le jeu et permet le repli sur le thème classique ; une publication déjà utilisée reste cohérente même après la publication d'une nouvelle version.

3 phases:
Le socle A/B est utile même sans aucune fonctionnalité communautaire.
Le Mode amusant est une extension de ce mécanisme existant.

Phase A — Socle de ressources
- Catalogue des thèmes par serveur.
- Publications immuables.
- Manifestes SHA-256.
- Distribution par Players.
- Téléchargement Godot.
- Cache local.
- Chargement dynamique des ressources.
- Thème classique embarqué.
- Tests PC et Android.

Phase B — Personnalisation des thèmes
- Administration des thèmes.
- Ajout et modification des ressources.
- Prévisualisation.
- Publication et retour arrière.
- Choix individuel dans le salon.
- Configuration figée pour une partie.

Phase C — Fonctionnalités communautaires
- Réception et gestion des selfies.
- Génération des portraits.
- Consentements.
- Modération.
- Composition des six représentants.
- Mode amusant.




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

Point à trancher à l'engagement : le serveur de jeu n'appelle le serveur de joueurs que pour les résultats. Sa version peut y être contrôlée, ou bien le serveur de joueurs indique au client la version minimale à exiger du serveur de jeu.

Il faut distinguer trois versions indépendantes :
- Version logicielle : client Godot, serveur Python, Players.
- Version du protocole : compatibilité des échanges.
- Version des contenus : publications des thèmes et portraits.
Une modification d'un portrait ne doit pas nécessiter une nouvelle version du client.

Inversement, une modification du fonctionnement du chargeur de thèmes peut nécessiter une version minimale du client.

**Critères de sortie :** document publié ; un client trop ancien reçoit un message demandant la mise à jour ; un serveur de jeu trop ancien n'est pas utilisable.

### Étape 9 — Inscription et gestion du compte par le joueur

Travaux attendus :

- inscription par le joueur depuis le client, activable dans la configuration du serveur de joueurs (`inscription.autorisee`) ;
- adresse e-mail facultative à l'inscription, pour annoncer les nouvelles versions ; elle n'est montrée à aucun autre joueur et peut être retirée ;
- changement de mot de passe par le joueur, avec l'ancien mot de passe ; ses autres sessions sont fermées ;
- `authentification/tokens.md`, qui réserve la création des comptes à l'administrateur, mis à jour.

L'inscription demande un **code d'invitation**, unique et partagé, que l'administrateur peut changer : un compte dispense du code d'accès, une inscription libre laisserait donc entrer n'importe qui. Le code ne sert qu'à l'inscription ; il n'est pas écrit dans les fichiers versionnés, et les essais sont limités par adresse. La longueur minimale du mot de passe (4) est à revoir avant d'ouvrir l'inscription sur Internet.

**Critères de sortie :** un nouveau joueur crée son compte et joue sans intervention de l'administrateur ; inscription refusée quand elle est désactivée ou sans le bon code d'invitation ; mot de passe changé par le joueur ; l'administrateur peut lister les adresses e-mail et désactiver un compte.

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
