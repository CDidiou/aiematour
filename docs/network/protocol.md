# Protocole de communication

## Contrat général

Le protocole réseau AieMaTour est en version 2.0. Il utilise WebSocket comme transport (port par défaut 8765, `ws://` en clair) et des messages JSON UTF-8 versionnés, un message par trame texte. Le serveur est l'autorité de l'état des salons, des parties et des résultats. Le client envoie des commandes et présente les états reçus ; il ne valide pas officiellement une action.

Chaque message comporte une version de protocole, un type et un payload. Des champs contextuels identifient la partie, le tick de simulation et l'ordre des messages serveur lorsque le type le prévoit. Les champs inconnus et les valeurs invalides sont refusés.

Le contrat est publié sous forme exploitable par un client non-Python dans le dossier `contracts/` : un schéma JSON par message, des exemples de référence valides et invalides, les constantes que le protocole ne transmet pas (terrain, temps) et le catalogue des personnages. Ces fichiers sont générés ou validés à partir du code ; les tests échouent s'ils divergent. Ce document en donne les règles, `contracts/` en donne la forme exacte.

Enveloppe commune, dans les deux sens :

| Champ | Sens | Contenu |
| --- | --- | --- |
| `version_protocole` | tous | `"2.0"`, obligatoire |
| `type` | tous | nom du message |
| `payload` | tous | objet, `{}` si le message n'a pas de données |
| `partie_id` | selon le type | obligatoire pour `action`, `reaction`, `resync_request`, `abandonner` et les messages de partie du serveur |
| `tick` | serveur | tick de simulation, présent sur `snapshot`, `game_event`, `partie_finished` |
| `seq` | serveur seulement | entier ≥ 1, croissant par connexion ; un client ne doit jamais envoyer `seq`, même à `null` |

Les nombres sont des entiers ou des flottants finis JSON ; un nombre écrit en chaîne est refusé.

## Catégories de données

Les données se répartissent en trois catégories, qui n'ont ni la même durée de vie ni le même canal.

| Catégorie | Exemples | Où la trouver |
| --- | --- | --- |
| Règles et géométrie statiques | terrain 432 × 576, rivière, zones de pose, positions des tours, cadence, limites | `contracts/constantes.json`, embarqué dans le client ; ne transite jamais par le protocole |
| Données dynamiques | énergie, tours, soldats, tirs, état de la partie, catalogue de la partie | messages 2.0 (`debut_partie`, `snapshot`) |
| Ressources graphiques | images des personnages, des tours et des réactions, polices, effets | embarquées dans le client ; jamais transmises |

Le snapshot décrit l'état du jeu, pas la manière de le dessiner : il ne contient ni géométrie du terrain, ni image, ni chemin de fichier. Le client relie le protocole à ses images par un **identifiant logique** : le nom de personnage (`Golem`) et l'emoji de réaction (`😂`) du protocole correspondent à un identifiant d'image (`golem`, `emoji_rire`) donné par `contracts/ressources.json`. La rivière, aujourd'hui un décor sans effet sur les règles, est décrite dans `constantes.json`.

Le serveur reste l'autorité sur les règles : le client utilise les données statiques pour l'affichage et les contrôles anticipés (zone où l'on peut poser), le serveur revérifie chaque action.

## Identités et séquences

Le protocole distingue la connexion, le joueur, le participant, le salon et la partie. Le pseudo est une donnée de présentation, pas un identifiant. Un joueur invité peut participer sans compte.

Chaque message serveur porte un numéro de séquence `seq`, ordonné pour une connexion donnée. Le tick identifie le temps logique de la simulation et ne dépend ni de la connexion ni de `seq`. Une action porte un identifiant `action_id` afin que sa répétition ne provoque pas une seconde exécution.

## Connexion et reprise

Avant d'ouvrir la connexion, le client demande au serveur de joueurs les adresses du serveur de jeu et un **ticket** (`contracts/joueurs/`). Le handshake suit ensuite un ordre fixe : le client annonce sa version avec `hello`, le serveur répond `welcome`, puis le client présente son ticket avec `connexion` et reçoit `connecte`. Le serveur refuse une version incompatible. `connexion` doit suivre `welcome` en 10 secondes au plus.

Un invité venu de l'extérieur doit aussi donner un code : `connexion` le porte dans `code_acces` (facultatif, 128 caractères au plus). Un ticket de compte n'en demande pas.

Une instance peut refuser les invités (`security.accept_guests`) et limite leurs connexions simultanées par adresse (`security.guest_connections_per_ip`, 4 par défaut) ; une déconnexion libère la place et une reprise n'est jamais bloquée. Les comptes ne sont concernés par aucune de ces règles. Dans un duel, quand un participant n'est pas un compte, le client indique que le duel ne compte pas dans les statistiques.

Un ticket ne sert qu'une fois, à une seule instance, pendant 120 secondes ; un ticket émis avant le démarrage du serveur de jeu est refusé. Il n'est consommé que si la connexion est acceptée : après un code faux, le même ticket resert. Le pseudo vient du ticket pour un compte ; un invité reçoit `Invité-` suivi de 4 chiffres. `connecte.profil.compte` et `salon.participants[].compte` distinguent les deux.

L'identité du joueur survit à la connexion. Un jeton opaque permet de reprendre cette identité après une coupure temporaire. Le jeton est renouvelé lors d'une reprise réussie et n'est jamais inclus dans un snapshot. La simulation est suspendue à la déconnexion ; une reconnexion dans la fenêtre prévue reprend la même partie.

La fenêtre de reprise vaut 60 secondes par défaut (`reconnect_delay_s` du serveur). Pour reprendre, le client envoie `connexion` avec, pour seul contenu, le `jeton_reprise` reçu dans son dernier `connecte` ; le serveur répond `connecte` avec un nouveau jeton, que le client doit conserver à la place de l'ancien. Un jeton inconnu ou expiré ferme la connexion avec le code 1008.

Séquence complète d'une session de duel (les messages de chaque étape figurent dans `contracts/examples/`) :

1. `hello` → `welcome` (`version_acceptee`, `triche_autorisee`, `version_contrat`). Le client compare `version_contrat` à celle de ses constantes embarquées (`contracts/constantes.json`) ; en cas d'écart, ses constantes sont périmées et il doit le signaler à l'utilisateur plutôt que d'afficher un terrain faux. Le champ est absent chez un serveur ancien.
2. `connexion` (ticket) → `connecte` (profil, jeton de reprise).
3. `creer_salon` ou `rejoindre_salon` → `salon` ; `lister_salons` → `salons`.
4. `pret` de chaque joueur → `salon` mis à jour, puis `debut_partie` (camp, catalogue, portée des tours, graine) suivi des `snapshot`.
5. `action` → `action_result` ; `snapshot` à chaque tick ; `game_event` ponctuels.
6. `partie_finished`, puis `salon` à jour : le salon repasse à `attente`.

En solo, `creer_salon` avec `mode: "solo"` et une difficulté suffit : le serveur ajoute l'adversaire et démarre dès que le joueur est `pret`. Le solo exige donc un serveur joignable, local ou distant.

## Salons

Les opérations prévues couvrent la création, la liste, l'entrée et la sortie d'un salon, ainsi que l'indication qu'un joueur est prêt. Un salon accueille au plus deux joueurs ; les spectateurs d'un duel sont comptés à part. Le serveur décide du démarrage et communique les informations initiales de la partie.

Dans un duel, la fin d'une partie ne ferme pas le salon : il repasse à l'état `attente`, les participants sont conservés et leur état « prêt » est remis à zéro, ce qui permet de rejouer. Après le `partie_finished` de chaque joueur, le serveur lui envoie un message `salon` à jour. À la reprise d'un joueur qui n'a plus de partie en cours, le serveur lui renvoie aussi son `salon`. Un salon solo est conservé de la même façon : il repasse à `attente` et son joueur se déclare prêt de nouveau (`pret`) pour rejouer ; il ne se ferme que lorsque son joueur le quitte (`quitter_salon`) ou se déconnecte définitivement. Chaque entrée de `participants` expose `joueur_id`, pour qu'un client reconnaisse sa propre ligne.

### Spectateurs

Seuls les duels se regardent, et tout joueur connecté qui n'est dans aucun salon peut le faire.

1. `lister_salons` avec `avec_regardables: true` ajoute à la liste les duels à deux joueurs, partie commencée ou non. Sans ce champ, la liste est celle des salons à rejoindre.
2. `regarder_salon` (`salon_id`) → `salon`. Refus possibles : `salon_introuvable`, `salon_solo_prive`, `deja_dans_un_salon`, `spectateurs_complet` (`features.max_spectators`, 8 par salon).
3. Quand une partie est en cours, ou dès qu'elle commence, le spectateur reçoit `debut_partie` avec `spectateur: true`, puis des `snapshot`. Ceux-ci sont vus du camp A (`mon_camp`, `energie`) et ajoutent `energie_adverse` et `energie_max_adverse` pour le camp B.
4. En fin de partie : dernier `snapshot`, `partie_finished`, puis `salon`. Le spectateur reste au salon et suit la revanche.
5. `quitter_salon` met fin au spectacle, à tout moment. Il n'est pas compté comme un abandon.

`salon.spectateurs` donne leur nombre ; les joueurs reçoivent `salon` quand il change, y compris en cours de partie. Un spectateur ne peut ni jouer, ni abandonner, ni envoyer de réaction (`partie_non_demarree`), ni se déclarer prêt ; il peut demander une resynchronisation. Si le salon se ferme, il reçoit `salon` au statut `ferme` et se retrouve libre. Sa reprise par jeton lui rend le spectacle (`debut_partie` puis `snapshot`).

Un salon et sa partie associée restent deux objets distincts. Les identifiants `salon_id` et `partie_id` ne sont pas interchangeables.

## Actions et résultats

La 2.0 prend en charge l'action `poser_personnage`. Le serveur valide le message, l'identité, l'appartenance à la partie et les autorisations, puis déduplique la commande. La validation métier et l'application ont lieu au tick prévu ; l'acceptation de mise en file ne garantit pas l'acceptation de l'action.

Le serveur renvoie `action_result` avec l'identifiant de l'action, son statut (`accepted` ou `rejected`) et, selon le cas, le tick d'application (`applied_tick`) ou le motif du refus (`reason`). Motifs de refus : `energie_insuffisante`, `position_invalide` (hors de la zone du camp), `personnage_inconnu`, `partie_terminee`, `partie_suspendue` (adversaire déconnecté). Le client peut effectuer des contrôles préalables, mais le serveur ne fait confiance ni à ses calculs ni à ses déclarations.

## Réactions

Pendant une partie, un joueur peut envoyer une réaction à son adversaire : message client `reaction`, avec `partie_id` et le contenu `{"reaction": "<emoji>"}`.

Les emoji autorisés forment une liste fermée de deux valeurs : 😂 (RIRE) et 😡 (GRR). Elle est définie une seule fois dans `aiematour.common.reactions` (`REACTIONS`) et reprise par le modèle du message. Toute autre valeur est refusée comme message invalide. Les libellés de repli affichés quand la police ne sait pas dessiner un emoji restent propres au client : ils ne font pas partie du protocole.

Le serveur relaie la réaction à l'autre joueur sous la forme d'un `game_event` ponctuel (`event_type: "reaction"`, `data.reaction`). Elle n'a aucun effet sur l'état de la partie et n'apparaît pas dans les snapshots : c'est de la présentation pure. Le `game_event` de réaction porte `tick: 0` (il n'est pas rattaché à la simulation) et `data` = `{"reaction": "😡", "pseudo": "Bob"}`. Le serveur et le client limitent l'envoi à une réaction par seconde ; en solo, rien n'est transmis.

## État et synchronisation

`snapshot` est le format officiel d'état complet. Il décrit l'état public nécessaire au destinataire, sans objets internes ni données privées. Un snapshot est envoyé au démarrage, à la reconnexion et à la demande de resynchronisation.

Les événements ponctuels servent à la présentation ; ils ne remplacent pas un snapshot et ne permettent pas de reconstruire seuls un état manquant.

### Cadence

La simulation avance par pas fixes de 50 ms (20 Hz). Le serveur envoie un `snapshot` par tick à chaque joueur, soit 20 par seconde. Pour un client lent, le serveur fusionne les snapshots en attente : il envoie l'état le plus récent plutôt que d'accumuler un retard, donc `tick` peut sauter des valeurs mais ne recule jamais. Un client ne doit pas supposer que `tick` augmente de 1.

Un client fluide interpole entre deux snapshots avec un retard d'environ 2 ticks (100 ms) et ne doit pas extrapoler : sans snapshot suivant, il garde la dernière position.

### Contenu d'un snapshot

Le payload est l'état public du point de vue du destinataire :

| Champ | Contenu |
| --- | --- |
| `etat` | `en_cours`, `victoire`, `defaite` ou `egalite`, déjà exprimé pour le destinataire |
| `mon_camp` | `A` ou `B`, le camp du destinataire |
| `energie`, `energie_max` | énergie du destinataire, flottant |
| `tours` | `id`, `camp`, `x`, `y`, `pv`, `pv_max`, `vivant`, `rayon`, `portee`, `centrale` |
| `soldats` | `id`, `camp`, `nom`, `x`, `y`, `pv`, `pv_max`, `rayon` |
| `tirs` | `id`, `depart` `[x, y]`, `arrivee` `[x, y]`, `duree` en secondes, `camp` : projectiles visibles à ce tick |
| `temps_restant` | secondes de jeu avant la limite ; absent sans limite |
| `prolongation` | `true` pendant la prolongation, absent sinon ; `temps_restant` compte alors la minute ajoutée |
| `difficulte` | présent en solo |
| `raison_fin` | présent quand la partie est finie |

Les identifiants `id` identifient une entité d'un snapshot à l'autre : un client s'en sert pour apparier les entités lors de l'interpolation. Un soldat absent du snapshot suivant est mort.

### Repère de coordonnées

Toutes les positions du protocole sont dans le repère absolu du terrain, identique pour les deux joueurs : origine en haut à gauche, `x` vers la droite, `y` vers le bas, terrain de 432 × 576. Le camp A occupe la moitié basse (`y` de 288 à 576), le camp B la moitié haute (`y` de 0 à 288). Un joueur ne peut poser un soldat que dans la moitié de son camp.

Le terrain et ses constantes ne sont pas transmis par le protocole : un client les lit dans `contracts/constantes.json`, avec les positions des tours de chaque camp. Le client du camp B retourne l'affichage de 180° pour voir son camp en bas ; c'est une présentation locale. Les messages restent toujours dans le repère absolu, y compris la position `x`, `y` d'une action `poser_personnage`, que le client convertit avant l'envoi par la rotation de 180° : `(x, y)` devient `(432 − x, 576 − y)`.

## Erreurs et sécurité

Le protocole distingue les erreurs de structure, les refus métier et les erreurs internes du serveur. Un refus métier ne ferme pas automatiquement la connexion. Les messages destinés au client ne révèlent ni traces internes ni secrets.

Un message mal formé reçoit un `error` (`code: "message_invalide"`) puis la connexion est fermée avec le code 1002 ; il en va de même d'une version de protocole incompatible. Un message envoyé avant `hello` reçoit `error` avec le code `hello_requis`. Un `refus` répond à une demande valide que le serveur ne peut pas satisfaire ; son champ `type_demande` rappelle le message concerné et son `code` appartient à une liste fermée, publiée dans le schéma `contracts/schemas/serveur/refus.json` (un code hors liste rend le message invalide) : identité (`non_identifie`, `deja_identifie`, `jeton_invalide`, `operation_non_supportee`), salons (`mode_invalide`, `capacite_non_supportee`, `triche_interdite`, `deja_dans_un_salon`, `pas_dans_un_salon`, `salon_introuvable`, `salon_complet`, `salon_solo_prive`, `salon_non_disponible`, `salon_non_pret`, `partie_en_cours`, `serveur_complet` quand le nombre maximal de parties est atteint), parties (`partie_non_demarree`, `partie_inconnue`, `action_id_reutilise`). Ajouter un code est un changement du contrat. Le `message` est destiné à l'affichage et n'est pas stable. Les motifs d'un `action_result` refusé (`reason`) sont un autre ensemble, décrit plus haut.

Codes de fermeture WebSocket : 1002 (message invalide ou version incompatible), 1008 (jeton de reprise invalide, ticket refusé, ou exclusion), 4001 (connexion remplacée par une reprise de la session). Après l'un de ces trois codes, le client ne tente pas de reprise.

Avant d'exclure un client, le serveur envoie un `error` : `ticket_invalide`, `ticket_autre_instance`, `ticket_expire`, `ticket_deja_utilise`, `invites_refuses`, `acces_refuse` (code absent ou faux), `trop_de_connexions_invitees`, `delai_connexion_depasse` (pas de `connexion` à temps), `serveur_complet` (trop de joueurs) ou `trop_de_messages` (débit dépassé, 20 messages par seconde par défaut, rafales du double). Le client ferme à la lecture de ce message ; à défaut le serveur ferme avec le code 1008 après une seconde.

La validation s'effectue à plusieurs niveaux : décodage et taille, structure du message, contexte de connexion et autorisations, puis règles métier. Les nombres doivent être finis ; les champs inconnus sont refusés. La limite de taille d'un message 2.0 est de 4 096 octets.

Le serveur vérifie les autorisations et reste seul responsable du résultat officiel. Les détails d'implémentation du codec, des modèles et du transport ne font pas partie de ce contrat.
