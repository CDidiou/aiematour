# Architecture cible

## Principes

L'architecture cible prolonge l'existant sans réécrire le moteur et sans rendre le mode solo dépendant du réseau. Les règles métier doivent rester implémentées une seule fois, dans un moteur indépendant de l'interface, du transport et des services de compte.

La cible distingue quatre responsabilités :

1. **Client de jeu** : interaction, contrôles, rendu et présentation de l'état.
2. **Moteur de simulation** : règles, état d'une partie et résolution des actions.
3. **Serveur de parties** : connexions, salons, sessions, autorité de simulation et diffusion des états.
4. **Serveur de comptes** : identité, authentification, profils et statistiques persistantes.

Le serveur de comptes est un service indépendant, ajouté après validation du duel LAN. Il ne participe pas à la simulation. Le mode solo doit rester utilisable sans réseau, serveur ni compte.

## Modes de jeu et autorité

Le moteur est utilisé dans les deux modes principaux :

- **Solo** : le joueur lance un serveur sur sa machine (`aiematour-serveur-solo`) ; le serveur exécute la partie contre l'IA. Aucun compte n'est requis.
- **Duel réseau** : le serveur de parties héberge la session et constitue l'autorité sur les commandes acceptées, la simulation et le résultat.

Dans les deux modes le client se limite à la présentation et à la transmission des commandes : il ne contient ni moteur ni lancement de serveur.

Le premier mode multijoueur visé est un duel 1 contre 1 sur le réseau local, sur un serveur lancé séparément, par exemple sur le PC d'un joueur. La même responsabilité de serveur de parties doit pouvoir être exécutée sur une machine dédiée par la suite.

## Frontières de responsabilité

### Client

Le client collecte les entrées, les transforme en commandes, les transmet dans le mode réseau et affiche l'état reçu. Il ne décide pas du résultat officiel d'une action ou d'un match réseau.

L'interface graphique utilise un contrat commun pour accéder à une partie locale ou réseau. Les détails de transport restent confinés à l'adaptateur réseau. La communication ne doit jamais bloquer la boucle de rendu. Le client réseau présente les états reçus à partir d'un tampon temporel et d'une interpolation ; le rendu et la fréquence de simulation restent indépendants.

### Moteur

Le moteur conserve l'autorité métier : validation des actions, application des règles, évolution de l'état et détermination de l'issue. Il ne connaît ni les sockets, ni les salons, ni l'authentification, ni les composants graphiques.

La simulation est pilotée par son hôte. Le serveur de parties fournit l'horloge de toutes les parties, solo comprises. La fréquence de simulation de référence est de 20 Hz. La fréquence de diffusion des états est un paramètre distinct.

### Serveur de parties

Le serveur de parties est l'autorité des duels. Il sépare deux cycles de vie :

- le **salon**, qui gère l'attente, les participants, leur présence et les conditions de démarrage ;
- la **session de partie**, créée au démarrage, qui associe les joueurs aux camps et porte la simulation.

Chaque participant dispose de ses propres éléments d'identification et de reprise. Une connexion réseau, une présence dans un salon et une participation à une partie sont des notions distinctes. Une perte temporaire de connexion ne doit pas être assimilée automatiquement à un abandon.

### Serveur de comptes

Le serveur de comptes gère les identités, les profils et les statistiques persistantes. Il ne simule aucune partie et ne devient pas la source de vérité des sessions de jeu.

Un résultat officiel ne peut être transmis que par le serveur ayant exécuté la simulation, au moyen d'un échange serveur à serveur. Un client ne peut pas déclarer lui-même une victoire officielle. Les parties non classées, notamment celles jouées avec des règles de triche, sont exclues des statistiques classées.

## Réseau et sécurité

Le protocole JSON versionné existant constitue la base des échanges ; il doit être complété plutôt que remplacé sans décision explicite. Les messages sont validés strictement. Le protocole distingue l'identité, la connexion, la session joueur, le salon et la partie, et prévoit les états périodiques ainsi que la resynchronisation.

Le serveur vérifie les droits à chaque opération protégée. Aucun secret partagé ni privilège ne doit être considéré comme sûr s'il est embarqué dans le client. Les secrets serveur restent dans l'environnement d'exécution du serveur.

La fréquence de simulation et la fréquence d'envoi des états sont indépendantes : le trafic réseau peut être ajusté sans modifier les règles du jeu.

## Décisions structurantes validées

- Le premier multijoueur livré est un duel 1 contre 1 sur LAN, sur un serveur lancé séparément du client.
- Le solo passe par le même chemin que le duel : un serveur indépendant, sur la boucle locale (V3).
- Le serveur de parties est l'autorité de toute partie réseau.
- Le salon est distinct de la partie.
- Chaque joueur possède son propre jeton de session et de reprise.
- Le protocole JSON V1.0 existant est la base à compléter.
- Le serveur de comptes est reporté après validation du duel LAN.
- Les parties en mode triche sont non classées.
- YAML reste le format de configuration.
- Le menu est réalisé en écrans Pygame dans une fenêtre et un processus uniques (V3, étape 2) ; Tkinter est retiré.
- Android commence par un prototype technique ; la compatibilité n'est pas présumée.

## Éléments différés ou à préciser

Le serveur de comptes, les profils authentifiés et les statistiques persistantes appartiennent à une évolution ultérieure. Le portage Android reste conditionné à un prototype technique. Les modalités précises de classement, de conservation des résultats solo et certains détails du cycle de vie réseau doivent être spécifiés avant leur mise en service ; ils ne changent pas les frontières de responsabilité décrites ici.
