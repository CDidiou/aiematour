# AieMaTour --- Plan de réalisation

| Version	| Contenu	                    | Nature                        |
| ---       | ---                           | ---                           |
| V1	| Solo uniquement               	| Terminé                       |
| V2	| Solo + duel LAN client/serveur	| En cours                      |
| V3	| Migration du client vers Godot	| Évolution technique           |
| V4	| Spectateurs	                    | Fonctionnalité multijoueur    |
| V5	| Serveur de comptes	            | Infrastructure                |
| V6	| IA moins aléatoire	            | Évolution du gameplay         |
| V7	| Plusieurs cartes	                | Évolution du gameplay         |


Objectif de la V2:
- mode solo et duel disponible
- client en pygame, tant pis pour le déploiement android (certainement godot)
- pas de spectateur possible, mais la possibilité doit être prévue dans l'architecture (rôle réseau, gestion des autorisation, snapshot initial, ...)
- server avec salons, pas de serveur de compte joueur, mais la possibilité doit être prévue dans l'architecture
- lan only

Infrastructure :
- Serveur de parties LAN.
- Gestionnaire de salons (simple, cad sans mécanisme de matchmaking, de visibilité publique ou d'invitations avancées).
- Gestionnaire de parties.
- Protocole WebSocket.
- Reconnexion.
- Gestion des erreurs et autorisations.
  
Exclusions fonctionnelles :
- Pas de spectateurs.
- Pas de comptes.
- Pas de matchmaking Internet.
- Pas de serveur public.
- Pas de client Android.
- Pas de nouvelle IA.
- Pas de nouvelles cartes.

Le gestionnaire de salons doit savoir gérer les participants selon leur rôle, même si seuls les joueurs existent effectivement en V2.
Il faut une abstraction conceptuelle de participant, avec un rôle, des permissions et une connexion. Pas nécessairement une hiérarchie complexe de classes.

Pour un premier duel hébergé sur un LAN, il suffit de pouvoir :
- Créer un salon.
- Communiquer son identifiant.
- Rejoindre ce salon.
- Jouer.

1 salon = 1 partie.
En revanche, le salon organise les participants, tandis que la partie porte la simulation.
Le salon organise la rencontre et les accès. La partie porte la simulation.
Salon et partie ont des cycles de vie distincts.
- Un salon peut être en attente alors que sa partie est créée mais pas encore démarrée.
- Une partie peut être terminée alors que le salon n'est pas encore fermé.
- Une connexion peut disparaître sans que le joueur perde immédiatement sa place.

| Événement	            | Salon	                    | Partie                |
| ---                   | ---                       | ---                   |
| Création	            | Créé	                    | Créée/réservée        |
| Attente adversaire	| En attente	            | Non démarrée          |
| Arrivée adversaire	| En attente de démarrage	| Prête                 |
| Démarrage	            | En cours	                | Simulation active     |
| Fin du jeu	        | Terminé	                | Terminée              |
| Nettoyage	            | Fermé	                    | Ressources libérées   |

Attention, l'implémentation actuelle est un serveur autoritaire, des connexions éphémères, des joueurs persistants pendant leur délai de reprise, et un état de partie qui survit aux connexions. Il est fixé deux joueurs maximum par salon et aucun spectateur.
Il faut vérifier si ces choix ne bloque pas les évolutions futures. L'implémentation des spectateurs ne doit pas être faite en V2, mais les choix d'architecture ne doivent pas bloquer cette évolution future (en V4).


Gestion des identités d'un joueur :
| Notion	            | Fonction                                                      |
| ---                   | ---                                                           |
| Identité de connexion	| Identifier une connexion réseau                               |
| Identité de joueur	| Identifier un participant dans une partie                     |
| Identité de compte	| Identifier durablement un utilisateur (n'existe pas en V2)    |

- joueur invité : identité temporaire (cas de la V2)
- joueur authentifié : identité persistante


## Stratégie multi-dépôts Git

Le développement d'AieMaTour évolue progressivement vers une architecture organisée autour de plusieurs dépôts Git indépendants, chacun ayant une responsabilité clairement définie.

### 1. `aiematour-server` — Serveur de jeu

Dépôt historique, il devient le projet serveur à partir de la V2.

Il contient :
- Le moteur de jeu Python et ses règles métier.
- L'IA.
- La gestion des parties et des salons.
- Le serveur réseau et le protocole de communication.
- La logique métier côté serveur.

Il reste indépendant des technologies utilisées par les clients.

### 2. `aiematour-client` — Client graphique

Créé en V3, ce nouveau dépôt accueille le client Godot.

Il contient :
- L'interface graphique.
- Le rendu du plateau et des cartes.
- Les interactions utilisateur.
- La communication avec le serveur.
- Les fonctionnalités propres au client.

Il communique avec `aiematour-server` exclusivement à travers le protocole réseau, sans dépendance directe à son code source.

### 3. `aiematour-accounts` — Gestion des comptes

Créé en V5, ce dépôt accueille le serveur de comptes et les fonctionnalités liées aux identités persistantes :
- Authentification.
- Gestion des comptes utilisateurs.
- Profils joueurs.
- Identités persistantes.

Le fonctionnement du serveur de jeu doit rester possible sans compte, notamment pour les parties en mode invité.

### 4. `aiematour-protocol` — Contrat réseau (option future)

Un quatrième dépôt pourra être créé lorsque le protocole sera suffisamment stabilisé et que le partage de ses définitions entre serveur et client justifiera une extraction.

Il centralisera alors les contrats de communication :
- Définitions des messages et événements.
- Schémas des commandes et snapshots.
- Versions du protocole.
- Éventuellement, modèles ou définitions générés pour les différentes technologies.

Cette séparation n'est pas nécessaire dès le départ : le protocole reste documenté dans `aiematour-server` tant que son évolution le justifie.

### Principes directeurs

- Chaque dépôt possède son propre cycle de développement et de versionnement.
- Les projets communiquent par des interfaces et contrats explicites.
- Le client ne dépend jamais directement du code du serveur.
- Le serveur de jeu reste autonome vis-à-vis du serveur de comptes.
- Les évolutions du protocole doivent préserver autant que possible la compatibilité entre versions.

**Objectif :** obtenir un écosystème modulaire dans lequel le serveur de jeu, le client graphique et la gestion des comptes peuvent évoluer indépendamment, tout en conservant des contrats d'intégration maîtrisés.

**Compatibilité et versionnement :** Chaque dépôt possède son propre versionnement, indépendant de celui des autres projets. Il est néanmoins nécessaire de maintenir une compatibilité maîtrisée entre les différentes versions du client, du serveur et du protocole réseau. Le serveur doit notamment définir les versions de protocole acceptées, tandis que le client doit pouvoir identifier la version du serveur auquel il se connecte. Toute évolution du protocole devra prendre en compte la compatibilité ascendante et descendante lorsque cela est possible, et prévoir un mécanisme explicite de rejet en cas d'incompatibilité. L'objectif est de permettre aux différents composants d'évoluer et d'être déployés indépendamment, sans imposer systématiquement une mise à jour simultanée de tous les dépôts.

Il faut distinguer plusieurs types de versions pour gérer la compatibilité.
1. Versions fonctionnelles
Elles définissent ce que le joueur peut réellement faire.
- V1 : Solo.
- V2 : Solo + duel LAN.
- V3 : Multijoueur enrichi (spectateurs, si retenus).
- V4 : Services utilisateurs (comptes, profils, statistiques).

2. Chantiers techniques
Ils définissent les transformations de l'architecture.
- Client réseau.
- Migration Tkinter vers Pygame.
- Portage éventuel vers Godot.
- Packaging desktop et Android.
- Déploiement serveur.

3. Évolutions du gameplay
Elles définissent les fonctionnalités de jeu.
- Amélioration de l'IA.
- Nouvelles cartes.
- Nouveaux personnages.
- Nouveaux modes de jeu.



## (V2) Étape 1 — Intégrer le client réseau

### Phase A — Découpler le client de l'hébergement local

**Travail**
- Définir une interface commune de partie, indépendante du mode d'hébergement.
- Implémenter un adaptateur local s'appuyant sur `GestionnaireParties`.
- Faire évoluer le client graphique pour utiliser exclusivement cette interface.
- Découpler le rendu de l'objet moteur `Partie` en utilisant un état destiné à l'affichage.
- Unifier les chemins de soumission des commandes.
- Préserver intégralement le fonctionnement du mode solo.

L'interface de partie doit représenter les besoins du client, pas les mécanismes internes du gestionnaire.
Par exemple, le client doit pouvoir demander un placement sans connaître :
- le jeton propriétaire ;
- l'identifiant interne de session ;
- le mécanisme de mise en file du gestionnaire ;
- le fonctionnement des ticks du moteur.
Ces détails appartiennent à l'adaptateur local ou réseau.

**Critère de sortie :** le mode solo fonctionne à travers la nouvelle interface, sans dépendance directe du client graphique envers `GestionnaireParties`, `SessionPartie` ou `Partie`.


Entre la phase A et la phase B, on réalise l'étape 1 bis: suppression de Tkinter, menu Pygame, tactile, redimensionnement et ressources. !
Ainsi:
- on stabilise l'environnement graphique
- on élimine le fonctionnement en sous-processus
- on règle les problématiques tactiles et de redimensionnement
- on peux concevoir le transport réseau directement pour l'architecture graphique définitive
- on évite de devoir adapter deux fois certaines parties du client

### Phase B — Implémenter l'adaptateur réseau

B1 : l'adaptateur PartieReseau, sans interface graphique, testé contre le serveur existant juste après A.
B2 : les écrans de salon, construits dans le nouveau menu Pygame.

**Travail**
- Implémenter le client WebSocket.
- Créer l'adaptateur `PartieReseau`.
- Isoler les opérations réseau de la boucle graphique Pygame.
- Intégrer les snapshots et événements.
- Corréler les commandes avec leurs résultats définitifs.
- Gérer les pertes de connexion, les reconnexions et les erreurs métier.
- Tester le fonctionnement du client contre le serveur LAN.

**Critère de sortie :** le client rejoint un salon, joue, reçoit les résultats des commandes et se reconnecte conformément aux décisions.

**Tag :** `lan-client-v1`

## (V2) Étape 1bis --- Remplacer Tkinter par un menu entièrement Pygame

Cette étape peut être préparée entre les étapes 1 B1 à 1 B2, dès que
les contrats client sont suffisamment stables. Elle ne doit pas retarder
la validation du duel LAN.

**Travail** - remplacer le menu Tkinter par un menu Pygame ; - reprendre
les fonctions du menu existant ; - supprimer le lancement du jeu en
sous-processus depuis Tkinter ; - intégrer contrôles tactiles et
redimensionnement ; - tester les transformations entre coordonnées
logiques et physiques ; - maintenir un parcours desktop complet pendant
la migration ; - tester chargement et libération des ressources.

**Critère de sortie :** jeu lançable et pilotable depuis une interface
Pygame complète, sans menu Tkinter ni sous-processus.

**Tag :** `pygame-menu-v1`

## (V2) Étape 2 --- Valider et durcir le duel LAN

**Travail** - essais de bout en bout sur deux machines ; - départs,
retours et déconnexions ; - suspension commune et abandon après 60
secondes ; - salons complets, départ du propriétaire et transfert de
propriété ; - erreurs de protocole et refus métier ; - snapshots,
séquences et resynchronisation ; - correction des problèmes de
concurrence et de stabilité.

**Critère de sortie :** duel LAN complet validé, y compris les scénarios
de déconnexion et reconnexion.

**Tag :** `lan-v1`

## (V2) Étape 3 --- Mettre en place les comptes

À détailler dans une roadmap dédiée après stabilisation du duel LAN. Les
comptes ne doivent pas être un prérequis au fonctionnement du duel
invité.

**Critère de sortie :** comptes et cycle de vie testés, sans régression
du solo ni du mode invité.

**Tag :** `accounts-v1`

## (V2) Étape 4 --- Refaire et valider le déploiement Android

À commencer après stabilisation du menu Pygame.

**Travail** - réécrire `android_deployment.md` selon l'architecture
réelle ; - décrire le parcours actuel : sélection d'une carte puis choix
d'un point du terrain ; - définir un point d'entrée mobile Pygame, sans
Tkinter ni sous-processus ; - inventorier et vérifier Pygame, Pydantic,
PyYAML, TOML, YAML et les ressources ; - vérifier le chargement des
configurations et ressources dans le paquet Android ; - choisir et
valider le client WebSocket compatible Android ; - vérifier le cycle de
vie et les reprises après interruption.

**Critère de sortie :** APK prototype démarrant, affichant le menu et
permettant de jouer ; réseau validé s'il fait partie du périmètre du
prototype.

**Tag :** `android-prototype-v1`

## (V2) Étape 5 --- Préparer l'ouverture Internet

Après validation du duel LAN, réaliser une revue spécifique de la
sécurité, de l'hébergement, de l'observabilité, de la protection contre
les abus et de la gestion des versions.

**Critère de sortie :** déploiement distant documenté, sécurisé,
supervisé et validé par des tests de bout en bout.

**Tag :** `internet-beta-v1`


## (V2) Tags Git


|    Ordre | Étape                       | Tag |
|  ------- | --------------------------- | ------------------------- |
|        1 | Client réseau               | `feat_game_client` |
|     1bis | Menu entièrement Pygame     | `feat_pygame_menu` |
|        2 | Validation du duel LAN      | `feat_lan_duel_hardening` |
|        3 | Comptes                     | `feat_accounts` |
|        4 | Prototype Android           | `feat_android_prototype` |
|        5 | Ouverture Internet          | `feat_internet` |



