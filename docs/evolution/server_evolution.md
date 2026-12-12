# Architecture des serveurs --- AieMaTour

## Objectif

L'architecture distingue deux responsabilités :

-   Le **plan de contrôle et des métadonnées** : comptes, profils,
    statistiques, amis et, plus tard, matchmaking.
-   Le **plan temps réel et simulation** : serveur de parties, salons,
    validation des actions et exécution du moteur de jeu.

Cette séparation permet de faire évoluer les services indépendamment. Le
moteur de jeu ne doit pas dépendre du serveur de comptes et une partie
doit pouvoir fonctionner même si ce dernier est indisponible.

La priorité de la V1 est de disposer d'un **duel fonctionnel sur réseau
local (LAN)**. Le serveur de comptes complet et les fonctionnalités en
ligne avancées viendront ensuite.

------------------------------------------------------------------------

## 1. Les deux serveurs et leurs rôles

  -----------------------------------------------------------------------
  Composant               Rôle principal          Contraintes techniques
  ----------------------- ----------------------- -----------------------
  **Serveur de comptes**  Identité des joueurs,   API HTTP/REST et base
  (authentification,      comptes invités ou      persistante (SQLite
  profils, statistiques)  enregistrés, profils,   pour commencer,
                          historique et           PostgreSQL
                          statistiques.           éventuellement). Pas de
                          Classement Elo dans une boucle à 20 Hz.
                          version ultérieure.     

  **Serveur de parties**  Héberge le gestionnaire Transport temps réel,
                          de parties et la boucle par exemple WebSocket.
                          de simulation. Valide   État de partie
                          les actions, gère les   principalement en
                          salons et les joueurs,  mémoire pour la V1.
                          puis diffuse les        
                          snapshots.              
  -----------------------------------------------------------------------

Le serveur de parties comporte deux sous-ensembles logiques :

1.  **Gestion des salons** : présence des joueurs, création et fermeture
    des salons, invitations ou codes d'accès, état d'attente et
    lancement.
2.  **Gestion des parties** : sessions, camps, règles, actions,
    simulation, snapshots, fin de partie et reconnexion.

Un salon n'est pas une partie : le salon organise les joueurs et leur
permet de se retrouver ; la partie porte l'état du jeu et sa simulation.

### 1.1. Le moteur reste indépendant

`GestionnaireParties` et le moteur ne doivent avoir aucune dépendance à
Pygame, un framework web ou WebSocket.

Le même cœur de jeu doit pouvoir être utilisé dans les trois situations
suivantes :

-   dans le processus du client pour le solo ;
-   dans le processus du joueur hôte pour un duel LAN hébergé ;
-   dans un processus serveur indépendant pour un serveur dédié.

Le transport réseau ne doit donc être qu'une couche d'entrée et de
sortie autour du gestionnaire de parties.

------------------------------------------------------------------------

## 2. Les trois scénarios d'utilisation

### Scénario A --- Mode solo contre l'IA

-   Le client démarre localement un `GestionnaireParties` en mémoire.
-   Il n'ouvre aucun port réseau.
-   Le client appelle directement les opérations nécessaires, par
    exemple la création d'une partie et l'avancement de la simulation.
-   L'IA est exécutée localement dans le contexte de la partie.

Le compte est facultatif. En mode invité, aucune statistique distante
n'est nécessaire. Si un serveur de comptes est ajouté ultérieurement, le
client pourra éventuellement synchroniser un résumé de partie, selon une
politique définie. Les résultats d'une partie solo locale ne doivent
toutefois pas être considérés automatiquement comme des résultats
classés ou vérifiés par un serveur autoritaire.

### Scénario B --- Duel hébergé par un joueur (Listen Server)

-   Le joueur A choisit « Héberger une partie ».
-   Son application démarre un serveur de parties en arrière-plan.
-   Le serveur hébergé utilise le même `GestionnaireParties` que le mode
    solo ou le serveur dédié.
-   Le joueur B se connecte à l'adresse IP locale et au port communiqués
    par le joueur A.
-   Le joueur B envoie des intentions ou des commandes validées par le
    serveur et reçoit les snapshots.

Le joueur A est à la fois client et hôte du serveur de parties. Le
joueur B est uniquement client.

**Règle fondamentale : le serveur reste autoritaire, y compris lorsque
l'hôte joue.** Les actions de l'hôte doivent passer par la même
interface de commande et les mêmes validations que celles du joueur
distant. Le client de l'hôte ne doit pas modifier directement l'état de
la partie en contournant le serveur.

Pour une V1 limitée au LAN :

-   aucune machine VPS n'est nécessaire ;
-   aucune redirection de port sur la box n'est nécessaire ;
-   les joueurs utilisent l'adresse IP locale de l'hôte ;
-   le pare-feu de l'hôte doit autoriser les connexions entrantes sur le
    port TCP choisi.

La redirection NAT, un relais ou un VPN deviennent des sujets à traiter
seulement si les joueurs se connectent depuis des réseaux différents.

### Scénario C --- Duel sur un serveur de parties dédié

Deux clients se connectent à un processus indépendant qui héberge les
parties.

Deux politiques d'accès pourront exister :

-   **Serveur ouvert / invités acceptés** : le serveur accepte les
    joueurs sans compte distant.
-   **Serveur authentifié / classé** : le serveur exige une identité
    vérifiée et applique une politique d'accès définie par sa
    configuration.

Dans une version ultérieure avec serveur de comptes :

1.  Le client s'authentifie auprès du serveur de comptes.
2.  Il obtient un jeton d'authentification.
3.  Il rejoint le serveur de parties et présente une preuve d'identité
    ou un ticket de jeu.
4.  Le serveur de parties associe les joueurs aux camps.
5.  À la fin d'une partie admissible, le serveur de parties transmet un
    rapport au serveur de comptes.

Le serveur de parties doit rester capable de fonctionner sans serveur de
comptes lorsque sa configuration autorise les invités.

------------------------------------------------------------------------

## 3. Priorités de développement

La V1 doit valider le cœur du multijoueur avant de construire
l'infrastructure de comptes.

### V1 --- indispensable : serveur de parties LAN

-   Serveur WebSocket.
-   Handshake et vérification de la version du protocole.
-   Gestion des connexions et des joueurs.
-   Jetons de reconnexion propres aux parties.
-   Création, liste, entrée et sortie des salons.
-   Modes solo et duel sans dépendance au serveur de comptes.
-   Simulation autoritaire.
-   Actions validées côté serveur.
-   Snapshots avec distinction entre `tick` et `seq`.
-   Gestion des déconnexions, reconnexions, abandons et fins de partie.

### V1 --- facultatif : comptes minimaux

Le serveur de comptes peut être ajouté après validation du duel LAN. Il
pourra alors proposer :

-   inscription et connexion ;
-   profil simple ;
-   statistiques élémentaires ;
-   enregistrement des résultats admissibles.

Il ne doit pas retarder la mise au point du serveur de parties.

### V2 --- évolutions possibles

-   Classement Elo.
-   Matchmaking.
-   Liste d'amis.
-   Historique détaillé des matchs.
-   Serveurs publics.
-   Authentification et autorisation renforcées.
-   Vérification et supervision des résultats.
-   Déploiement sur un VPS ou une infrastructure dédiée.

------------------------------------------------------------------------

## 4. Authentification et jetons

Il faut distinguer deux types de jetons, car ils n'ont ni le même
objectif ni les mêmes droits.

### 4.1. Jeton de compte

Le jeton de compte prouve l'identité d'un joueur auprès du serveur de
comptes.

Pour une première version LAN, un jeton opaque aléatoire est suffisant.
Il peut être généré avec :

``` python
import secrets

token = secrets.token_urlsafe(32)
```

Le serveur de comptes conserve l'association entre le jeton et le
joueur, ainsi que sa date d'expiration. Il peut révoquer immédiatement
un jeton en supprimant ou invalidant cette association.

Un JWT n'est pas nécessaire pour la première version. Il pourra être
envisagé plus tard si le serveur de parties doit vérifier une identité
localement, sans contacter le serveur de comptes, à l'aide d'une
signature et de clés correctement gérées.

### 4.2. Jeton de partie / reconnexion

Le jeton de partie est distinct du jeton de compte. Il sert à retrouver
un joueur dans une partie après une coupure réseau.

Il doit être :

-   généré par le serveur avec un générateur cryptographiquement sûr ;
-   associé à une partie, un joueur et un camp précis ;
-   limité aux opérations nécessaires à cette partie ;
-   stocké côté serveur sous une forme permettant sa vérification ;
-   révocable et renouvelable après une reconnexion réussie ;
-   invalidé à la fin de la partie ou à l'expiration du délai de
    reconnexion.

Il ne doit jamais être inclus dans un snapshot ni exposé à l'autre
joueur.

Le suivi de connexion doit être fait par joueur ou par camp. Un unique
champ global comme `session.derniere_activite` ne suffit pas pour
déterminer quel joueur est déconnecté.

### 4.3. Délais distincts

Deux délais ne doivent pas être confondus :

  -----------------------------------------------------------------------
  Délai                               Fonction
  ----------------------------------- -----------------------------------
  `delai_reconnexion`                 Temps laissé à un joueur pour
                                      retrouver sa partie après une
                                      déconnexion.

  `ttl_abandon_secondes`              Durée de conservation d'une partie
                                      abandonnée avant son nettoyage.
  -----------------------------------------------------------------------

Le délai de reconnexion concerne la présence d'un joueur. Le TTL
d'abandon concerne le nettoyage des ressources d'une partie.

### 4.4. Évolution possible : ticket de jeu

Lorsque le serveur de comptes sera disponible, il sera préférable de ne
pas transmettre partout le jeton de compte principal.

Le serveur de comptes pourra délivrer un ticket de jeu de courte durée,
limité à un serveur ou à une partie. Le serveur de parties vérifiera ce
ticket et associera le joueur à son identité. Cette évolution réduit la
diffusion du jeton de compte principal.

------------------------------------------------------------------------

## 5. Serveur de comptes : API minimale future

Le serveur de comptes n'est pas une dépendance obligatoire de la V1
multijoueur.

Lorsqu'il sera développé, une API REST minimale pourra proposer :

  -----------------------------------------------------------------------
  Route indicative                    Fonction
  ----------------------------------- -----------------------------------
  `POST /inscription`                 Créer un compte.

  `POST /connexion`                   Vérifier les identifiants et
                                      délivrer un jeton de compte.

  `GET /profil`                       Lire le profil du joueur
                                      authentifié.

  `POST /resultats`                   Enregistrer un résultat transmis
                                      par un serveur de parties autorisé.
  -----------------------------------------------------------------------

La base SQLite est suffisante pour commencer sur un petit réseau local.
PostgreSQL pourra être envisagé si les besoins de déploiement ou de
concurrence augmentent.

### 5.1. Sécurité des identifiants

-   Les mots de passe doivent être hachés avec une fonction adaptée aux
    mots de passe, avec sel et paramètres de coût appropriés.
-   Le mot de passe ne doit jamais être stocké en clair.
-   Le mot de passe ne doit pas être conservé dans le fichier de
    configuration du client.
-   Les jetons doivent expirer et pouvoir être révoqués.
-   Sur un réseau non fiable ou au-delà du LAN, les échanges
    d'authentification doivent être protégés par HTTPS.

Un réseau local n'est pas une garantie de confidentialité : un échange
HTTP ordinaire peut être observé par un acteur ayant accès au trafic
réseau.

### 5.2. Vérification d'identité par le serveur de parties

Dans une version authentifiée, le serveur de parties doit vérifier le
jeton ou le ticket présenté par le client auprès du serveur de comptes,
ou vérifier sa signature localement si le mécanisme retenu le permet.

Le serveur de parties associe ensuite l'identité vérifiée à un joueur et
à un camp. Il ne doit jamais recevoir le mot de passe du joueur.

------------------------------------------------------------------------

## 6. Enregistrement fiable des résultats

Le client ne doit jamais pouvoir déclarer lui-même un résultat officiel.

Le serveur de parties est la seule autorité qui connaît l'état réel de
la simulation et qui peut déterminer le résultat d'une partie hébergée
par lui.

À la fin d'une partie admissible :

1.  Le serveur de parties construit le rapport de match.
2.  Il transmet ce rapport au serveur de comptes.
3.  Le serveur de comptes vérifie que l'émetteur est un serveur
    autorisé.
4.  Le serveur de comptes enregistre le résultat.

### 6.1. Authentification du serveur de parties

Une clé API serveur peut être utilisée entre les deux services pour une
première version. Elle doit être stockée uniquement dans la
configuration privée des serveurs, jamais dans le client distribué.

Les droits doivent être séparés :

-   un jeton joueur permet d'accéder aux fonctions autorisées pour le
    joueur ;
-   une clé ou identité de serveur autorise le serveur de parties à
    transmettre les résultats.

Une évolution pourra utiliser des identités de service et des secrets
renouvelables.

### 6.2. Idempotence

Chaque match doit posséder un identifiant unique. Le serveur de comptes
doit empêcher l'enregistrement multiple du même résultat.

Ainsi, si le serveur de parties réessaie un `POST /resultats` après une
erreur réseau, le même match ne sera pas comptabilisé deux fois.

### 6.3. Partie locale et partie invitée

Les résultats d'une partie solo locale ou d'une partie invitée ne
doivent pas être automatiquement considérés comme des résultats classés
et vérifiés.

La politique d'enregistrement doit être explicite. Une partie ne peut
contribuer aux statistiques officielles que si les conditions définies
par le serveur de comptes et le serveur de parties sont réunies.

------------------------------------------------------------------------

## 7. Configuration côté client et côté serveur

Le fichier de configuration du client doit contenir les paramètres non
secrets nécessaires à son fonctionnement.

Exemple de configuration TOML :

``` toml
[joueur]
nom = "Toto player One"
mode_invite = true

[solo]
difficulte = "normal"

[reseau]
nom_serveur = "aiematour"
ip = "192.168.1.2"
port = 4125

[comptes]
url_serveur = "http://192.168.1.10:8000"

[ui]
theme = "classic"
```

Les paramètres peuvent être adaptés à l'installation. `mode_invite`
exprime une préférence du client ; le serveur décide en dernier ressort
si les invités sont acceptés.

### 7.1. Secrets à ne pas placer dans la configuration distribuée

Ne pas placer dans le fichier de configuration versionné ou distribué :

-   mot de passe ;
-   jeton de compte ;
-   jeton de reconnexion ;
-   clé API serveur ;
-   clé d'administration ;
-   clé autorisant le mode triche.

Les jetons de session peuvent être conservés en mémoire pendant
l'exécution. Si une persistance est nécessaire, utiliser un emplacement
privé adapté au système d'exploitation et exclu du dépôt Git.

Les secrets propres au serveur doivent être fournis par un fichier privé
ou des variables d'environnement, avec des permissions d'accès
appropriées.

### 7.2. Configuration du serveur de parties

Le serveur de parties pourra notamment disposer de paramètres
équivalents à :

``` toml
[serveur]
host = "0.0.0.0"
port = 4125
auth_required = false

[reconnexion]
delai_reconnexion_secondes = 60
ttl_abandon_secondes = 300

[comptes]
url_serveur = ""
```

Les valeurs sont des exemples à ajuster. `0.0.0.0` permet d'écouter sur
les interfaces réseau de la machine ; il faut alors limiter l'accès avec
le pare-feu et ne pas exposer le service à un réseau non maîtrisé.

------------------------------------------------------------------------

## 8. Réseau local (LAN) --- périmètre de la V1

Le LAN permet de valider le multijoueur sans déployer immédiatement une
infrastructure Internet.

### 8.1. Avantages

-   Pas de VPS.
-   Pas de nom de domaine.
-   Pas de redirection NAT pour deux machines sur le même réseau local.
-   Infrastructure légère.
-   Communication directe entre les machines via leurs adresses IP
    locales.

Exemple : le joueur B rejoint le serveur hébergé par le joueur A à
l'adresse `192.168.1.50:4125`.

### 8.2. Points de configuration

-   Le serveur doit écouter sur l'interface réseau adaptée, par exemple
    `0.0.0.0`, et non uniquement sur `127.0.0.1`.
-   Le pare-feu de la machine hôte doit autoriser les connexions
    entrantes sur le port TCP choisi.
-   Le client distant doit connaître l'adresse IP locale et le port de
    l'hôte.
-   Le serveur doit limiter les connexions et valider les messages
    reçus.

La redirection de port ou un relais ne deviennent nécessaires que si les
joueurs se connectent depuis l'extérieur du réseau local.

### 8.3. Transport

WebSocket est le choix recommandé pour la première version :

-   connexion persistante et bidirectionnelle ;
-   transport de messages JSON ;
-   gestion des connexions et déconnexions ;
-   intégration simple avec le protocole déjà défini.

Le protocole applicatif reste indépendant de WebSocket. Le choix du
transport ne doit pas modifier les modèles de messages de
`commun/messages.py`.

------------------------------------------------------------------------

## 9. Simulation, tick et snapshots

Le serveur de parties est autoritaire : il valide les commandes, fait
évoluer la simulation et produit l'état communiqué aux clients.

Une fréquence de simulation de **20 Hz** constitue une valeur initiale
raisonnable à tester. Elle ne doit pas imposer la même fréquence
d'émission des snapshots.

Il faut distinguer :

-   **Tick de simulation** : progression de la partie, par exemple 20
    fois par seconde.
-   **Réception des commandes** : traitement d'une commande lorsqu'elle
    arrive, selon les règles de synchronisation du serveur.
-   **Émission des snapshots** : diffusion de l'état aux clients à une
    fréquence définie, éventuellement inférieure à celle de la
    simulation.

Tous les snapshots ne doivent pas nécessairement être envoyés à chaque
tick. La fréquence pourra être ajustée en fonction de la taille des
messages, du nombre de joueurs et des mesures de performance.

Le protocole conserve deux compteurs distincts :

-   `tick` : position de la simulation ;
-   `seq` : ordre ou numéro de séquence des messages ou snapshots émis,
    selon la convention retenue.

Ces deux valeurs ne sont pas interchangeables.

------------------------------------------------------------------------

## 10. Mode triche (`cheat_mode`)

Le mode triche doit être une propriété de la session côté serveur. Le
client ne peut pas décider seul d'activer des règles spéciales ni de
modifier les droits de la partie.

### 10.1. Politique recommandée

-   **Serveur dédié** : le mode triche est activé uniquement par sa
    configuration ou par une autorisation administrative.
-   **Hôte LAN** : l'hôte peut créer explicitement une partie non
    classée avec des règles spéciales, selon la politique du serveur.
-   **Client distant** : il ne peut pas imposer l'activation du mode
    triche.
-   **Serveur de comptes** : une partie marquée comme non classée ne
    contribue pas aux statistiques officielles.

Le serveur vérifie les droits à chaque commande privilégiée. Il ne
suffit pas d'avoir autorisé le mode triche au début de la partie.

### 10.2. Ne pas embarquer de secret dans le client

Une clé présente dans un `.env` livré avec le client n'est pas secrète :
un utilisateur peut inspecter les fichiers et extraire cette clé.

Il ne faut donc pas utiliser une `CHEAT_API_KEY` distribuée à tous les
clients comme mécanisme de sécurité.

Les autorisations doivent être contrôlées par le serveur lui-même. Dans
une partie hébergée, l'hôte configure le serveur local ; dans une partie
dédiée, l'administrateur configure le serveur dédié.

### 10.3. Effet sur les statistiques

Le serveur de parties marque la session comme non classée dès
l'activation du mode triche.

À la fin de la partie :

-   `cheat_mode = false` : le serveur peut transmettre le résultat si
    toutes les autres conditions d'admissibilité sont réunies ;
-   `cheat_mode = true` : le serveur n'envoie pas le résultat aux
    statistiques officielles.

Cette décision est prise côté serveur, jamais sur la seule déclaration
du client.

------------------------------------------------------------------------

## 11. Découpage d'implémentation recommandé

L'étape serveur peut être réalisée progressivement :

  -----------------------------------------------------------------------
  Sous-étape              Objectif                Critère de validation
  ----------------------- ----------------------- -----------------------
  4.1                     Serveur WebSocket       Un client se connecte
                          minimal                 et le serveur répond à
                                                  un `ping` par un
                                                  `pong`.

  4.2                     Handshake               Version du protocole
                                                  vérifiée ; commandes
                                                  refusées avant la fin
                                                  du handshake.

  4.3                     Connexions et jetons de Joueur identifié dans
                          partie                  une partie ;
                                                  reconnexion et
                                                  expiration testées.

  4.4                     Salons                  Création, liste,
                                                  entrée, sortie et états
                                                  du salon testés.

  4.5                     Démarrage des parties   Deux clients peuvent
                                                  démarrer un duel et
                                                  jouer via le serveur
                                                  autoritaire.

  4.6                     Déconnexion et          Déconnexion, délai de
                          synchronisation         reconnexion, abandon et
                                                  snapshots cohérents
                                                  testés.
  -----------------------------------------------------------------------

Le serveur de comptes et les statistiques officielles sont développés
après la validation de ce parcours LAN.

------------------------------------------------------------------------

## 12. Principes d'architecture à préserver

1.  **Le moteur de jeu est indépendant du transport.**
2.  **Le serveur de parties est autoritaire**, y compris lorsque l'hôte
    est également joueur.
3.  **Les salons et les parties sont deux responsabilités distinctes.**
4.  **Le serveur de comptes est facultatif** pour une partie invitée ou
    un duel LAN de V1.
5.  **Les jetons de compte et de reconnexion sont distincts.**
6.  **Les secrets ne sont jamais intégrés au client distribué.**
7.  **Les résultats officiels proviennent du serveur de parties**,
    jamais d'une déclaration du client.
8.  **Les parties avec triche sont explicitement non classées.**
9.  **La fréquence du tick et celle des snapshots sont indépendantes.**
10. **Chaque sous-étape doit être testée avant de passer à la
    suivante.**

Cette architecture permet de commencer avec un jeu solo local et un duel
LAN, puis d'ajouter progressivement les comptes, les statistiques et les
serveurs dédiés sans réécrire le moteur de jeu.
