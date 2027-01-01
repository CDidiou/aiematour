# Décisions structurantes

Ce document conserve les arbitrages qui engagent durablement le produit ou son architecture. Il ne remplace ni les contrats détaillés du jeu et du réseau, ni la description de l'architecture.

## Principes d'architecture

- Le serveur est l'unique autorité sur l'état d'une partie réseau et sur les autorisations.
- Les identités de joueur, les connexions, les salons et les parties sont des notions distinctes. La fermeture d'une connexion ne détruit pas immédiatement l'identité du joueur ni la partie.
- Le salon organise les participants avant le jeu ; la partie porte la simulation.
- Le client utilise un contrat de partie indépendant de l'exécution locale ou réseau.
- Depuis la V3 (étape 3), le client n'embarque plus ni serveur ni moteur : le solo comme le duel passent par un serveur indépendant (voir « V3 — Client pur et serveur indépendant »).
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
| Statistiques | Aucune statistique de partie n'est conservée en V2 ; le champ `statistiques` du message de fin de partie reste extensible. Les duels invités ne produisent pas de résultats officiels classés. |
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


## Navigation : fin de partie, retour au menu, fermeture

| Action | Effet |
|---|---|
| **Fin de partie** | La simulation se termine ; le salon et le serveur sont conservés pour une éventuelle nouvelle partie. |
| **Quitter la partie** | Retour au salon ; le serveur continue d'écouter ; le salon demeure. |
| **Quitter le salon** | Le joueur quitte le salon et la session client se ferme ; le serveur continue d'écouter. Un salon de duel resté sans joueur est fermé par le serveur. |
| **Fermeture de l'application** | Fermeture de la liaison du joueur ; le serveur, indépendant, n'est pas concerné. |
| **Arrêt du serveur** | Interruption de la partie pour tous ; pas de migration d'hôte. |

La reconnexion dans la fenêtre de 60 secondes concerne la perte temporaire de **connexion** d'un joueur, pas la perte du processus serveur.

## Identités et cycle de vie

L'identité de joueur est distincte de l'identité de connexion et, si elle existe un jour, de l'identité de compte. Un joueur invité possède une identité temporaire. Le pseudo est une donnée de présentation, jamais une clé d'identité.

Une connexion est éphémère. Le joueur peut reprendre sa session dans la fenêtre prévue, avec un nouveau jeton après reprise. Une partie survit aux connexions tant que son cycle de vie le permet. Le salon et la partie ont des responsabilités et des cycles de vie distincts ; le serveur leur est commun tant qu'il tourne.

## V3 — Client pur et serveur indépendant

Cette décision **remplace** la décision V3 antérieure (serveur local démarré et arrêté par le client à chaque parcours de jeu, avec surveillance du processus).

### Décision

Le client ne lance ni n'arrête aucun serveur. Il se connecte à un serveur désigné par une adresse, de la même façon pour le solo et pour le duel.

- **Solo :** le joueur lance à la main un petit programme Python (`aiematour-serveur-solo`, nom provisoire) qui démarre le serveur en écoute sur la boucle locale (`127.0.0.1`) et affiche son adresse et son port. Le joueur saisit ces informations dans le client, sur le même écran que pour le duel (adresse pré-remplie en `127.0.0.1`), puis affronte l'IA exécutée côté serveur.
- **Duel :** un serveur est lancé sur le réseau local, configuré pour écouter sur toutes les interfaces (`0.0.0.0`). Les deux joueurs le rejoignent.

Le démarrage du serveur est une opération d'exploitation, indépendante du client. Le client n'a aucune connaissance de son cycle de vie : il ne reçoit qu'une adresse et un port.

### Serveur solo

- Le serveur solo écoute sur `127.0.0.1`. Son port par défaut est **8766**, distinct du port du serveur LAN (8765) : sur une même machine, une écoute sur `0.0.0.0:8765` et une écoute sur `127.0.0.1:8765` entrent en conflit, et une confusion entre les deux serveurs serait silencieuse. Si le port est occupé, ou si le port 0 est demandé, le système en choisit un libre. L'option `--reseau` l'ouvre explicitement au réseau local (`0.0.0.0`), pour un client sur un autre appareil comme un téléphone.
- Le serveur annonce l'adresse et le port réellement utilisés, une fois prêt à accepter des connexions.
- Le programme garde une fenêtre de console ouverte, avec l'adresse, le port et la manière d'arrêter le serveur (fermer la fenêtre ou Ctrl+C).
- Le serveur s'arrête de lui-même, proprement et avec une trace dans le journal, après une durée sans aucune connexion : **60 minutes** par défaut en solo, y compris s'il n'a jamais reçu de connexion. Cette durée est configurable.
- Une durée de vie maximale facultative existe, **désactivée par défaut**. Un serveur LAN autonome ne s'arrête jamais de lui-même sauf si on le demande.

### Principes retenus

1. Le solo et le duel utilisent le même chemin : rejoindre un serveur, même protocole, même contrat de partie.
2. Le serveur reste en Python et le transport reste WebSocket (protocole inchangé).
3. Le moteur de simulation reste unique et autoritaire côté serveur ; l'IA s'exécute côté serveur.
4. Le client se limite à la présentation et à la transmission des commandes.
5. Le client n'héberge plus : le code de lancement du serveur en sous-processus et les parcours « héberger » qui en dépendent sont retirés (étape 3). Un serveur pouvant héberger plusieurs salons, le duel passe par un accueil des salons à deux options, **créer** ou **rejoindre**, sans appariement automatique ni découverte de serveurs : le joueur donne toujours l'adresse et le port. Le code du salon (5 caractères sans ambiguïté, par exemple `K7M2P`) est généré par le serveur ; le créateur le communique avec l'adresse et le port. Rejoindre se fait par ce code, ou, sans code, en choisissant dans la liste des salons ouverts du serveur. Quitter le salon ou fermer le client ne touche jamais au serveur, qui s'arrête sur inactivité ou à la main. Pour le solo et la création, un serveur pas encore lancé est attendu (fenêtre explicative, nouvelle tentative toutes les 2 secondes, annulation possible) au lieu de provoquer une erreur.
6. Le chemin local historique du solo (moteur dans le client : `PartieLocale`, `game.main`) est retiré (étape 3), la non-régression du solo via serveur ayant été vérifiée par le porteur.
7. Le menu est reconstruit en écrans Pygame-ce, en remplacement de Tkinter. La navigation par écrans suit les états du protocole (connexion, salon, partie, résultat) et reste volontairement mince.
8. Le serveur oublie une partie à sa fin. Le client peut conserver des agrégats locaux du solo à partir du résultat signé par le serveur ; aucune statistique de duel ni statistique officielle n'est conservée. Les comptes et statistiques persistantes partagées (V7) feront l'objet d'une réflexion distincte ; le champ `statistiques` du message de fin reste extensible.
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

- Le portage sur Android et iOS était hors périmètre de la V2 et de la V3 (closes). La version PC (Windows, Linux) reste en Python avec un client Pygame-ce, **client de référence figé** : il ne reçoit plus que des corrections.
- Le portage mobile est une **reprise complète** du client, non une adaptation du code actuel. Il part de la documentation (`game/`, `network/`) et de `contracts/` comme spécifications.
- Un **client Godot 4.x** est évalué en V4 (22 décembre 2026). Le serveur reste en Python et le protocole WebSocket VP1.0 est inchangé : pas de FastAPI ni d'API REST, un second protocole doublerait le contrat sans bénéfice.
- **Android est la plateforme prioritaire** ; iOS viendrait ensuite, si le coût (Mac, compte développeur) est accepté.
- **Langage : GDScript.** Le support C# de Godot est jugé fragile sur iOS ; GDScript est complet sur toutes les plateformes.
- **Pas de client web**, ni écrit à part (HTML/JS), ni par export web de Godot (22 décembre 2026) : une page web exigerait HTTPS et `wss://`, donc un proxy et des certificats sur le réseau local.
- **Ressources embarquées** (remplacée pour les thèmes autres que le classique, voir « Ressources graphiques et variantes »). Images, polices et effets sont embarqués dans chaque client (Pygame-ce comme Godot) ; ils ne transitent ni par le protocole de partie ni par un autre service. Le lien entre le protocole et l'image passe par des **identifiants logiques** (voir `network/protocol.md`).
- **Serveur de joueurs et API REST : reportés à la V7**, avec les comptes. Authentification, configuration statique distante, manifeste et téléchargement de ressources avec empreintes sont prématurés : un seul serveur (WebSocket) suffit tant qu'aucun compte n'existe.
- **Trafic en clair sur mobile :** le duel reste en `ws://` sur le réseau local, sans proxy. La restriction Android sur le trafic en clair vise les piles HTTP de la plateforme, pas les sockets ; confirmé au prototype, l'APK déclarant la permission `INTERNET`.
- **Godot devient le client** (G3, 24 décembre 2026), pour PC et Android, après un prototype essayé sur les deux (exports Android et Windows au comportement identique).
- **Parité d'abord.** Le client Godot doit reprendre les fonctionnalités du client Pygame-ce, dont le chargement des ressources par **thèmes**. Jusque-là, Pygame-ce reste la référence fonctionnelle.
- **Thèmes en JSON** (24 décembre 2026). Pour le client Godot, `resources/themes/<nom>.json` est la référence ; le format TOML, lié au client Python, est abandonné sans rétrocompatibilité (Pygame-ce garde son TOML jusqu'à son retrait). Depuis la phase A du socle graphique, seul le thème classique est embarqué (voir « Ressources graphiques et variantes »).

### Conséquences

- Le solo est inchangé : il exige un serveur qui tourne (local ou distant). Sur PC, le solo utilise `localhost`. Un client mobile n'a donc pas de solo hors ligne ; un solo embarqué exigerait de réécrire le moteur et l'IA en GDScript, avec le risque de deux moteurs divergents, et n'est pas envisagé.
- Le contrat réseau est publié dans `contracts/` (schémas, constantes du terrain, exemples) et vérifié par les tests : toute évolution du protocole ou du terrain doit régénérer ce dossier, et être testée avec les deux clients avec le client Godot.
- La séparation en deux dépôts (version PC, version mobile) est préférée à deux branches divergentes. Le client Godot a son propre dépôt ; le serveur et le contrat restent dans le dépôt actuel.

## V5 — Connexion unique et réseau

Décisions du 26 décembre 2026.

- **V4 close** avec ses limitations (voir `status.md`).
- **Une connexion, puis des salons.** On se connecte à un serveur, puis on choisit solo ou duel.
- **Le serveur solo est supprimé.** `aiematour-serveur` sert les deux modes : un second point d'entrée n'a plus de raison d'être. Sur PC, le solo utilise ce serveur en `localhost`.
- **Pygame-ce est abandonné.** Godot est le seul client. Les décisions antérieures sur le client Pygame-ce et le serveur solo ne s'appliquent plus.
- **Découverte sur le réseau local** après la connexion unique.
- **Accès Internet ensuite**, par un serveur derrière un proxy inverse en `wss://`. Le réseau local reste en `ws://`, sans proxy.

## V5 — Découverte sur le réseau local

- UDP en diffusion, sur le port fixe 8765 : le client demande, chaque serveur répond au seul demandeur. Pas d'annonce périodique ni de mDNS : le téléphone n'a rien à écouter en permanence.
- La découverte est activée par défaut et désactivable (`network.discovery`) ; la saisie manuelle reste possible.
- Le serveur ne répond qu'aux adresses privées ou locales, pour ne pas servir de relais s'il est un jour exposé à Internet.
- `version_contrat` reste à 1 : seuls des éléments sont ajoutés au contrat.

## V5 — Accès Internet

Décisions du 27 décembre 2026.

- Le serveur reste sur un PC à la maison, derrière **Caddy** sur la même machine, avec un nom de domaine et une redirection de ports.
- **Un code d'accès partagé**, exigé de toute connexion venant d'Internet et pas du réseau local. Sans code configuré, l'extérieur est refusé. Pas de comptes avant la V7.
- L'en-tête `X-Forwarded-For` n'est cru que s'il vient de la machine du serveur.
- Les limites de débit, de joueurs et de parties sont appliquées à tous, réseau local compris.
- `version_contrat` reste à 1 : seuls des éléments sont ajoutés au contrat.

## V6 — Spectateurs

Décisions du 28 décembre 2026.

- **Duels seulement** ; les parties solo restent privées.
- **Tout joueur connecté** peut regarder ; le code d'accès Internet reste exigé.
- Le spectateur voit **tout, en direct**, énergies comprises. Le risque qu'un proche renseigne un joueur est accepté.
- Il **ne fait que regarder** : ni réactions, ni actions. Les joueurs voient leur nombre.
- 8 spectateurs par salon par défaut (`features.max_spectators`).
- `version_contrat` reste à 1 : seuls des éléments sont ajoutés au contrat.

## V7 — Comptes, invités et serveur de joueurs

Décisions du 28 décembre 2026. La description est dans `authentification/tokens.md`.

- **Tout passe par le serveur de joueurs**, compte comme invité : il fournit les adresses et le ticket. La contrainte de jouer sans service central est levée, pour la simplicité. Le solo et le duel local en dépendent aussi.
- **Plus de découverte ni de saisie d'adresse dans le client.** Cela remplace la découverte de la V5.
- **Aucune connexion à un serveur de jeu sans ticket**, invités compris. Une instance a une ou plusieurs adresses.
- **Chaque instance dit si elle accepte les invités.**
- **Comptes : le ticket signé suffit**, sans code d'accès. Une instance privée se règle par la liste des comptes autorisés dans l'annuaire.
- **Invités : code exigé depuis Internet**, et sur le réseau local selon `lan_without_code`. Cela remplace, pour la V7, la règle du code de la V5.
- **Code d'accès hors du YAML**, dans un `.env` du dossier de lancement ou dans l'environnement.
- **4 connexions invitées simultanées par adresse IP** par défaut, réglable, et délai borné entre `hello` et `connexion`.
- **Pseudo invité imposé par le serveur de jeu** ; pseudo d'un compte contenu dans le ticket.
- **Un compte peut jouer contre un invité**, sans statistiques ; le salon l'indique.
- **Statistiques : duels entre deux comptes différents seulement.** Un duel interrompu par une coupure n'est ni une victoire ni une défaite ; il est compté à part.
- **Journal des résultats par instance**, pour annuler et recalculer après un abus.
- **Annuaire sur le serveur de joueurs.** Les instances y sont inscrites par l'administrateur ; accord et signalements viendront avec le premier fournisseur tiers.
- **Ticket : JWT signé Ed25519, valable 2 minutes.**
- **Protocole de jeu 2.0** : le code d'accès passe de `hello` à `connexion`, et `joueur_id` reste propre à la session de jeu.
- **Serveur de joueurs dans un dépôt séparé**, AieMaTour-Players. Son hébergement de production ne conditionne pas l'architecture.

## Ressources graphiques et variantes

Décisions du 30 décembre 2026.

- **Ordre :** validations en attente, étapes 7 à 9 de la V7, puis le socle graphique (phase A). Aucune dépendance technique n'impose le socle avant.
- **Phase A réduite**, publication en ligne de commande. À sa réalisation, elle remplacera les décisions « Ressources embarquées » et « un thème demande un nouvel export » pour les thèmes autres que le classique.
- **Phase A réalisée** (31 décembre 2026). Les thèmes sont publiés par serveur de jeu sur le serveur de joueurs, et choisis sur l'écran Solo / Duel, non plus dans les réglages. Une ressource facultative absente d'un thème publié vient du thème classique. Les fichiers sont publics pour qui connaît leur empreinte ; la liste et le manifeste suivent les règles d'accès des tickets.
- **Phase B réalisée** (1er janvier 2027). Administration en ligne de commande, sans page web. L'aperçu s'adresse au joueur, dans le client ; pas de planche de contrôle pour l'administrateur. Un retour arrière crée une nouvelle publication au lieu de réactiver l'ancienne. Dans le salon, « Prêt » fige le thème, faute de message pour se dédire.
- **Thème classique intégré au client**, jamais téléchargé.
- **Téléchargement anticipé** du thème choisi, dès la sélection du serveur et non au clic sur « Prêt ». Pas de configuration figée ni de salon obligatoire.
- **Préférence de thème par serveur de jeu**, et non plus globale.
- **Une seule image par personnage**, sur les cartes comme sur le terrain. Le Mode amusant la remplace à l'affichage ; l'image du thème reprend sa place si le portrait manque ou est retiré.
- **Mode amusant :** disponible si le serveur de jeu le propose et y est autorisé. Tout compte peut alors l'activer (pas un invité), avec ou sans portrait fourni.
- **Valeurs de base des personnages et duel officiel fixes.**
- **Profils d'IA réglés par chaque serveur de jeu** dans sa configuration, multiplicateurs compris, en solo seulement et dans des bornes.
- **Variantes de partie** (énergie de départ, condition de victoire) : évolution du moteur non planifiée. En duel, une variante sera annoncée dans le salon et non comptée dans les statistiques.
- **Reportés :** consentement et selfies, récompenses (exploration), iOS.
- **Mode amusant, tranche 1** (1er janvier 2027). Les références sont des bustes à visage humain, y compris pour le Golem et le Dragon. Le mode et sa composition sont réglés sur le serveur de joueurs ; le serveur de jeu l'ignore. Aucun historique des portraits n'est conservé. Les portraits suivent les droits des tickets, invités compris.
- **Mode amusant, tranche 2** (1er janvier 2027). Seuls les comptes envoient un selfie, et le mode n'est plus proposé aux invités. La date de naissance est demandée à l'inscription ; un mineur active le mode mais n'envoie pas de photo. La photo est gardée 90 jours, les portraits acceptés jusqu'à leur effacement demandé par le joueur.

## Résultats de duel (V7, étape 7)

Choix faits à la réalisation, le 31 décembre 2026.

- **Résultat** : JWT Ed25519 signé par la clé de l'instance (`kid` = `instance_id`), sans expiration ; format dans `contracts/joueurs/resultat.schema.json`.
- **Coupure sans reprise** : le duel est « interrompu » pour les statistiques, y compris quand le joueur ferme l'application ; l'écran de fin de partie est inchangé.
- **Ticket requis** : tout ticket de compte délivré pour l'instance avant la fin de la partie, sans ancienneté maximale.
- **Annulation** : par date de **réception**, que l'instance ne choisit pas.
- **Refus** : définitif pour un résultat mal formé ou sans ticket ; une signature inconnue reste en attente (clé à corriger).
- **`http://`** vers le serveur de joueurs accepté sur le réseau local seulement.

## Versions minimales (V7, étape 8)

Choix du 31 décembre 2026.

- **Serveur de jeu trop ancien** : écarté par le **client**, avec le minimum reçu dans la réponse du ticket. Le serveur de jeu n'appelle pas le serveur de joueurs pour cela ; un client modifié pourrait passer outre, ce qui est accepté.
- **Client trop ancien** : refusé par le serveur de joueurs (426) sur les demandes de compte, d'annuaire et de ticket ; les clients d'avant l'étape 8, qui n'annoncent rien, affichent déjà ce message.
- Les minimums ne coupent pas une partie en cours ; les résultats d'un serveur de jeu restent acceptés quelle que soit sa version.

## Inscription (V7, étape 9)

Choix du 31 décembre 2026.

- **Mot de passe** : 8 caractères au moins, y compris à la connexion ; un compte qui en avait un plus court doit en recevoir un nouveau de l'administrateur.
- **Inscription fermée par défaut** (`inscription.autorisee: false`), et refusée tant qu'aucun code n'est défini.
- **Code d'invitation** : en base, par commande, sans redémarrage ; casse ignorée.
- **E-mail** : forme contrôlée seulement ; ni unicité, ni confirmation.
- Les minimums de version ne sont pas relevés : un client 1.6.0 continue de jouer.

## Évolutions non décidées

Les éléments suivants ne sont pas autorisés implicitement par leur présence dans la vision :

- serveurs publics ouverts à tous, matchmaking, traversée NAT ou relais ;
- comptes obligatoires et classement ;
- ponts de traversée de la rivière, comme dans Clash Royale : la rivière est aujourd'hui un décor franchissable partout. Des ponts changeraient les règles de déplacement, de tir et de pose, l'IA, et ajouteraient leur géométrie au contrat statique (`contracts/constantes.json`) ; les snapshots ne changeraient pas ;
- portage iOS ;
- séparation supplémentaire du dépôt serveur ;

Chacun nécessite une décision explicite avant planification. Les détails du contrat réseau et des messages sont définis dans `network/protocol.md` ; les responsabilités des composants sont décrites dans `network/architecture.md`.
