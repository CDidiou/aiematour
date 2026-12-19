# Décisions structurantes

Ce document conserve les arbitrages qui engagent durablement le produit ou son architecture. Il ne remplace ni les contrats détaillés du jeu et du réseau, ni la description de l'architecture.

## Principes d'architecture

- Le serveur est l'unique autorité sur l'état d'une partie réseau et sur les autorisations.
- Les identités de joueur, les connexions, les salons et les parties sont des notions distinctes. La fermeture d'une connexion ne détruit pas immédiatement l'identité du joueur ni la partie.
- Le salon organise les participants avant le jeu ; la partie porte la simulation.
- Le client utilise un contrat de partie indépendant de l'exécution locale ou réseau.
- Le mode solo V1 reste local et ne dépend pas du serveur, jusqu'à la V3 (voir « V3 — Client pur et serveur indépendant »).
- Les données transmises au client sont des vues nécessaires à son rôle ; les secrets et données d'autorisation ne sont pas diffusés.

## Décisions de la V2

| Sujet | Décision actée |
|---|---|
| Participants | Deux joueurs humains au maximum par salon ; pas de spectateur ni de troisième joueur en V2. |
| Comptes | Les joueurs invités sont pris en charge ; aucun compte n'est requis. |
| Transport | WebSocket, messages JSON et validation stricte ; version de protocole VP1.0 pour la V2. |
| Autorité | La simulation réseau et les autorisations sont contrôlées par le serveur. |
| Exécution | Le serveur héberge plusieurs parties indépendantes en mémoire du processus ; pas de base de données, broker ou service externe en V2. |
| Temps | La simulation progresse par ticks ; le séquencement des messages est distinct du temps logique du jeu. |
| Actions | Les commandes sont identifiables et dédupliquées ; leur résultat métier est communiqué après traitement effectif. |
| Synchronisation | Le client reçoit des snapshots et peut demander une resynchronisation. |
| Reconnexion | La partie est suspendue à la déconnexion ; une reprise est possible pendant une fenêtre de 60 secondes ; le jeton est renouvelé après reprise réussie. |
| Jetons | Les jetons de reprise sont opaques, distincts des identifiants publics et jamais exposés dans les données de partie. |
| Erreurs | Les erreurs de protocole, refus métier et erreurs serveur sont distingués ; un refus métier ne ferme pas systématiquement la connexion. |
| Triche | Le serveur seul autorise le mode triche ; son activation est fixée pour la partie et rend celle-ci non classée. |
| Statistiques | Aucune statistique de partie n'est conservée (ni côté client, ni côté serveur) ; le champ `statistiques` du message de fin de partie reste extensible. Les duels invités ne produisent pas de résultats officiels classés en V2. |
| Client | Le menu actuel est conservé pour la V2 ; aucune migration graphique n'est requise pour livrer le duel. |

## Distinctions : serveur, salon, partie, connexion

Ces quatre notions ne se confondent pas.

| Notion | Rôle |
|---|---|
| **Serveur** | Processus qui écoute les connexions, détient l'autorité de simulation et conserve les salons et parties en mémoire. |
| **Salon** | Organisation des participants et des conditions de démarrage, avant et entre les parties. |
| **Partie** | Instance de simulation (ticks, état, camps, résultat). |
| **Connexion** | Canal WebSocket éphémère entre un client et le serveur. |

Une connexion peut disparaître sans détruire immédiatement le joueur, le salon ou la partie. La disparition du **processus serveur** met fin à tout ce qu'il héberge.


## Serveur local : propriété et cycle de vie (V2)

> Cette section décrit le comportement livré en V2. L'hébergement du serveur par le client est **remplacé en V3** (voir « V3 — Client pur et serveur indépendant »).

### Propriété du processus

Lorsqu'un joueur héberge depuis le client desktop, le serveur de parties est lancé en **sous-processus** du client hébergeur. C'est le même programme qu'un serveur autonome (`aiematour-serveur` ou équivalent), exécuté localement. Le client ne partage pas de mémoire avec ce processus : il s'y connecte uniquement par le protocole, à une adresse fournie après démarrage.

Le client hébergeur est propriétaire du cycle de vie de ce sous-processus : il le démarre, en confirme la disponibilité et l'arrête.

### Conditions et moment du démarrage

Le serveur local démarre **à la demande d'hébergement** (création de salon / héberger une partie), pas au lancement du menu. Deux modes d'écoute sont prévus :
- écoute limitée à la machine (`127.0.0.1`) pour un usage strictement local ;
- écoute ouverte au réseau local (`0.0.0.0`) pour un duel LAN, avec un port configurable (défaut 8765) ou un port libre choisi par le système.

Le démarrage n'implique ni découverte automatique, ni accès Internet, ni infrastructure externe.

### Confirmation de disponibilité

Après le lancement du sous-processus, le client **sonde** l'adresse d'écoute (acceptation TCP) pendant un délai borné. Ce n'est qu'après confirmation de disponibilité que le client se connecte en WebSocket et que l'adresse est considérée comme utilisable. Tant que la sonde n'a pas réussi, aucune partie ni salon n'est engagé sur ce serveur.

### Traitement des erreurs de démarrage

Si le port est déjà occupé, si le processus s'arrête prématurément, ou si le délai de démarrage est dépassé, le démarrage échoue de façon explicite. Le client annule alors le sous-processus le cas échéant, n'entre pas en salon, et signale l'échec à l'utilisateur. Un échec de démarrage ne laisse pas de serveur orphelin volontairement actif.

### Conséquences de la fermeture du client hébergeur

La fermeture de l'application hébergeuse **arrête le processus serveur** qu'elle a lancé (y compris via un enregistrement de nettoyage en sortie de processus). Il n'y a **pas de migration d'hôte** : les autres clients voient la perte du serveur et la partie en cours est interrompue. La reconnexion prévue pour un joueur déconnecté ne s'applique pas à la disparition du processus serveur lui-même.

### Comportement après une fin de partie

La fin d'une partie (victoire, défaite, égalité ou abandon métier) **ne ferme ni le salon ni le serveur**. Le salon et le processus restent disponibles pour permettre une nouvelle partie entre les mêmes participants, tant que le salon n'est pas quitté explicitement et que le serveur n'est pas arrêté.

## Navigation : fin de partie, retour au menu, fermeture

| Action | Effet |
|---|---|
| **Fin de partie** | La simulation se termine ; le salon et le serveur sont conservés pour une éventuelle nouvelle partie. |
| **Quitter la partie** | Retour au salon ; le serveur continue d'écouter ; le salon demeure. |
| **Quitter le salon** | Fermeture du salon ; côté hébergeur, arrêt du serveur local associé. |
| **Fermeture de l'application** | Arrêt du serveur local lancé par ce client, avec l'application. |
| **Perte de l'hébergeur** | Interruption de la partie pour tous ; pas de migration d'hôte. |

La reconnexion dans la fenêtre de 60 secondes concerne la perte temporaire de **connexion** d'un joueur, pas la perte du processus serveur.

## Identités et cycle de vie

L'identité de joueur est distincte de l'identité de connexion et, si elle existe un jour, de l'identité de compte. Un joueur invité possède une identité temporaire. Le pseudo est une donnée de présentation, jamais une clé d'identité.

Une connexion est éphémère. Le joueur peut reprendre sa session dans la fenêtre prévue, avec un nouveau jeton après reprise. Une partie survit aux connexions tant que son cycle de vie le permet. Le salon et la partie ont des responsabilités et des cycles de vie distincts ; le serveur leur est commun tant qu'il tourne.

## Clôture de la V2 (19 décembre 2026)

### Décision

La V2 est déclarée close par arbitrage du porteur du projet, après un essai du duel sur deux PC du même réseau local : le serveur a été lancé sur le premier PC avec le bouton « héberger une partie », le second PC l'a rejoint et le jeu a fonctionné. Les constats détaillés sont dans `status.md`.

### Écarts acceptés à la clôture

| Écart | Justification de l'acceptation |
|---|---|
| Un serveur lancé par le client reste actif si l'application hôte est tuée brutalement (kill -9, plantage). Le critère « sans processus orphelin côté client local » n'est tenu que pour les arrêts ordinaires. | Le lancement du serveur par le client est supprimé en V3. Corriger un mécanisme destiné à disparaître n'est pas justifié. |
| Quand son propre serveur meurt, la session hôte n'est informée qu'à l'épuisement de sa fenêtre de reprise (60 s par défaut). | Même justification : cette situation n'existera plus lorsque le client ne lancera plus de serveur. |
| Aucun scénario hors cas nominal n'est consigné pour l'essai sur deux machines. Ces cas sont couverts par les tests automatisés en boucle locale (voir `status.md`). | Dérogation au critère de l'étape 3 prévoyant au moins un scénario hors nominal lors de l'essai LAN. Elle est à lever si un essai complémentaire est réalisé. |

Le test `test_theme_classic_livre_avec_le_projet_se_charge` échoue parce que `resources/themes` est absent de l'archive examinée. Il n'a pas de rapport avec le duel et reste à revérifier sur le dépôt complet.

## V3 — Client pur et serveur indépendant

Cette décision **remplace** la décision V3 antérieure (serveur local démarré et arrêté par le client à chaque parcours de jeu, avec surveillance du processus).

### Décision

Le client ne lance ni n'arrête aucun serveur. Il se connecte à un serveur désigné par une adresse, de la même façon pour le solo et pour le duel.

- **Solo :** le joueur lance à la main un petit programme Python (`aiematour-serveur-solo`, nom provisoire) qui démarre le serveur en écoute sur la boucle locale (`127.0.0.1`) et affiche son adresse et son port. Le joueur saisit ces informations dans le client, sur le même écran que pour le duel (adresse pré-remplie en `127.0.0.1`), puis affronte l'IA exécutée côté serveur.
- **Duel :** un serveur est lancé sur le réseau local, configuré pour écouter sur toutes les interfaces (`0.0.0.0`). Les deux joueurs le rejoignent.

Le démarrage du serveur est une opération d'exploitation, indépendante du client. Le client n'a aucune connaissance de son cycle de vie : il ne reçoit qu'une adresse et un port.

### Serveur solo

- Le serveur solo écoute sur `127.0.0.1`. Son port par défaut est **8766**, distinct du port du serveur LAN (8765) : sur une même machine, une écoute sur `0.0.0.0:8765` et une écoute sur `127.0.0.1:8765` entrent en conflit, et une confusion entre les deux serveurs serait silencieuse. Si le port est occupé, ou si le port 0 est demandé, le système en choisit un libre.
- Le serveur annonce l'adresse et le port réellement utilisés, une fois prêt à accepter des connexions.
- Le programme garde une fenêtre de console ouverte, avec l'adresse, le port et la manière d'arrêter le serveur (fermer la fenêtre ou Ctrl+C).
- Le serveur s'arrête de lui-même, proprement et avec une trace dans le journal, après une durée sans aucune connexion : **60 minutes** par défaut en solo, y compris s'il n'a jamais reçu de connexion. Cette durée est configurable.
- Une durée de vie maximale facultative existe, **désactivée par défaut**. Un serveur LAN autonome ne s'arrête jamais de lui-même sauf si on le demande.

### Principes retenus

1. Le solo et le duel utilisent le même chemin : rejoindre un serveur, même protocole, même contrat de partie.
2. Le serveur reste en Python et le transport reste WebSocket (protocole inchangé).
3. Le moteur de simulation reste unique et autoritaire côté serveur ; l'IA s'exécute côté serveur.
4. Le client se limite à la présentation et à la transmission des commandes.
5. Le client n'héberge plus : le code de lancement du serveur en sous-processus et les parcours « héberger » qui en dépendent sont retirés.
6. Le chemin local historique du solo (moteur dans le client) n'est retiré qu'une fois la non-régression du solo via serveur vérifiée.
7. Le menu est reconstruit en écrans Pygame-ce, en remplacement de Tkinter. La navigation par écrans suit les états du protocole (connexion, salon, partie, résultat) et reste volontairement mince.
8. Le serveur oublie une partie à sa fin : aucune statistique n'est conservée. Ce choix ne ferme pas la porte aux comptes et aux statistiques persistantes (V7), qui feront l'objet d'une réflexion distincte ; le champ `statistiques` du message de fin de partie reste extensible.
9. La triche reste une règle du moteur dont le serveur seul autorise l'usage (`cheat_mode` dans sa configuration). Le client ne propose l'option que si le serveur annonce qu'elle est autorisée. Aucun développement n'est prévu à court terme.

### Conséquences assumées

- Le solo exige qu'un serveur soit lancé à la main et que le joueur saisisse son adresse et son port : le démarrage n'est plus transparent. Le port par défaut fixe, la mémorisation de la dernière adresse saisie par le client et la console explicite en atténuent l'effet.
- Le problème du processus serveur orphelin disparaît du client avec le retrait du sous-processus. Un serveur oublié s'arrête de lui-même sur inactivité.
- Une écoute sur le réseau local n'authentifie pas les joueurs : tout poste du réseau peut se connecter. Cela reste acceptable pour un démonstrateur de joueurs invités.

### Hors périmètre

- Serveur distant ou hébergement public ; accès Internet.
- Comptes utilisateurs et statistiques persistantes.
- Migration d'hôte.
- Découverte automatique des serveurs.
- Refonte des règles du jeu.

## Portage mobile et Godot

### Décisions

- Le portage sur Android et iOS est **hors périmètre** de la V2 et de la V3. La version PC (Windows, Linux) reste en Python avec un client Pygame-ce.
- Le portage mobile, s'il est entrepris après un retour d'intérêt sur le démonstrateur, sera une **reprise complète** du client (et du serveur si nécessaire), non une adaptation du code actuel. Il part de la documentation (`game/`, `network/`) et du protocole comme spécifications.
- Un client Godot, pour le PC et le mobile, est l'orientation envisagée après la V3. Le serveur resterait en Python et le protocole WebSocket inchangé. Le choix du langage du client (C# ou GDScript) n'est pas tranché ; il tiendra compte du support C# de Godot sur mobile, jugé encore fragile sur iOS.

### Conséquences

- Un client mobile ne dispose pas de solo hors ligne : il exige un serveur joignable, sur le réseau local tant que l'accès Internet n'est pas décidé.
- La séparation en deux dépôts (version PC, version mobile) est préférée à deux branches divergentes. Elle reste à arbitrer au moment du portage.

## Évolutions non décidées

Les éléments suivants ne sont pas autorisés implicitement par leur présence dans la vision :

- serveurs publics, accès Internet, matchmaking, traversée NAT ou relais ;
- comptes obligatoires, profils persistants et classement ;
- admission et diffusion de spectateurs ;
- migration effective vers Godot ou abandon du client Pygame-ce ;
- portage mobile ;
- séparation du dépôt en plusieurs dépôts.

Chacun nécessite une décision explicite avant planification. Les détails du contrat réseau et des messages sont définis dans `network/protocol.md` ; les responsabilités des composants sont décrites dans `network/architecture.md`.
