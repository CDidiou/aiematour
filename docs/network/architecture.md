# Architecture réseau

## Architecture existante

Le projet contient un serveur WebSocket autonome qui coordonne les connexions, les salons, les sessions de partie et les échanges applicatifs. Le moteur de simulation reste indépendant du transport. Le serveur héberge et fait avancer les parties réseau ; il valide les commandes et diffuse les états publics.

Les responsabilités réseau sont séparées :

- les connexions représentent des canaux de communication temporaires ;
- les joueurs représentent des identités logiques qui peuvent survivre à une déconnexion ;
- les salons organisent les participants et les conditions de démarrage ;
- les parties portent l'état de simulation, les camps et le résultat.

La version actuelle prend en charge les salons à deux joueurs au maximum et n'admet pas de spectateurs. Le serveur gère la reconnexion au moyen d'un jeton de reprise. Les échanges applicatifs utilisent le protocole JSON VP1.0 décrit dans le document de protocole.

Le client dispose d'un adaptateur réseau et d'un parcours solo et duel qui utilisent le même contrat de partie. Le solo crée automatiquement un salon `solo` sur le serveur indiqué ; le serveur démarre la partie dès que l'unique participant est prêt. L'IA, la simulation et les règles restent côté serveur.

## Serveur local et serveur autonome

La même responsabilité de **serveur de parties** s'exécute de deux façons :

| Mode | Rôle |
|---|---|
| **Serveur local** | Sous-processus lancé par le client hébergeur pour une session d'hébergement. Le client s'y connecte par le protocole après confirmation de disponibilité. |
| **Serveur autonome** | Processus démarré indépendamment (`aiematour-serveur` ou équivalent), éventuellement sur une autre machine du réseau local. |
| **Serveur solo** | Processus démarré indépendamment (`aiematour-serveur-solo`), limité à `127.0.0.1:8766` par défaut. |

Dans les deux cas, le serveur est l'autorité sur les commandes acceptées, la simulation et les résultats. Un client ne peut pas déclarer un résultat officiel. Le moteur et les règles sont identiques.

Le serveur local et le serveur autonome ne dépendent pas d'une découverte automatique, d'un accès Internet ni d'une infrastructure externe. Ces éléments restent hors périmètre tant qu'une décision explicite ne les introduit pas.

## Adresse d'écoute et accessibilité

Le serveur écoute une adresse et un port configurables :

- adresse typique d'écoute ouverte au LAN : `0.0.0.0` ;
- adresse limitée à la machine : `127.0.0.1` ;
- port par défaut LAN : **8765** (surchargeable en configuration ou en ligne de commande) ; serveur solo : **8766** (repli sur un port libre si nécessaire).

Pour un duel sur réseau local, les clients doivent pouvoir joindre l'adresse IP de la machine hébergeuse et le port d'écoute. L'accessibilité dépend du réseau et du pare-feu de l'environnement ; le projet ne fournit pas de mécanisme de traversée NAT, de relais ou de publication Internet.

Le client solo se connecte à `127.0.0.1:8766` par défaut ; le joueur lance le serveur indépendamment du client. Les joueurs d'un duel utilisent l'adresse LAN du serveur.

## Architecture logique et exploitation

L'**architecture logique** décrit les responsabilités (autorité serveur, distinction connexion / joueur / salon / partie, protocole, reconnexion joueur). Elle est indépendante du mode d'exécution.

L'**exploitation** décrit comment le processus est démarré, exposé et arrêté :

- démarrage à la demande (hébergement) ou en service autonome ;
- confirmation de disponibilité avant usage ;
- arrêt explicite (quitter le salon côté hébergeur, fermeture de l'application, signal d'arrêt du processus autonome) ;
- absence de migration d'hôte si le processus disparaît.

Les détails d'exploitation (configuration YAML, points d'entrée, packaging) sont dans `deployment/deployment.md`. Les décisions de cycle de vie (fin de partie, quitter partie / salon, perte d'hébergeur) sont dans `development/decisions.md`.

## Architecture visée

Le premier scénario multijoueur visé est un duel 1 contre 1 sur réseau local, hébergé par le PC d'un joueur. La même responsabilité de serveur de parties doit pouvoir être exécutée ultérieurement sur une machine dédiée. Le moteur et les règles restent identiques dans les deux cas.

Le serveur de parties demeure l'autorité sur les commandes acceptées, la simulation et les résultats des parties réseau. Un client ne peut pas déclarer un résultat officiel. Le serveur de comptes, lorsqu'il sera ajouté, gérera les identités persistantes et les statistiques ; il ne participera pas à la simulation et ne sera pas requis pour les parties invitées ou le duel LAN initial.

## Cycle de vie et présence

Un salon et une partie ont des cycles de vie distincts. Un salon peut être en attente alors que la partie associée est réservée ; une partie peut être terminée alors que le salon existe encore. Une connexion peut disparaître sans que le joueur et sa participation soient immédiatement détruits.

La reconnexion rattache le joueur à sa participation existante et à la partie en cours. La simulation est suspendue à la déconnexion d'un joueur ; une reprise dans la fenêtre prévue permet de continuer la même partie. À expiration, le traitement dépend du contexte : retrait d'un salon en attente ou abandon d'une partie.

La fin d'une partie ne ferme pas le salon ni le processus serveur. La disparition du processus serveur (fermeture de l'application hébergeuse, arrêt volontaire ou panne) interrompt la partie pour tous les participants ; il n'y a pas de migration d'hôte.

## Participants et capacités

La version actuelle et la cible V2 limitent un salon à deux joueurs. Les spectateurs, les salons publics et la découverte avancée ne font pas partie du périmètre retenu. Le modèle doit néanmoins garder distincts le rôle d'un participant, son identité de joueur et sa connexion, afin qu'une admission de spectateurs puisse être étudiée ultérieurement sans modifier le moteur.

## Sécurité et résultats

Les autorisations sont vérifiées côté serveur. Les secrets ne sont jamais intégrés au client distribué. Les jetons de compte et de reprise ont des usages distincts. Les résultats classés proviennent exclusivement du serveur ayant exécuté la simulation ; les parties invitées ou jouées avec les règles de triche ne sont pas des résultats classés.

Le service de comptes, l'authentification persistante et les statistiques officielles constituent une évolution ultérieure, pas une dépendance du moteur ni du duel LAN initial.
