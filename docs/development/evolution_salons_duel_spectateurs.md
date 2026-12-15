# Évolution du système de salons : duel, IA de remplacement et spectateurs

**Statut :** proposition de conception à intégrer aux décisions et
spécifications du projet\
**Périmètre :** salons réseau, création de partie, affectation des
camps, démarrage automatique contre l'IA et spectateurs\
**Objectif :** fixer le comportement attendu avant l'implémentation du
gestionnaire de salons et de l'intégration réseau.

------------------------------------------------------------------------

## 1. Objectifs

Cette évolution doit permettre à un joueur de lancer facilement une
partie en mode duel, même si aucun adversaire humain n'est disponible
immédiatement.

Le système doit également permettre à des spectateurs de rejoindre un
salon ou une partie déjà commencée, sans intervenir dans le jeu.

Les principes directeurs sont les suivants :

-   un salon est le point de rencontre et de découverte d'une partie ;
-   le créateur du salon occupe toujours le camp A ;
-   un second joueur humain peut prendre le camp B pendant la période
    d'attente ;
-   si aucun adversaire humain ne rejoint à temps, une IA prend le camp
    B ;
-   les spectateurs peuvent rejoindre avant ou après le démarrage ;
-   une partie possède une seule simulation et un état autoritaire géré
    par le serveur ;
-   les spectateurs disposent uniquement d'un accès en lecture.

## 2. Terminologie

Il faut distinguer les notions suivantes.

### 2.1 Salon

Le **salon** représente l'espace réseau dans lequel les joueurs se
retrouvent et auquel les spectateurs peuvent accéder.

Il porte notamment :

-   un identifiant unique ;
-   le mode de jeu ;
-   son état (attente, partie en cours, terminé/fermé) ;
-   le joueur créateur ;
-   les participants joueurs ;
-   les spectateurs ;
-   les paramètres de lancement, dont le délai d'attente ;
-   la référence vers la partie associée.

### 2.2 Partie

La **partie** représente une session de jeu déterminée : ses camps, ses
participants, son état et sa simulation.

La création d'un salon en mode duel entraîne la création ou la
réservation de la partie associée. En revanche, la création de cet objet
ne signifie pas nécessairement que la simulation démarre immédiatement.

Il faut donc distinguer :

1.  la création du salon et de sa partie associée ;
2.  la période d'attente d'un adversaire ;
3.  le démarrage effectif de la simulation.

### 2.3 Joueur

Un **joueur** occupe un camp et peut envoyer des actions de jeu
autorisées par les règles.

### 2.4 Spectateur

Un **spectateur** est associé à un salon ou à une partie, mais ne
possède aucun camp et ne peut envoyer aucune action de jeu.

### 2.5 Connexion

Une **connexion** est le canal réseau utilisé par un joueur ou un
spectateur. Elle ne doit pas être confondue avec l'identité du
participant ni avec son rôle dans la partie.

La déconnexion d'un spectateur ne doit jamais affecter la simulation.

------------------------------------------------------------------------

## 3. Parcours de création d'un duel

### 3.1 Création

1.  Un client choisit le mode **Duel**.
2.  Il demande au serveur de créer un salon.
3.  Le serveur crée le salon et la partie qui lui est associée.
4.  Le créateur est inscrit comme joueur du camp **A**.
5.  Le camp **B** reste disponible pour un second joueur humain.
6.  Le salon passe à l'état `attente_adversaire` (ou à un état
    équivalent clairement défini).
7.  Le serveur démarre le délai d'attente configuré.

Le créateur est donc toujours le camp A, indépendamment de l'ordre
d'arrivée ultérieur des autres participants.

### 3.2 Arrivée d'un second joueur humain

Si un second joueur rejoint le salon avant l'expiration du délai :

1.  le serveur vérifie que le salon accepte encore un joueur ;
2.  le joueur est affecté au camp B ;
3.  le salon cesse d'attendre un adversaire ;
4.  le délai d'attente est annulé ;
5.  la partie démarre avec deux joueurs humains.

Le serveur doit empêcher qu'un troisième joueur soit inscrit comme
joueur dans ce duel.

### 3.3 Expiration du délai sans adversaire

Si aucun second joueur humain n'a rejoint lorsque le délai expire :

1.  le serveur vérifie que le salon est toujours en attente et que le
    camp B est toujours libre ;
2.  il affecte une IA au camp B ;
3.  il démarre la simulation ;
4.  il informe les clients concernés du démarrage et du type
    d'adversaire.

L'IA est un participant de la partie, mais pas une connexion réseau ni
un membre humain du salon.

L'expiration du délai ne doit pas démarrer une seconde fois la partie si
un autre événement a déjà provoqué son démarrage. Le démarrage doit être
une transition atomique et idempotente.

### 3.4 Le joueur humain rejoint après le démarrage contre l'IA

Pour la première version, un joueur humain qui arrive après le démarrage
ne remplace pas l'IA et ne prend pas le camp B.

Il peut rejoindre comme spectateur si les règles d'accès du salon
l'autorisent. Cette règle évite de devoir gérer le remplacement d'un
participant en pleine partie.

Un éventuel mécanisme de remplacement de l'IA par un joueur humain
pourra être étudié ultérieurement, mais il est hors périmètre de cette
proposition.

------------------------------------------------------------------------

## 4. Mode Duel et mode Solo

Le mode Duel doit rester distinct du mode Solo, même si une IA peut
finalement occuper le camp B dans les deux cas.

-   **Solo :** le joueur affronte une IA dès la
    création/l'initialisation de la partie. Il n'y a pas de période
    d'attente d'un adversaire humain.
-   **Duel avec adversaire humain :** le créateur joue en A et le second
    joueur humain joue en B.
-   **Duel avec remplacement IA :** le créateur joue en A ; si aucun
    adversaire humain ne rejoint avant l'échéance, une IA prend B.

Cette distinction doit être conservée dans les métadonnées de la partie
et, si nécessaire, dans les statistiques et les résultats. Une victoire
contre une IA après attente ne doit pas être automatiquement assimilée à
une victoire en duel humain.

------------------------------------------------------------------------

## 5. Règles des spectateurs

### 5.1 Accès

Un spectateur ne crée pas de salon.

Il peut :

-   consulter la liste des salons auxquels il a accès ;
-   sélectionner un salon en attente ou une partie en cours ;
-   demander à rejoindre en tant que spectateur ;
-   quitter le salon à tout moment.

Le protocole doit identifier explicitement la demande comme une entrée
en mode spectateur. Le serveur ne doit jamais déduire le rôle uniquement
de la disponibilité d'un camp.

### 5.2 Arrivée avant le démarrage

Un spectateur peut rejoindre un salon pendant l'attente d'un adversaire.

Il est alors inscrit comme spectateur du salon. Il reçoit les
informations nécessaires pour afficher l'état d'attente et est informé
du démarrage de la partie.

Sa présence ne doit pas :

-   occuper une place de joueur ;
-   annuler ou prolonger le délai d'attente ;
-   modifier l'affectation des camps ;
-   déclencher le démarrage de la partie.

### 5.3 Arrivée pendant une partie

Un spectateur peut rejoindre une partie déjà commencée.

À son admission, le serveur lui envoie :

1.  un snapshot complet de l'état courant de la partie ;
2.  les métadonnées nécessaires à l'affichage (état, camps,
    participants, statut de la partie) ;
3.  puis les événements ou snapshots suivants selon le mécanisme de
    synchronisation normal.

Le spectateur n'a pas à recevoir ni à rejouer tout l'historique de la
partie. Le snapshot courant lui permet de se synchroniser immédiatement.

### 5.4 Lecture seule et informations visibles

Le spectateur ne peut :

-   choisir un camp ;
-   se déclarer prêt ;
-   envoyer une action de jeu ;
-   modifier les paramètres de la partie ;
-   déclencher ou annuler le démarrage ;
-   agir au nom d'un joueur.

Le serveur doit vérifier les autorisations côté serveur pour chaque
message entrant. Masquer les commandes dans l'interface client ne
constitue pas une protection suffisante.

Tous les spectateurs d'une même partie voient le même état public. Cette
règle suppose qu'aucune information secrète propre à un camp ne soit
diffusée dans le flux spectateur. Si le jeu introduit ultérieurement des
informations cachées, il faudra définir une politique de visibilité
spécifique.

### 5.5 Déconnexion

La déconnexion d'un spectateur :

-   retire sa connexion des abonnés de la partie ;
-   ne suspend pas la partie ;
-   ne modifie pas les camps ;
-   ne déclenche ni abandon ni transfert de propriété ;
-   ne change pas le délai d'attente.

La reconnexion d'un spectateur peut être traitée comme une nouvelle
admission suivie de l'envoi d'un snapshot complet.

### 5.6 Fin de partie

Comportement proposé : les spectateurs peuvent rester connectés après la
fin de la simulation et consulter l'état final jusqu'à la fermeture du
salon ou leur départ.

Le serveur doit ensuite fermer proprement le salon et notifier les
connexions restantes.

------------------------------------------------------------------------

## 6. Capacités et rôles

La capacité des joueurs et celle des spectateurs doivent être deux
paramètres distincts.

Pour un duel :

-   nombre maximal de joueurs humains : **2** ;
-   camp A : créateur du salon ;
-   camp B : second joueur humain ou IA ;
-   nombre maximal de spectateurs : paramètre configurable, avec une
    limite serveur ;
-   une IA n'occupe pas une place de joueur humain connecté.

La valeur exacte du nombre maximal de spectateurs reste à fixer. Il est
préférable de prévoir une limite configurable plutôt que d'accepter un
nombre illimité de connexions.

Le champ actuel `capacite_max` ne doit donc plus représenter
indistinctement tous les participants. Il faut le remplacer ou le
compléter par des champs explicites, par exemple :

-   `capacite_joueurs` ;
-   `capacite_spectateurs`.

Les noms définitifs doivent être harmonisés dans les modèles et les
messages du protocole.

------------------------------------------------------------------------

## 7. États et transitions proposés

Les états du salon et ceux de la partie doivent être distingués, même
s'ils sont liés.

### 7.1 États du salon

  -----------------------------------------------------------------------
  État                                Signification
  ----------------------------------- -----------------------------------
  `attente_adversaire`                Le créateur est en camp A ; le
                                      serveur attend un joueur B ou
                                      l'expiration du délai.

  `pret_a_demarrer`                   Les deux joueurs humains sont
                                      présents et les conditions de
                                      démarrage sont remplies.

  `en_cours`                          La simulation est démarrée. Les
                                      spectateurs peuvent rejoindre.

  `termine`                           La simulation est terminée ; l'état
                                      final peut rester consultable.

  `ferme`                             Le salon n'accepte plus de
                                      participants et ses ressources
                                      peuvent être libérées.
  -----------------------------------------------------------------------

Les noms sont indicatifs ; le projet peut retenir une nomenclature
différente, à condition de conserver des transitions non ambiguës.

### 7.2 Transitions principales

-   Création d'un duel : `inexistant` → `attente_adversaire`.
-   Arrivée du joueur B : `attente_adversaire` → `pret_a_demarrer` →
    `en_cours`.
-   Expiration du délai : `attente_adversaire` → affectation de l'IA en
    B → `en_cours`.
-   Fin de simulation : `en_cours` → `termine`.
-   Fermeture : `termine` → `ferme`.

L'arrivée ou le départ d'un spectateur ne change pas l'état du salon ou
de la partie.

Le serveur doit arbitrer les courses entre l'arrivée du joueur B et
l'expiration du délai. Une seule des deux issues doit gagner : soit le
joueur humain occupe B, soit l'IA occupe B. Il ne doit jamais être
possible d'avoir les deux.

------------------------------------------------------------------------

## 8. Responsabilités des composants serveur

### 8.1 Gestionnaire de salons

Le gestionnaire de salons est responsable de :

-   créer le salon et demander la création/réservation de sa partie ;
-   inscrire le créateur comme joueur A ;
-   gérer l'attente d'un adversaire ;
-   déclencher l'expiration du délai ;
-   accepter ou refuser les demandes d'entrée comme joueur ou spectateur
    ;
-   gérer les capacités distinctes ;
-   maintenir la liste des participants et leurs rôles ;
-   fermer le salon selon les règles de cycle de vie.

Il ne doit pas exécuter lui-même la logique de simulation.

### 8.2 Gestionnaire de parties

Le gestionnaire de parties est responsable de :

-   créer et conserver la partie associée au salon ;
-   initialiser les camps et les contrôleurs (humain ou IA) ;
-   démarrer une seule fois la simulation ;
-   maintenir l'état autoritaire ;
-   signaler la fin de partie ;
-   fournir un snapshot complet à un nouvel abonné.

### 8.3 Diffusion réseau

La couche réseau doit pouvoir diffuser les mises à jour d'une partie à
plusieurs connexions :

-   les connexions des joueurs ;
-   les connexions des spectateurs.

Les autorisations d'émission restent différentes selon le rôle. La
diffusion vers les spectateurs ne doit pas leur donner le droit
d'émettre des actions de jeu.

### 8.4 Client

Le client doit représenter clairement le rôle courant :

-   joueur A ;
-   joueur B ;
-   spectateur.

En mode spectateur, les contrôles d'action doivent être désactivés ou
absents. Le client doit néanmoins continuer à traiter les snapshots,
événements, erreurs et notifications de fin de partie.

------------------------------------------------------------------------

## 9. Évolutions du protocole

Les noms ci-dessous sont des propositions fonctionnelles à aligner sur
la nomenclature déjà présente dans `docs/protocol/specification.md` et
`docs/protocol/implementation.md`.

### 9.1 Création de salon

La demande de création en mode duel doit porter les paramètres utiles,
notamment :

-   mode `duel` ;
-   délai d'attente avant remplacement par l'IA ;
-   capacité maximale de spectateurs, ou utilisation d'une valeur
    serveur par défaut ;
-   éventuellement visibilité publique/privée, selon la politique
    retenue.

La réponse doit fournir l'identifiant du salon, le rôle `joueur`, le
camp A, l'état d'attente et l'échéance du délai.

### 9.2 Liste des salons

La représentation publique d'un salon doit permettre de distinguer :

-   salon en attente d'adversaire ;
-   partie en cours ;
-   partie terminée ;
-   nombre de joueurs humains ;
-   présence d'une IA comme adversaire ;
-   nombre de spectateurs, si cette information est publiée ;
-   places de spectateurs disponibles, si la capacité est visible.

Il faut éviter de diffuser des informations internes ou privées qui ne
sont pas nécessaires à la découverte des salons.

### 9.3 Entrée dans un salon

La demande d'entrée doit spécifier le rôle souhaité, par exemple :

-   `joueur` : uniquement si le salon attend encore un joueur humain et
    qu'une place est disponible ;
-   `spectateur` : si l'accès spectateur est autorisé et qu'une place
    est disponible.

Une demande de rôle invalide ou impossible doit produire une erreur
protocolaire explicite.

### 9.4 Démarrage

Le serveur doit notifier les participants du démarrage, avec au minimum
:

-   l'identifiant de la partie ;
-   le statut de démarrage ;
-   le type de contrôleur du camp B (`humain` ou `ia`) ;
-   les informations nécessaires à la synchronisation initiale.

### 9.5 Synchronisation d'un spectateur

Après admission d'un spectateur dans une partie en cours, le serveur
envoie un snapshot complet avant les mises à jour incrémentales
suivantes.

L'ordre snapshot/événements doit être défini précisément pour éviter
qu'un événement récent soit perdu ou appliqué deux fois. Il faut
réutiliser les mécanismes de séquence, de tick et de resynchronisation
déjà prévus dans le protocole.

### 9.6 Autorisations

Toute action de jeu reçue d'une connexion ayant le rôle `spectateur`
doit être refusée côté serveur avec une erreur explicite. Le rejet ne
doit pas modifier l'état de la partie.

------------------------------------------------------------------------

## 10. Délai d'attente

Le délai est déclenché à la création du salon, lorsque le créateur est
inscrit en A.

**Valeur proposée pour la première version : 30 secondes**, configurable
côté serveur. Cette valeur est une proposition à valider, et non une
contrainte technique.

Le serveur doit :

-   conserver l'heure d'échéance ;
-   annoncer cette échéance au créateur ;
-   annuler le délai si un joueur humain rejoint et occupe B ;
-   déclencher l'affectation de l'IA si le délai expire alors que B est
    toujours libre ;
-   garantir que le démarrage ne peut se produire qu'une fois.

Une option permettant au créateur d'annuler le lancement automatique
peut être ajoutée, mais elle n'est pas indispensable au fonctionnement
de base. Si elle est retenue, son effet doit être explicite : fermeture
du salon, prolongation de l'attente ou maintien en attente sans
échéance.

Le délai doit être piloté par le serveur, jamais par le seul chronomètre
du client.

------------------------------------------------------------------------

## 11. Déconnexion du créateur et du joueur B

Les règles existantes de déconnexion et de reconnexion doivent être
conservées autant que possible, mais distinguées selon l'état du salon.

Points à spécifier :

-   si le créateur se déconnecte pendant l'attente, le salon est-il
    fermé immédiatement ou conservé pendant la fenêtre de reconnexion
    prévue par le protocole ?
-   si le créateur ne revient pas, faut-il annuler le salon ?
-   si le joueur B se déconnecte pendant la partie, les règles
    habituelles de suspension/reconnexion s'appliquent-elles ?
-   une IA de remplacement en cours de partie est-elle autorisée ?
    **Hors périmètre de cette proposition** : ne pas confondre cette
    possibilité avec l'IA qui prend B avant le démarrage.

Ces cas doivent être harmonisés avec les règles de reconnexion déjà
décrites dans les décisions réseau.

------------------------------------------------------------------------

## 12. Visibilité et découverte des salons

Le mécanisme de découverte existant peut être conservé :

1.  le client demande la liste des salons ;
2.  le serveur retourne les salons auxquels ce client a le droit
    d'accéder ;
3.  le client sélectionne un salon ;
4.  il demande à le rejoindre avec l'identifiant du salon et le rôle
    souhaité.

La visibilité publique/privée reste une décision produit à formaliser.
Pour une première version simple, il est possible de rendre les salons
publics visibles dans la liste et de réserver les salons privés à une
invitation ou à un code. Cette proposition ne doit pas être considérée
comme déjà actée.

Un spectateur n'a pas besoin de connaître à l'avance l'identifiant du
salon : il peut le découvrir dans la liste si le salon est visible et
accessible.

------------------------------------------------------------------------

## 13. Impacts sur la documentation existante

Les documents suivants doivent être mis en cohérence.

### `docs/protocol/decisions.md`

-   réviser la décision V1 qui limite un salon à deux participants et
    interdit les spectateurs ;
-   confirmer deux joueurs humains maximum et une capacité spectateurs
    distincte ;
-   définir les règles d'arrivée d'un spectateur en cours de partie ;
-   définir l'affectation automatique de l'IA en B à l'expiration du
    délai ;
-   définir les règles de déconnexion pendant l'attente.

### `docs/protocol/specification.md`

-   préciser les parcours de création, découverte et entrée ;
-   introduire le rôle demandé à l'entrée (`joueur` ou `spectateur`) ;
-   décrire les états du salon ;
-   définir les notifications de démarrage et de fin ;
-   préciser l'envoi du snapshot initial au spectateur.

### `docs/protocol/implementation.md`

-   faire évoluer `SalonPublic` ;
-   distinguer les joueurs humains, les contrôleurs IA et les
    spectateurs ;
-   remplacer ou compléter `capacite_max` par des capacités distinctes ;
-   préciser les champs de rôle et de camp ;
-   mettre à jour les schémas de création, de liste et d'entrée.

### `docs/server/lobby_manager.md`

-   formaliser le cycle de vie du salon ;
-   ajouter la gestion des spectateurs ;
-   ajouter le délai d'attente et son expiration ;
-   définir l'arbitrage entre arrivée du joueur B et expiration ;
-   séparer capacité joueurs et capacité spectateurs ;
-   préciser le traitement des déconnexions.

### `docs/server/game_manager.md` et `docs/server/simulation_loop.md`

-   préciser que la partie peut être créée avant le démarrage de la
    simulation ;
-   formaliser le démarrage unique avec deux contrôleurs (humain/humain
    ou humain/IA) ;
-   préciser la fourniture d'un snapshot à une nouvelle connexion
    spectateur ;
-   vérifier que la diffusion des états couvre plusieurs connexions.

### `docs/server/lan_server.md`

-   préciser l'association entre connexions, rôles et parties ;
-   appliquer les autorisations côté serveur ;
-   diffuser les mises à jour aux joueurs et aux spectateurs ;
-   traiter les demandes d'entrée et les erreurs associées.

------------------------------------------------------------------------

## 14. Tests à prévoir

### Création et affectation des camps

-   le créateur est toujours affecté au camp A ;
-   le salon et la partie associée sont créés ;
-   le camp B reste libre pendant l'attente ;
-   un second joueur rejoint et reçoit B ;
-   aucun troisième joueur humain ne peut rejoindre comme joueur.

### Délai et IA

-   le délai démarre à la création du salon ;
-   l'arrivée du joueur B annule le délai ;
-   l'expiration sans joueur B affecte l'IA au camp B ;
-   une course entre arrivée du joueur B et expiration ne produit jamais
    deux occupants en B ;
-   le démarrage de la simulation ne se produit qu'une fois ;
-   le délai est contrôlé côté serveur.

### Spectateurs

-   un spectateur peut rejoindre un salon en attente ;
-   sa présence ne modifie pas le délai ;
-   un spectateur peut rejoindre une partie en cours ;
-   il reçoit un snapshot complet à l'admission ;
-   il reçoit ensuite les mises à jour dans le bon ordre ;
-   il ne peut envoyer aucune action de jeu ;
-   un spectateur ne consomme pas de place joueur ;
-   la limite de spectateurs est respectée ;
-   sa déconnexion n'a aucun effet sur la simulation ;
-   il peut consulter l'état final selon la règle retenue.

### Déconnexions et cycle de vie

-   déconnexion du créateur pendant l'attente ;
-   reconnexion du créateur avant expiration de la fenêtre autorisée ;
-   départ volontaire du créateur ;
-   déconnexion du joueur B pendant une partie ;
-   fermeture du salon et libération des ressources ;
-   départ de tous les spectateurs.

------------------------------------------------------------------------

## 15. Décisions restant à valider

Les éléments suivants sont des propositions ou des points encore ouverts
; ils ne doivent pas être considérés comme des décisions déjà actées.

  -----------------------------------------------------------------------
  Sujet                   Proposition de départ   À valider
  ----------------------- ----------------------- -----------------------
  Délai d'attente         30 secondes,            Oui
                          configurable côté       
                          serveur                 

  Réglage du délai par le Non en première version Oui
  créateur                                        

  Capacité joueurs        2 joueurs humains       À confirmer dans les
                          maximum                 décisions

  Capacité spectateurs    Limite configurable     Fixer la valeur par
                          côté serveur            défaut et le maximum

  Arrivée tardive d'un    Spectateur uniquement ; Oui
  joueur                  pas de remplacement de  
                          l'IA                    

  Spectateurs après la    Ils restent jusqu'à     Oui
  fin                     fermeture du salon ou   
                          départ                  

  Déconnexion du créateur Appliquer une règle     À préciser
  pendant l'attente       cohérente avec la       
                          fenêtre de reconnexion  
                          existante               

  Visibilité des salons   Public/privé à définir  Oui
                          ; salons publics        
                          découvrables par liste  

  Annulation du lancement Facultative, non        Oui
  automatique             nécessaire au socle     

  Informations visibles   Même état public pour   À confirmer selon les
                          tous les spectateurs    règles de
                                                  confidentialité du jeu
  -----------------------------------------------------------------------

------------------------------------------------------------------------

## 16. Synthèse de l'architecture cible

Le système repose sur une seule partie et une seule simulation
autoritaire.

-   Le **salon** gère la découverte, les rôles, les capacités et
    l'attente.
-   La **partie** gère les camps, les contrôleurs et l'état du jeu.
-   Le **gestionnaire de salons** décide qui peut entrer et quand le
    lancement doit avoir lieu.
-   Le **gestionnaire de parties** initialise et démarre la simulation
    une seule fois.
-   La **couche réseau** distribue l'état aux joueurs et aux
    spectateurs.
-   Les **autorisations** sont vérifiées par le serveur selon le rôle de
    chaque connexion.

Le point essentiel est de ne pas traiter un spectateur comme un joueur
sans camp. Il s'agit d'un rôle distinct, en lecture seule, qui peut être
associé à une partie déjà en cours.

Cette séparation, prévue avant l'implémentation, limite les changements
ultérieurs et évite de multiplier les modes de simulation ou les moteurs
de jeu.
