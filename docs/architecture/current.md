# Architecture actuelle

Ce document décrit l'organisation réellement présente dans le dépôt. Il ne décrit ni les étapes restantes du développement ni l'architecture souhaitée à terme.

## Vue d'ensemble

L'application est organisée en cinq ensembles :

- **Client** : menu et interface de jeu, collecte des entrées et présentation de l'état.
- **Moteur** : règles, état d'une partie, validation des actions et simulation.
- **Serveur de parties** : gestion des salons et des sessions, connexions réseau et diffusion des états.
- **Éléments partagés** : modèles du jeu, terrain, temps de simulation et contrat des messages.
- **Ressources et configuration** : paramètres de l'application, thèmes et accès aux ressources graphiques et audio.

Le moteur ne dépend pas des interfaces graphiques ni du transport réseau. Il peut être utilisé par un gestionnaire de partie local ou par le serveur.

## Client

Le client desktop est une application Pygame unique : une fenêtre, une boucle (`client/application.py`) et des écrans qui s'enchaînent (accueil, saisie, cartes, réglages, session). Aucun sous-processus de jeu ni Tkinter.

La boucle Pygame traite les événements, fait progresser l'adaptateur de partie, récupère les résultats et la vue, puis demande le rendu. Le rendu et les contrôles ne portent pas les règles métier : ils présentent l'état et transmettent les demandes d'action.

Une interface commune de partie (`PartieClient`) isole la boucle graphique du transport. Son adaptateur, `PartieReseau`, traduit les messages reçus en vue de jeu et transmet les actions au serveur. La liaison réseau est asynchrone du point de vue de la boucle graphique ; les états reçus sont tamponnés et interpolés. Le client ne contient plus ni moteur ni adaptateur local.

Le solo et le duel LAN passent tous deux par `SessionDuel` (`client/session_duel.py`), qui possède l'unique liaison au serveur et enchaîne les phases connexion → salon → partie → retour au salon. Le solo crée un salon solo et se déclare prêt ; le duel crée un salon (`SessionDuel.creer`) ou rejoint celui dont on a le code, ou que l'on choisit dans la liste (`SessionDuel.rejoindre`). Le serveur génère un code de salon court. Pour le solo et la création, un serveur pas encore lancé est attendu : la session réessaie sa connexion. Le client ne démarre ni n'arrête aucun serveur ; le joueur saisit adresse et port. `PartieReseau` ne reçoit que les messages de jeu, par une façade de la session. Le menu collecte pseudo, adresse et port (`EcranSalons` et `EcranSaisie` dans `ecrans_menu.py`, validation dans `parametres_duel.py`), crée la session (`duel_app.creer_session`) et l'affiche dans `EcranSession` (`ecran_session.py`) ; les écrans du salon et la sortie de partie sont dans `ecrans_duel.py`.

## Moteur et gestion des parties

Le moteur porte les règles communes aux deux camps, les paramètres de partie, les entités et leur évolution. Il avance par pas fixes lorsqu'un appelant le lui demande ; il ne possède pas sa propre horloge et ne connaît ni les widgets ni les sockets.

L'intelligence artificielle propose des actions. Ces actions passent par la même validation métier que les actions humaines : l'IA ne contourne pas les règles.

Le gestionnaire de parties héberge des sessions indépendantes autour du moteur. Il prend en charge leur création, leur autorisation, les actions en attente, l'avancement, les états publics et leur destruction. En mode local, il est détenu par l'adaptateur local du client.

## Serveur et réseau

Un serveur WebSocket exécutable indépendamment est présent. Il coordonne les connexions, les salons, les sessions de duel et les échanges applicatifs. Le gestionnaire de salons porte le cycle de vie des salons ; le gestionnaire de parties porte celui des sessions de jeu.

Le serveur fait autorité sur les parties réseau : les commandes sont vérifiées côté serveur et les états de jeu sont diffusés aux clients. Les connexions et les sessions de jeu ont des cycles de vie distincts ; une reprise de connexion est prévue par un jeton de reprise.

Le protocole applicatif repose sur des messages JSON versionnés et validés. Il distingue notamment les commandes, les résultats d'action, les états périodiques et les demandes de resynchronisation.

## Éléments partagés

Les éléments partagés définissent les camps, les personnages, le terrain, les actions, les modèles de messages et les règles de temps. Ils constituent les contrats communs entre le moteur, le client et le serveur.

Le terrain et les camps sont indépendants du rôle humain ou IA : l'association d'un contrôleur à un camp relève de la configuration de la partie.

## Ressources et configuration

La configuration applicative et la configuration du serveur sont fondées sur YAML. Le système de ressources fournit une interface commune de chargement et de mise en cache des images, polices et sons, avec un adaptateur Pygame.
