# Architecture actuelle

Ce document décrit l'organisation réellement présente dans le dépôt. Il ne décrit ni les étapes restantes du développement ni l'architecture souhaitée à terme.

## Vue d'ensemble

Ce dépôt contient le serveur. Le client de jeu (Godot) est dans un dépôt séparé et ne partage avec lui que le contrat publié. Le code est organisé en trois ensembles :

- **Moteur** : règles, état d'une partie, validation des actions et simulation.
- **Serveur de parties** : gestion des salons et des sessions, connexions réseau et diffusion des états.
- **Éléments partagés** : modèles du jeu, terrain, temps de simulation et contrat des messages.

Le moteur ne dépend ni d'une interface graphique ni du transport réseau.

## Client

Le client Godot n'embarque ni moteur ni serveur : il transmet les commandes et présente l'état reçu (`client/interaction.md`). Il s'appuie sur le protocole et sur le dossier `contracts/`, généré depuis le code du serveur.

## Moteur et gestion des parties

Le moteur porte les règles communes aux deux camps, les paramètres de partie, les entités et leur évolution. Il avance par pas fixes lorsqu'un appelant le lui demande ; il ne possède pas sa propre horloge et ne connaît ni les widgets ni les sockets.

L'intelligence artificielle propose des actions. Ces actions passent par la même validation métier que les actions humaines : l'IA ne contourne pas les règles.

Le gestionnaire de parties héberge des sessions indépendantes autour du moteur. Il prend en charge leur création, leur autorisation, les actions en attente, l'avancement, les états publics et leur destruction.

## Serveur et réseau

Un serveur WebSocket autonome (`aiematour-serveur`) coordonne les connexions, les salons, les sessions de partie (solo et duel) et les échanges applicatifs. Le gestionnaire de salons porte le cycle de vie des salons ; le gestionnaire de parties porte celui des sessions de jeu.

Le serveur fait autorité sur les parties : les commandes sont vérifiées côté serveur et les états de jeu sont diffusés aux clients. Les connexions et les sessions de jeu ont des cycles de vie distincts ; une reprise de connexion est prévue par un jeton de reprise.

Le serveur répond aussi aux recherches UDP du réseau local, pour que le client trouve son adresse. Depuis Internet, il est placé derrière un proxy inverse en `wss://` et exige un code d'accès.

Le protocole applicatif repose sur des messages JSON versionnés et validés. Il distingue notamment les commandes, les résultats d'action, les états périodiques et les demandes de resynchronisation.

## Éléments partagés

Les éléments partagés définissent les camps, les personnages, le terrain, les actions, les modèles de messages et les règles de temps. Ils constituent les contrats communs entre le moteur et le serveur, et la source du contrat publié aux clients.

Le terrain et les camps sont indépendants du rôle humain ou IA : l'association d'un contrôleur à un camp relève de la configuration de la partie.

## Configuration

La configuration du serveur est un fichier YAML (`config/serveur.yaml`), complété par des options de ligne de commande.
