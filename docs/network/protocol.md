# Protocole de communication

## Contrat général

Le protocole réseau AieMaTour est VP1.0. Il utilise WebSocket comme transport et des messages JSON UTF-8 versionnés. Le serveur est l'autorité de l'état des salons, des parties et des résultats. Le client envoie des commandes et présente les états reçus ; il ne valide pas officiellement une action.

Chaque message comporte une version de protocole, un type et un payload. Des champs contextuels identifient la partie, le tick de simulation et l'ordre des messages serveur lorsque le type le prévoit. Les champs inconnus et les valeurs invalides sont refusés.

## Identités et séquences

Le protocole distingue la connexion, le joueur, le participant, le salon et la partie. Le pseudo est une donnée de présentation, pas un identifiant. Un joueur invité peut participer sans compte.

Chaque message serveur porte un numéro de séquence `seq`, ordonné pour une connexion donnée. Le tick identifie le temps logique de la simulation et ne dépend ni de la connexion ni de `seq`. Une action porte un identifiant `action_id` afin que sa répétition ne provoque pas une seconde exécution.

## Connexion et reprise

Le handshake suit un ordre fixe : le client annonce sa version avec `hello`, le serveur répond `welcome`, puis le client s'identifie avec `connexion` et reçoit `connecte`. Le serveur refuse une version incompatible.

L'identité du joueur survit à la connexion. Un jeton opaque permet de reprendre cette identité après une coupure temporaire. Le jeton est renouvelé lors d'une reprise réussie et n'est jamais inclus dans un snapshot. La simulation est suspendue à la déconnexion ; une reconnexion dans la fenêtre prévue reprend la même partie.

## Salons

Les opérations prévues couvrent la création, la liste, l'entrée et la sortie d'un salon, ainsi que l'indication qu'un joueur est prêt. Un salon accueille au plus deux joueurs et aucun spectateur. Le serveur décide du démarrage et communique les informations initiales de la partie.

Dans un duel, la fin d'une partie ne ferme pas le salon : il repasse à l'état `attente`, les participants sont conservés et leur état « prêt » est remis à zéro, ce qui permet de rejouer. Après le `partie_finished` de chaque joueur, le serveur lui envoie un message `salon` à jour. À la reprise d'un joueur qui n'a plus de partie en cours, le serveur lui renvoie aussi son `salon`. Un salon solo est conservé de la même façon : il repasse à `attente` et son joueur se déclare prêt de nouveau (`pret`) pour rejouer ; il ne se ferme que lorsque son joueur le quitte (`quitter_salon`) ou se déconnecte définitivement. Chaque entrée de `participants` expose `joueur_id`, pour qu'un client reconnaisse sa propre ligne.

Un salon et sa partie associée restent deux objets distincts. Les identifiants `salon_id` et `partie_id` ne sont pas interchangeables.

## Actions et résultats

La VP1.0 prend en charge l'action `poser_personnage`. Le serveur valide le message, l'identité, l'appartenance à la partie et les autorisations, puis déduplique la commande. La validation métier et l'application ont lieu au tick prévu ; l'acceptation de mise en file ne garantit pas l'acceptation de l'action.

Le serveur renvoie `action_result` avec l'identifiant de l'action, son statut et, selon le cas, le tick d'application ou le motif du refus. Le client peut effectuer des contrôles préalables, mais le serveur ne fait confiance ni à ses calculs ni à ses déclarations.

## Réactions

Pendant une partie, un joueur peut envoyer une réaction à son adversaire : message client `reaction`, avec `partie_id` et le contenu `{"reaction": "<emoji>"}`.

Les emoji autorisés forment une liste fermée de deux valeurs : 😂 (RIRE) et 😡 (GRR). Elle est définie une seule fois dans `aiematour.common.reactions` (`REACTIONS`) et reprise par le modèle du message. Toute autre valeur est refusée comme message invalide. Les libellés de repli affichés quand la police ne sait pas dessiner un emoji restent propres au client : ils ne font pas partie du protocole.

Le serveur relaie la réaction à l'autre joueur sous la forme d'un `game_event` ponctuel (`event_type: "reaction"`, `data.reaction`). Elle n'a aucun effet sur l'état de la partie et n'apparaît pas dans les snapshots : c'est de la présentation pure. Le client limite l'envoi à une réaction par seconde ; en solo, rien n'est transmis.

## État et synchronisation

`snapshot` est le format officiel d'état complet. Il décrit l'état public nécessaire au destinataire, sans objets internes ni données privées. Un snapshot est envoyé au démarrage, à la reconnexion et à la demande de resynchronisation.

Les événements ponctuels servent à la présentation ; ils ne remplacent pas un snapshot et ne permettent pas de reconstruire seuls un état manquant. La fréquence d'envoi des snapshots est indépendante de la fréquence de simulation de 20 Hz.

## Erreurs et sécurité

Le protocole distingue les erreurs de structure, les refus métier et les erreurs internes du serveur. Un refus métier ne ferme pas automatiquement la connexion. Les messages destinés au client ne révèlent ni traces internes ni secrets.

La validation s'effectue à plusieurs niveaux : décodage et taille, structure du message, contexte de connexion et autorisations, puis règles métier. Les nombres doivent être finis ; les champs inconnus sont refusés. La limite de taille d'un message VP1.0 est de 4 096 octets.

Le serveur vérifie les autorisations et reste seul responsable du résultat officiel. Les détails d'implémentation du codec, des modèles et du transport ne font pas partie de ce contrat.
