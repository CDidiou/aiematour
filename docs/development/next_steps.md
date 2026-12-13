# AieMaTour --- Décisions actées et plan de réalisation

Ce document distingue **les décisions figées pour la V1** du **plan
progressif de réalisation**. Les tags Git ci-dessous sont des jalons :
ils sont créés sur la branche principale, après fusion du travail et
validation des critères de sortie. Ce ne sont pas des branches.

# 1. Décisions actées

Ces décisions constituent la référence V1. Elles ne sont pas rouvertes
au fil des étapes, sauf défaut bloquant ou décision explicite de faire
évoluer le périmètre.

## 1.1 Déconnexion, suspension et abandon --- `status.md`, point 11

-   Suspension immédiate de la simulation dès qu'un joueur se
    déconnecte.
-   Conservation de la partie pendant 60 secondes pour permettre une
    reconnexion.
-   Reprise si le joueur revient avant expiration ; abandon à
    l'expiration.
-   Si un joueur reste connecté, la simulation reste suspendue pour les
    deux.
-   Le heartbeat réseau ne prolonge pas à lui seul indéfiniment le délai
    d'abandon.
-   La validité du jeton de reconnexion est alignée sur les 60 secondes.

Le délai `pause_sans_connexion_secondes = 10.0`, qui laisse actuellement
continuer la simulation, doit être supprimé comme temporisation avant
suspension.

## 1.2 Client et serveur WebSocket

-   Serveur en Python `asyncio`, avec `websockets`.
-   Les clients ne sont pas obligés d'utiliser la même bibliothèque que
    le serveur.
-   Un client synchrone tel que `websocket-client` peut être utilisé,
    notamment sur Android, à condition de ne jamais bloquer la boucle
    graphique Pygame. Ses opérations sont isolées dans un thread, ou
    remplacées par un client asynchrone adapté.
-   `websocket-client` n'est pas une dépendance obligatoire du moteur ni
    du mode solo.
-   `BoucleServeur` reste dans son thread à 20 Hz. Les échanges avec
    `asyncio` utilisent des snapshots indépendants et un transfert
    thread-safe, notamment `loop.call_soon_threadsafe`.

## 1.3 Salons --- points 2 et 3

Pour la V1 : deux joueurs maximum par salon, un seul salon actif par
joueur, aucun spectateur et aucun troisième joueur dans un salon
complet.

États : `attente`, `en_cours`, `ferme`.

Transitions : - un joueur quitte un salon en attente : le salon reste
ouvert si l'autre joueur reste ; - le propriétaire quitte un salon en
attente : transfert de propriété au joueur restant ; - un joueur prêt se
déconnecte : son état prêt est annulé ; - une déconnexion en partie
applique la règle du §1.1 ; - lorsque les deux participants ont quitté
le salon, celui-ci est fermé.

## 1.4 Jetons --- point 5

-   Génération des jetons opaques avec `secrets.token_urlsafe(32)`.
-   Un jeton de session par joueur ; jeton de propriétaire distinct.
-   Durée de validité explicite ; révocation à la fermeture de session.
-   Rotation du jeton lors d'une reconnexion réussie.
-   Un jeton révoqué n'est jamais réutilisé.
-   Validité du jeton de reconnexion alignée sur la fenêtre de 60
    secondes.

## 1.5 Typage des messages --- point 6

Compléter le typage Pydantic des champs trop libres, dans cet ordre :
`game_event.data`, `statistiques`, `mode`, `difficulte`, `reason`.

`game_event.data` utilise des modèles spécifiques par type d'événement.
`reason` utilise des codes stables ; le texte explicatif reste destiné à
l'affichage. Éviter les dictionnaires arbitraires insuffisamment
contraints.

## 1.6 Catalogue des erreurs --- point 10

  -----------------------------------------------------------------------
  Catégorie               Signification           Exemple
  ----------------------- ----------------------- -----------------------
  Erreur de protocole     Message impossible à    JSON invalide
                          interpréter ou          
                          violation du protocole  

  Refus métier            Message valide, action  Placement hors zone
                          interdite ou impossible 

  Erreur serveur          Incident interne        Exception serveur
                          pendant le traitement   
  -----------------------------------------------------------------------

Un refus métier ne ferme pas automatiquement la connexion. Un message
malformé ou une violation grave peut entraîner sa fermeture. Les codes,
conséquences et tentatives autorisées sont définis dans le catalogue
d'erreurs.

## 1.7 Tests de contrat --- point 13

Les tests indépendants de la logique métier couvrent les messages
valides/invalides, champs obligatoires/inconnus, types incorrects,
limites, versions incompatibles, séquences, transitions de connexion et
sérialisation/désérialisation.

Fichiers prévus : - `tests/commun/test_messages.py` -
`tests/commun/test_protocole.py`

Ces tests précèdent l'implémentation du transport WebSocket.

## 1.8 Résultats classés, invités et solo --- point 14

-   Solo : statistiques locales.
-   Duel entre deux joueurs identifiés : statistiques conservées côté
    serveur.
-   Duel avec invité : partie non classée, sans statistiques
    officielles.
-   Partie en mode triche : jamais classée.
-   Des statistiques locales d'invité sont possibles, mais ne
    constituent pas des résultats authentifiés.

Statistiques locales, résultats officiels et historique des parties
restent distincts.

## 1.9 Mode triche --- point 15

-   Autorisation globale définie par `triche_autorisee` dans
    `config_server.yaml`, communiquée dans `welcome`.
-   Mode triche choisi à la création du salon et figé pour la partie.
-   Refusé dès qu'il y a deux joueurs humains.
-   Pause réservée au propriétaire.
-   Le serveur est l'autorité : le client ne peut pas s'accorder
    lui-même une autorisation.
-   Une partie démarrée en mode triche reste définitivement non classée.

Distinguer l'activation dans la configuration serveur, l'autorisation
pour un salon et le choix effectif pour une partie.

## 1.10 Points déjà décidés

Les points 1, 4, 7, 8, 9 et 12 de `status.md` ne nécessitent pas de
nouvel arbitrage. Ils restent à vérifier et tester :

  Point                Vérification
  -------------------- ---------------------------------------------------
  1 --- Cycle de vie   Transitions couvertes par les tests d'intégration
  4 --- Handshake      Contrat et scénarios testés
  7 --- Séquencement   Doublons et trous de séquence testés
  8 --- Tick           Commandes appliquées au tick prévu
  9 --- Snapshot       Cohérence et resynchronisation vérifiées
  12 --- Versions      Refus explicite d'une version incompatible

« Décidé » ne signifie pas « implémenté et testé ».

## 1.11 Constats à documenter fidèlement

Ces points corrigent la documentation ; ils ne changent pas les règles
ou l'équilibrage :

-   Destruction simultanée des deux camps : **égalité**, conformément à
    `regles.py` (`actualiser_etat()` et `issue_pour()`).
-   Difficulté Expert : PV × **1,2** et attaque × **1,1**. Ne pas
    modifier le code pour retrouver l'ancien multiplicateur documentaire
    de 1,5.
-   Sept profils de difficulté, Duel compris.
-   Placement : le client programme l'action avec `programmer_poser()`.
    La mise en file n'est pas le résultat du placement. Le résultat
    définitif arrive après traitement de la commande.
-   Couleurs : `couleur_camp()` choisit une couleur relativement au camp
    du joueur (`mon_camp`).

------------------------------------------------------------------------

# 2. Étapes de réalisation

Les étapes sont ordonnées selon leurs dépendances. Chaque tag est créé
uniquement après fusion et validation des critères de sortie.

## Étape 0 --- Enregistrer la référence des décisions

**Travail** - intégrer la section 1 dans `docs/development/status.md` ou
dans un document de décisions référencé ; - aligner
`protocol/decisions.md` ; - distinguer explicitement les états décidé,
implémenté et testé.

**Critère de sortie :** décisions versionnées, non ambiguës et
référencées depuis les documents de développement.

**Tag :** `decisions-v1`

## Étape 1 --- Corriger la documentation obsolète

**Travail** 1. `characters.md` §8 : égalité en cas de destruction
simultanée. 2. `characters.md` §7 : Expert PV × 1,2 et attaque × 1,1. 3.
`engine_tests.md` : retirer les anciennes API `nombre_ennemis`,
`position_ennemi_*` et `decider_apparitions` lorsqu'elles ne
correspondent plus au code ; décrire les API actuelles et les sept
profils. 4. `display.md` : décrire `programmer_poser()` et le résultat
différé du placement. 5. `display.md` : expliquer les couleurs
relativement au camp du joueur. 6. `server/architecture.md` : documenter
`serializer.py`, le mode triche dans les sections concernées et le
chemin `config_server.yaml`.

Ne pas faire une simple correction ponctuelle de `android_deployment.md`
: le document décrit une architecture obsolète. Le marquer en attente de
refonte et le réécrire à l'étape Android, après la migration Pygame.

**Critère de sortie :** les documents corrigés ne contiennent plus les
affirmations identifiées comme fausses ; les éléments reportés sont
explicitement signalés.

**Tag :** `docs-consistency-v1`

## Étape 2 --- Compléter les tests de base et les contrats

**Travail** - écrire `tests/commun/test_messages.py` et
`tests/commun/test_protocole.py` ; - tester messages valides/invalides,
champs obligatoires/inconnus, limites, versions, séquences et
sérialisation ; - compléter les tests de `GestionnaireRessources` :
cache, préchargement, libération, fermetures répétées, utilisation après
fermeture et échec de chargement ; - tester le placement différé : mise
en file, puis acceptation ou refus à l'exécution ; - tester suspension
immédiate, absence de progression du tick, reconnexion avant 60
secondes, expiration, double déconnexion et révocation des anciens
jetons ; - tester les permissions et le caractère non classé du mode
triche ; - vérifier handshake, séquencement, tick, snapshots et
versions.

**Critère de sortie :** tests de contrat et tests ciblés passants ;
règles de déconnexion et de placement couvertes avant l'intégration
réseau.

**Tag :** `protocol-contracts-v1`

## Étape 3 --- Implémenter le serveur LAN

**Travail** - transport WebSocket avec `asyncio` et `websockets` ; -
`BoucleServeur` conservée dans son thread à 20 Hz ; - transfert
thread-safe entre boucle serveur et boucle `asyncio` ; - cycle de vie
des salons et transitions ; - jetons, révocation et rotation ; -
suspension immédiate et abandon après 60 secondes ; - payloads typés et
catalogue d'erreurs ; - snapshots, commandes et résultats de commandes.

**Critère de sortie :** le serveur accepte deux joueurs, applique les
règles de salon et de reconnexion, et passe ses tests automatisés.


Etape 3 en 5 sous étapes:
- 1/5 => feat_duel_session (feat(serveur)): session de partie à deux joueurs avec suspension immédiate

SessionPartie représente désormais deux participants, chacun avec son camp,
son jeton et sa présence. Les actions portent le camp de leur auteur et sont
dédupliquées sur (joueur_id, action_id), comme prévu en §7 des décisions.

La simulation est suspendue dès qu'un joueur humain est déconnecté, même si
l'autre reste connecté. Une déconnexion non reprise sous 60 s termine la
partie par abandon (défaite par abandon en duel). Le délai de 10 s
(pause_sans_connexion_secondes) est supprimé.

Les deux tests qui encodaient l'ancien délai sont réécrits volontairement.
Le mode solo est inchangé.

- 2/5 => feat_reconnection (feat(serveur)): expiration effective du délai de reprise et remplacement de connexion

Le délai de reconnexion (60 s) est désormais appliqué avec une horloge
injectable. À l'expiration, le joueur est retiré de son salon en attente,
ses jetons et son entrée sont purgés. Une déconnexion annule son état prêt.

Une reprise avec jeton valide ferme l'ancienne connexion (la dernière
connexion authentifiée remplace la précédente). Corrige un bug où la
fermeture tardive de l'ancienne socket marquait le joueur déconnecté et
relançait son délai alors qu'il était connecté via la nouvelle.

Le Joueur conserve sa Connexion en plus de sa socket.

- 3/5 => feat_ws_transport (refactor(serveur)): handlers par type de message et envoi sérialisé par connexion

_gerer_client est découpé en un handler par type de message. Chaque
connexion envoie ses messages via un point unique qui attribue le seq et
écrit sur la socket de façon atomique, pour que l'ordre des seq reste
garanti quand plusieurs tâches écrivent en même temps.

Les changements d'un salon (arrivée, départ, prêt) sont maintenant
diffusés à tous ses participants, et plus seulement au demandeur.

Aucun changement de comportement pour les messages existants.

- 4/5 => feat_lobbies (feat(serveur)): démarrage automatique de la partie et échanges de jeu

Quand les conditions sont réunies (deux joueurs prêts en duel, un joueur
prêt en solo), le salon passe à en_cours et crée la partie via
GestionnaireParties (Partie sans IA en duel). Chaque joueur reçoit
debut_partie puis un snapshot complet de son point de vue.

BoucleServeur diffuse les snapshots vers asyncio via call_soon_threadsafe.
Le serveur traite action (avec action_result après exécution effective),
resync_request, abandonner et partie_finished. Au retour d'un joueur, un
snapshot complet est envoyé avant la reprise de la simulation.

Quitter un salon en cours n'est pas assimilé à un abandon.

- 5/5 => feat_lan_server (test(serveur)): scénarios d'intégration du duel LAN et mise à jour des docs

Ajoute les tests d'intégration correspondant aux critères d'acceptation de
protocol/decisions.md §9 : identités distinctes, refus de version, reprise
par jeton, jeton renouvelé et ancien refusé, remplacement de connexion,
suspension et reprise au même tick, déduplication des actions, rupture de
seq, aucun jeton dans un snapshot.

capacite_max différent de 2 est refusé à la création d'un salon.

Met à jour status.md, lobby_manager.md, architecture.md et README pour
refléter l'état réel du serveur.



**Tag :** `lan-server-v1`

## Étape 4 --- Intégrer le client réseau

**Travail** - adaptateur réseau côté client ; - transport séparé du
moteur et du mode solo ; - aucune opération réseau bloquante dans la
boucle graphique ; - intégration des snapshots et événements ; -
corrélation des commandes avec leurs résultats définitifs ; - affichage
de l'acceptation ou du refus du placement après traitement ; - gestion
des pertes de connexion, reconnexions et erreurs métier.

**Critère de sortie :** un client rejoint un salon, joue, reçoit les
résultats des commandes et se reconnecte conformément aux décisions.

**Tag :** `lan-client-v1`

## Étape 5 --- Valider et durcir le duel LAN

**Travail** - essais de bout en bout sur deux machines ; - départs,
retours et déconnexions ; - suspension commune et abandon après 60
secondes ; - salons complets, départ du propriétaire et transfert de
propriété ; - erreurs de protocole et refus métier ; - snapshots,
séquences et resynchronisation ; - correction des problèmes de
concurrence et de stabilité.

**Critère de sortie :** duel LAN complet validé, y compris les scénarios
de déconnexion et reconnexion.

**Tag :** `lan-v1`

## Étape 6 --- Remplacer Tkinter par un menu entièrement Pygame

Cette étape peut être préparée en parallèle des étapes 3 à 5, dès que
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

## Étape 7 --- Mettre en place les comptes

À détailler dans une roadmap dédiée après stabilisation du duel LAN. Les
comptes ne doivent pas être un prérequis au fonctionnement du duel
invité.

**Critère de sortie :** comptes et cycle de vie testés, sans régression
du solo ni du mode invité.

**Tag :** `accounts-v1`

## Étape 8 --- Refaire et valider le déploiement Android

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

## Étape 9 --- Préparer l'ouverture Internet

Après validation du duel LAN, réaliser une revue spécifique de la
sécurité, de l'hébergement, de l'observabilité, de la protection contre
les abus et de la gestion des versions.

**Critère de sortie :** déploiement distant documenté, sécurisé,
supervisé et validé par des tests de bout en bout.

**Tag :** `internet-beta-v1`

------------------------------------------------------------------------

# 3. Règles de gestion des tags Git

-   Les tags sont des jalons, pas des branches.
-   Créer chaque tag sur le commit fusionné dans la branche principale.
-   Ne pas taguer le début d'un développement.
-   Taguer uniquement après réussite des tests et validation du critère
    de sortie.
-   En cas d'échec, corriger avant de créer le tag.
-   Les branches de travail peuvent suivre une convention distincte :
    `work/docs-consistency`, `work/protocol-contracts`,
    `work/lan-server`, etc.

# 4. Synthèse

    Ordre Étape                       Tag
  ------- --------------------------- -------------------------
        0 Référence des décisions     `decisions-v1`
        1 Cohérence documentaire      `docs-consistency-v1`
        2 Tests de base et contrats   `protocol-contracts-v1`
        3 Serveur LAN                 `lan-server-v1`
        4 Client réseau               `lan-client-v1`
        5 Validation du duel LAN      `lan-v1`
        6 Menu entièrement Pygame     `pygame-menu-v1`
        7 Comptes                     `accounts-v1`
        8 Prototype Android           `android-prototype-v1`
        9 Ouverture Internet          `internet-beta-v1`

**Chemin critique :** décisions → documentation de référence →
tests/contrats → serveur → client → validation LAN → Android.

**Travail anticipable en parallèle :** la migration du menu Pygame peut
avancer après stabilisation des contrats client, en parallèle des étapes
serveur/client/validation LAN. Le prototype Android attend la fin de la
migration Pygame.
