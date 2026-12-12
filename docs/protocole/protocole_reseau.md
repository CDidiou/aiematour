# Protocole réseau AieMaTour

-   **Version du protocole :** V1.0
-   **Statut du contrat :** spécification applicative V1.0, à maintenir
    avec `protocole_communication.md`
-   **Statut de l'implémentation :** modèles et adaptateurs V1.0
    présents ; intégration réseau inachevée
-   **Transport prévu :** WebSocket
-   **Limite du codec JSON :** 4 096 octets
-   **Dernière vérification des sources :** 2026-12-11

Ce document décrit les mécanismes techniques du protocole AieMaTour et
leur état dans les sources Python examinées. Il complète
`protocole_communication.md` : ce dernier reste la référence
fonctionnelle pour les échanges et leur sémantique. Le présent document
décrit les modèles, le codec, la validation, la sérialisation et les
limites de l'implémentation.

Trois niveaux doivent être distingués :

-   **Contrat V1.0 :** format défini par les modèles communs et la
    spécification de communication.
-   **Implémentation présente :** comportement effectivement visible
    dans les modules Python fournis.
-   **Intégration serveur :** orchestration du transport, des sessions,
    des salons et des parties ; elle n'est pas encore opérationnelle.

La présence d'un modèle de message ne signifie pas que le traitement
fonctionnel correspondant est déjà relié à un serveur WebSocket.

------------------------------------------------------------------------

## 1. Périmètre et responsabilités

Le protocole applicatif est indépendant du moteur de jeu et de Pygame.
La V1.0 utilise des objets JSON encodés en UTF-8. WebSocket est le
transport prévu, mais il n'est pas encore démarré par le point d'entrée
serveur présent dans les sources.

  ----------------------------------------------------------------------------------
  Couche                  Module                             Responsabilité
                                                             constatée
  ----------------------- ---------------------------------- -----------------------
  Modèles de messages     `commun.messages`                  Enveloppes strictes,
                                                             payloads typés,
                                                             validation selon le
                                                             sens client ou serveur

  Codec JSON              `commun.protocole`                 Encodage/décodage JSON,
                                                             validation générale de
                                                             l'enveloppe, taille
                                                             maximale

  Adaptateur entrant      `server.deserializer`              Validation des messages
                                                             client et conversion de
                                                             l'action de pose en
                                                             commande moteur

  Connexions              `server.gestionnaire_connexions`   Objets connexion, états
                                                             de connexion et
                                                             compteur `seq` sortant
                                                             par connexion

  Sérialisation           `server.serializer`                Construction de l'état
                                                             public et des
                                                             enveloppes `snapshot`

  Gestion des parties     `server.game_manager`              Sessions de partie,
                                                             autorisations, actions,
                                                             snapshots et cycle de
                                                             vie des parties

  Simulation              `server.moteur`                    Validation métier,
                                                             règles et évolution de
                                                             l'état officiel

  Transport réseau        non présent                        Acceptation WebSocket,
                                                             lecture/écriture des
                                                             trames et orchestration
                                                             réseau
  ----------------------------------------------------------------------------------

Le serveur doit rester autoritaire : le client transmet des intentions ;
le serveur valide le contexte et les règles, applique les actions et
produit l'état officiel.

Le moteur ne doit pas dépendre de WebSocket. Les adaptateurs réseau
doivent convertir les messages en commandes internes et convertir les
états du moteur en structures publiques.

## 2. Modèle réseau

Les notions de connexion, session joueur, salon et partie sont
distinctes.

### 2.1. Connexion

`server/gestionnaire_connexions.py` définit :

-   `EtatConnexion` ;
-   `Connexion` ;
-   `GestionnaireConnexions` ;
-   `preparer_enveloppe_serveur()`.

Les états déclarés sont :

  -----------------------------------------------------------------------
  État                                Signification dans le code
  ----------------------------------- -----------------------------------
  `EN_ATTENTE`                        Connexion créée, en attente du
                                      message `hello`

  `PROTOCOLE_ACCEPTE`                 Négociation acceptée, en attente de
                                      l'identification

  `IDENTIFIEE`                        Joueur associé à la connexion

  `FERMEE`                            Connexion fermée
  -----------------------------------------------------------------------

Une connexion porte un identifiant opaque, un éventuel `joueur_id`, des
horodatages monotones et son compteur privé `_seq_sortant`.

Le module ne dépend pas d'une classe WebSocket concrète. Il gère un
registre de connexions en mémoire, pas les sockets ni les tâches de
réception/émission.

### 2.2. Session joueur

Les modèles de messages prévoient l'identification et la reprise au
moyen de `connexion` et `jeton_reprise`. Toutefois, les sources fournies
ne contiennent pas de gestionnaire complet de sessions joueurs qui
implémente la durée de vie, la rotation, la révocation ou la reprise
effective de ces jetons.

Il ne faut donc pas déduire de la présence du champ `jeton_reprise` que
le mécanisme de reprise est opérationnel.

### 2.3. Salon

Les modèles communs décrivent un salon public et les messages de
création, de liste, de jonction et de sortie. Les sources examinées ne
fournissent pas un service réseau complet qui orchestre ces opérations.

Le détail fonctionnel du cycle de vie des salons reste à maintenir dans
`protocole_communication.md` et dans les décisions d'architecture
associées.

### 2.4. Partie

Une partie est identifiée par `partie_id` et possède un compteur de
simulation `tick`. Les messages liés à la partie portent `partie_id`
dans l'enveloppe.

Le moteur et le gestionnaire de parties sont indépendants du transport.
Le compteur `tick` est un compteur de simulation de partie ; il ne doit
pas être confondu avec le compteur `seq` d'une connexion.

## 3. Enveloppe JSON V1.0

### 3.1. Structure commune

Tous les modèles V1.0 dérivent de `Enveloppe` et utilisent la structure
suivante :

``` json
{
  "version_protocole": "1.0",
  "type": "action",
  "partie_id": "partie-123",
  "payload": {
    "action_id": "action-000042",
    "action_type": "poser_personnage",
    "personnage": "Golem",
    "x": 240,
    "y": 470
  }
}
```

Les champs contextuels `partie_id`, `tick` et `seq` ne sont présents que
lorsque le type de message les prévoit. Les modèles et
`model_dump(..., exclude_none=True)` permettent d'omettre les champs
facultatifs absents.

### 3.2. Champs de l'enveloppe

  -----------------------------------------------------------------------
  Champ                   Modèle                  Règle
  ----------------------- ----------------------- -----------------------
  `version_protocole`     `Literal["1.0"]`        Obligatoire, valeur
                                                  exacte `"1.0"`

  `type`                  chaîne, puis            Obligatoire et
                          `Literal[...]` dans     déterminé par le modèle
                          chaque message          concret

  `payload`               objet                   Obligatoire ; schéma
                                                  typé par message

  `partie_id`             identifiant facultatif  Obligatoire pour les
                                                  messages de partie qui
                                                  le déclarent

  `tick`                  entier strict `>= 0`    Obligatoire pour
                          facultatif              `snapshot`,
                                                  `game_event` et
                                                  `partie_finished`

  `seq`                   entier strict `>= 1`    Interdit côté client ;
                          facultatif dans la base obligatoire côté
                                                  serveur
  -----------------------------------------------------------------------

`EnveloppeClient` interdit explicitement la présence de `seq`, y compris
si sa valeur est `null`. `EnveloppeServeur` impose un `seq` entier
supérieur ou égal à 1.

`type` est exclusivement porté par l'enveloppe. Les modèles ne
dupliquent pas ce champ dans le payload.

### 3.3. Direction des messages

-   Client vers serveur : `version_protocole`, `type`, `payload` et les
    champs contextuels déclarés par le modèle. Aucun `seq`.
-   Serveur vers client : `version_protocole`, `type`, `payload`, `seq`
    et les champs contextuels déclarés par le modèle.

La validation de direction est assurée par les registres
`MESSAGES_CLIENT` et `MESSAGES_SERVEUR` dans `commun.messages`.

## 4. Identifiants et séquencement

### 4.1. `seq` -- compteur par connexion

`Connexion.prochain_seq()` incrémente un compteur protégé par un verrou.
Le premier appel renvoie `1`. Chaque nouvelle instance `Connexion`
dispose d'un compteur neuf.

Règles implémentées dans `gestionnaire_connexions.py` :

-   compteur propre à une connexion ;
-   incrément atomique au sein de l'instance ;
-   première valeur égale à 1 ;
-   nouveau flux lors de la création d'une nouvelle connexion ;
-   aucun compteur de séquence stocké dans le moteur de simulation.

`preparer_enveloppe_serveur()` attribue un `seq` et construit
l'enveloppe de base avec `version_protocole`, `type`, `seq` et
`payload`. Il ajoute `partie_id` et `tick` lorsqu'ils sont fournis.

Le code attribue le numéro au moment de préparer l'enveloppe.
L'intégration devra veiller à ce que cette préparation corresponde bien
à un message effectivement émis sur la connexion destinataire.

### 4.2. `tick` -- compteur de simulation

`tick` est propre à une partie. La convention fonctionnelle de la
spécification est qu'un snapshot marqué `tick: N` décrit l'état après le
tick N.

Avec la simulation du jeu à 20 Hz, un tick représente 0,05 seconde de
simulation. Le tick n'est pas réinitialisé par une reconnexion.

### 4.3. `action_id` -- identifiant d'action

Le payload `ActionPoserPersonnage` contient `action_id`. Le
désérialiseur le transmet à la commande interne sous le nom
`client_action_id` (avec une propriété `action_id`).

Le `GestionnaireParties` possède une logique de mémorisation limitée des
identifiants d'actions pour éviter le traitement multiple d'une demande.
La portée et la durée de conservation doivent être vérifiées dans la
documentation du gestionnaire de parties ; elles ne sont pas garanties
par le seul modèle Pydantic.

### 4.4. Identifiants de partie et de salon

-   `partie_id` est un champ d'enveloppe pour les messages liés à une
    simulation.
-   `salon_id` est un champ de payload des messages et structures de
    salon.
-   Ces identifiants ne sont pas interchangeables.

## 5. Familles de messages et modèles présents

Les types ci-dessous sont ceux enregistrés dans `MESSAGES_CLIENT` et
`MESSAGES_SERVEUR` de `commun.messages.py`. Leur présence indique qu'ils
peuvent être validés structurellement ; elle ne garantit pas que leur
traitement métier ou réseau soit raccordé.

### 5.1. Client vers serveur

  -----------------------------------------------------------------------
  Type                    Modèle                  Payload / champs
                                                  spécifiques
  ----------------------- ----------------------- -----------------------
  `hello`                 `Hello`                 `version_client`

  `connexion`             `Connexion`             `pseudo`,
                                                  `jeton_reprise`
                                                  facultatif

  `lister_salons`         `ListerSalons`          Objet vide

  `creer_salon`           `CreerSalon`            `mode`, `difficulte`
                                                  facultative,
                                                  `capacite_max` (défaut
                                                  2, de 1 à 16)

  `rejoindre_salon`       `RejoindreSalon`        `salon_id`

  `quitter_salon`         `QuitterSalon`          Objet vide

  `pret`                  `Pret`                  Objet vide

  `action`                `Action`                `partie_id` obligatoire
                                                  ; payload de pose typé

  `resync_request`        `ResyncRequest`         `partie_id` obligatoire
                                                  ; `dernier_tick_recu`
                                                  et `derniere_seq_recue`
                                                  facultatifs

  `ping`                  `Ping`                  `horodatage_client`

  `abandonner`            `Abandonner`            `partie_id` obligatoire
                                                  ; objet vide
  -----------------------------------------------------------------------

À ce stade, le seul type d'action déclaré est `poser_personnage`, avec
les champs :

  Champ           Contrainte
  --------------- ---------------------------------------------
  `action_id`     Identifiant non vide, 64 caractères maximum
  `action_type`   Littéral `poser_personnage`
  `personnage`    Nom non vide, 32 caractères maximum
  `x`, `y`        Entier strict ou flottant strict fini

Le désérialiseur convertit cette action en `ActionPoser`. Toute autre
valeur de `action_type` est rejetée comme `action_non_supportee`.

### 5.2. Serveur vers client

  -----------------------------------------------------------------------
  Type                    Modèle                  Payload / champs
                                                  spécifiques
  ----------------------- ----------------------- -----------------------
  `welcome`               `Welcome`               `version_serveur`,
                                                  `version_acceptee`

  `refus`                 `Refus`                 `code`, `message`,
                                                  `type_demande`
                                                  facultatif

  `error`                 `Error`                 `code`, `message`,
                                                  `champ` et
                                                  `type_demande`
                                                  facultatifs

  `connecte`              `Connecte`              `profil` (`pseudo`,
                                                  `joueur_id`) et
                                                  `jeton_reprise`

  `salons`                `Salons`                Liste de `SalonPublic`

  `salon`                 `Salon`                 Un `SalonPublic`

  `debut_partie`          `DebutPartie`           `partie_id` dans
                                                  l'enveloppe ;
                                                  `salon_id`, `camp`,
                                                  `terrain`, `catalogue`,
                                                  `graine` dans le
                                                  payload

  `action_result`         `ActionResult`          `partie_id` ;
                                                  `action_id`, `status`,
                                                  `applied_tick` et
                                                  `reason`

  `snapshot`              `Snapshot`              `partie_id`, `tick` ;
                                                  payload `EtatPublic`

  `game_event`            `GameEvent`             `partie_id`, `tick` ;
                                                  `event_type`, `data`

  `partie_finished`       `PartieFinished`        `partie_id`, `tick` ;
                                                  `vainqueur`, `egalite`,
                                                  `statistiques`,
                                                  `raison`

  `pong`                  `Pong`                  Même structure de
                                                  payload que `ping`
  -----------------------------------------------------------------------

### 5.3. Structure d'un salon public

`SalonPublic` contient :

-   `salon_id` ;
-   `mode` ;
-   `statut`, limité à `attente`, `en_cours` ou `ferme` ;
-   `participants`, liste de participants avec `pseudo`, `pret` et
    `camp` facultatif (`A` ou `B`) ;
-   `capacite_max`, entier strict compris entre 1 et 16 ;
-   `difficulte`, facultative.

Les valeurs de `mode` et `difficulte` sont des chaînes contraintes en
longueur, pas des énumérations fermées dans le modèle actuel.

### 5.4. Structure de l'état public

Le payload de `snapshot` est directement un `EtatPublic`, et
non un objet contenant un sous-champ `etat`.

`EtatPublic` contient :

-   `etat` : `en_cours`, `victoire`, `defaite` ou `egalite` ;
-   `mon_camp` : `A` ou `B` ;
-   `energie` et `energie_max` ;
-   `tours` : identifiant, camp, coordonnées, points de vie, état vivant
    et rayon ;
-   `soldats` : identifiant, camp, nom, coordonnées, points de vie et
    rayon ;
-   `tirs` : positions de départ et d'arrivée, durée et camp ;
-   `difficulte` et `raison_fin`, facultatifs.

Le sérialiseur construit cet état public depuis `Partie`, puis le valide
avec `EtatPublic`. Il n'expose pas les objets Python internes ni le
jeton propriétaire de la session.

Exemple réduit conforme à la structure du modèle :

``` json
{
  "version_protocole": "1.0",
  "type": "snapshot",
  "partie_id": "partie-123",
  "tick": 42,
  "seq": 13,
  "payload": {
    "etat": "en_cours",
    "mon_camp": "A",
    "energie": 75,
    "energie_max": 100,
    "tours": [],
    "soldats": [],
    "tirs": []
  }
}
```

## 6. Contraintes de validation des modèles

Les modèles héritent de `ModeleStrict`, configuré avec :

-   `extra="forbid"` : les champs supplémentaires sont refusés ;
-   `str_strip_whitespace=True` : les espaces périphériques des chaînes
    sont supprimés lors de la validation.

Les alias de types communs sont :

  Type              Contrainte
  ----------------- -----------------------------------------
  `Identifiant`     Chaîne non vide, 64 caractères maximum
  `Pseudo`          Chaîne non vide, 32 caractères maximum
  `NomPersonnage`   Chaîne non vide, 32 caractères maximum
  `TexteCourt`      Chaîne non vide, 128 caractères maximum
  `NombreFini`      Entier strict ou flottant strict fini
  `Tick`            Entier strict supérieur ou égal à 0
  `Seq`             Entier strict supérieur ou égal à 1

Les types numériques sont stricts : un booléen n'est pas accepté comme
entier ou flottant. Les flottants non finis sont refusés par les
contraintes Pydantic et le codec JSON.

Les payloads vides utilisent le modèle `Vide`. Les champs optionnels
peuvent être omis ; `null` n'est accepté que pour les champs dont le
modèle autorise explicitement `None`.

## 7. Codec JSON

### 7.1. Constantes

`commun/protocole.py` définit :

``` python
VERSION_PROTOCOLE = "1.0"
TAILLE_MAX_MESSAGE = 4096
```

### 7.2. Encodage

`encoder_message()` :

1.  contrôle que l'entrée est un dictionnaire ;
2.  contrôle la présence d'un `type` non vide ;
3.  vérifie l'enveloppe V1.0 lorsqu'un des champs `version_protocole` ou
    `payload` est présent ;
4.  encode en JSON compact avec `ensure_ascii=False` et
    `allow_nan=False` ;
5.  mesure la taille après encodage UTF-8 ;
6.  refuse tout message supérieur à 4 096 octets.

### 7.3. Décodage

`decoder_message()` :

1.  accepte une chaîne ou des octets ;
2.  contrôle la taille en octets UTF-8 ;
3.  décode le JSON ;
4.  refuse les constantes non standard `NaN`, `Infinity` et `-Infinity`
    ;
5.  exige une racine objet ;
6.  vérifie le champ `type` ;
7.  contrôle les champs généraux de l'enveloppe V1.0 lorsqu'elle est
    détectée.

### 7.4. Limite de la validation du codec

Le codec ne remplace pas la validation Pydantic du message concret. Le
chemin nominal du désérialiseur est :

1.  `decoder_message()` pour le décodage et les contrôles généraux ;
2.  `message_depuis_dict()` ;
3.  `valider_message(..., direction="client")` pour sélectionner et
    valider le modèle correspondant.

Le codec accepte encore un mode de compatibilité historique lorsqu'il
reçoit un dictionnaire contenant seulement `type`. Les types historiques
figurent aussi dans les énumérations `TypeMessageClient` et
`TypeMessageServeur`. Ces déclarations de compatibilité ne les rendent
pas valides dans les registres stricts V1.0 de `commun.messages`.

## 8. Désérialisation des messages entrants

`server/deserializer.py` expose :

-   `message_depuis_dict()` ;
-   `message_depuis_json()` ;
-   `action_depuis_dict()` ;
-   `action_depuis_json()` ;
-   `ActionPoser` ;
-   `MessageInvalide`.

### 8.1. Validation d'un message client

`message_depuis_dict()` :

-   exige un dictionnaire ;
-   vérifie que `type` est présent et est une chaîne ;
-   appelle `valider_message(..., direction="client")` ;
-   rejette les types inconnus ou réservés au serveur ;
-   convertit les erreurs Pydantic en erreurs applicatives dotées d'un
    code et, si possible, d'un champ.

Le désérialiseur n'accepte que les modèles inscrits dans
`MESSAGES_CLIENT`.

### 8.2. Conversion d'une action

`action_depuis_dict()` et `action_depuis_json()` valident une enveloppe
client, puis vérifient qu'il s'agit d'un `Action`.

Le seul `action_type` actuellement pris en charge est
`poser_personnage`. Il est converti en `ActionPoser` avec :

-   `personnage` ;
-   `x` et `y` ;
-   `client_action_id` ;
-   `partie_id`.

Les messages de salon, de connexion, de synchronisation ou de contrôle
ne sont pas des actions du moteur et ne peuvent pas être convertis par
ces fonctions.

### 8.3. Codes d'erreur

Le désérialiseur produit notamment les codes suivants :

  -----------------------------------------------------------------------
  Code                                Signification
  ----------------------------------- -----------------------------------
  `message_invalide`                  Racine ou entrée non exploitable

  `message_trop_gros`                 Limite de 4 096 octets dépassée

  `json_invalide`                     JSON invalide

  `type_inconnu`                      Type inconnu ou interdit dans le
                                      sens client

  `champ_manquant`                    Champ obligatoire absent

  `champ_inconnu`                     Champ supplémentaire interdit

  `champ_invalide`                    Type ou contrainte de champ non
                                      respecté

  `version_incompatible`              Version du protocole non acceptée

  `action_non_supportee`              Type de message ou type d'action
                                      non convertible en action moteur
  -----------------------------------------------------------------------

Ces codes sont ceux de l'adaptateur entrant ; ils ne constituent pas à
eux seuls un catalogue complet de toutes les erreurs serveur V1.0.

## 9. Sérialisation des états serveur

`server/serializer.py` expose notamment :

-   `snapshot_vers_dict()` ;
-   `serialiser_snapshot()` ;
-   `serialiser_partie()` (alias historique de `serialiser_snapshot()`)
    ;
-   `snapshot_vers_json()` ;
-   `session_vers_json()` ;
-   `partie_vers_json()`.

### 9.1. Construction de l'état public

Le sérialiseur extrait depuis `Partie` l'état visible par un camp donné
:

-   résultat de la partie vu par ce camp ;
-   camp du destinataire ;
-   énergie et énergie maximale ;
-   tours ;
-   soldats ;
-   tirs ;
-   difficulté et raison de fin, si elles sont fournies.

Les nombres sont contrôlés : les booléens ne sont pas acceptés comme
nombres et les flottants doivent être finis.

### 9.2. Construction de l'enveloppe

`snapshot_vers_dict()` construit une enveloppe V1.0 de type `snapshot`. Il exige :

-   un `tick` entier strict supérieur ou égal à zéro ;
-   un `seq` entier strict supérieur ou égal à 1 ;
-   un `partie_id` non vide ;

Le `seq` est un argument obligatoire du sérialiseur. Il doit provenir de
la connexion destinataire, et non du compteur de tick ou d'un compteur
global de partie.

`serialiser_snapshot(session, seq, ...)` reprend `session.tick`,
`session.partie_id`, le camp et la difficulté de la session, puis
délègue à `snapshot_vers_dict()`.

### 9.3. Attribution de `seq`

Le sérialiseur ne possède pas le compteur de séquence. La connexion le
fournit. `Connexion.prochain_seq()` et `preparer_enveloppe_serveur()`
constituent les mécanismes dédiés à l'attribution de ce numéro.

L'intégration serveur doit attribuer un numéro distinct à chaque message
envoyé à chaque connexion destinataire, y compris lorsque plusieurs
clients reçoivent le même état logique.

## 10. Séparation entre simulation et réseau

Le moteur et les objets de partie ne doivent pas effectuer directement
d'opérations WebSocket.

La séparation prévue est la suivante :

1.  la boucle de simulation fait avancer les parties ;
2.  le gestionnaire de parties expose les états ou snapshots nécessaires
    ;
3.  la couche réseau prépare une représentation publique ;
4.  le compteur `seq` est attribué pour la connexion destinataire ;
5.  la boucle réseau envoie le message.

Si la simulation et le transport s'exécutent dans des threads ou boucles
distincts, le passage des états doit être synchronisé. Le thread de
simulation ne doit pas écrire directement sur une connexion WebSocket ou
manipuler une tâche asyncio appartenant à une autre boucle.

Les sources fournies contiennent `BoucleServeur`, le gestionnaire de
parties et le registre de connexions, mais pas l'orchestrateur WebSocket
qui relie ces composants.

## 11. État réel de l'implémentation

### 11.1. Éléments présents

  -----------------------------------------------------------------------
  Élément                             État dans les sources
  ----------------------------------- -----------------------------------
  Enveloppe commune V1.0              Modèles présents

  Modèles client typés                Présents

  Modèles serveur typés               Présents

  Payloads métier principaux          Présents

  Validation Pydantic stricte         Présente

  Codec JSON UTF-8                    Présent

  Limite de 4 096 octets              Présente

  Rejet de NaN et Infinity            Présent

  Désérialisation des messages client Présente

  Conversion de `poser_personnage` en Présente
  commande moteur                     

  Construction de `snapshot`          Présente
                                      

  Attribution de `seq` par objet      Présente
  connexion                           

  Registre de connexions en mémoire   Présent

  Gestionnaire de parties             Présent dans le paquet serveur

  Boucle de simulation hébergée       Présente dans le paquet serveur

  Transport WebSocket opérationnel    Non présent

  Orchestration complète              Non présente
  handshake/session/salon             

  Client multijoueur connecté au      Non démontré par les sources
  serveur                             fournies
  -----------------------------------------------------------------------

### 11.2. Compatibilité historique

`commun.protocole` conserve des valeurs historiques dans
`TypeMessageClient` et `TypeMessageServeur`, notamment `bonjour`,
`poser`, `poser_personnage`, `bienvenue`, `resultat_pose`, `fin_partie`,
`erreur` et `etat_partie`.

En parallèle, `commun.messages` définit les registres stricts V1.0. Les
anciens noms ne figurent pas dans ces registres. Ils sont donc des
éléments de compatibilité déclarés dans les énumérations du codec, pas
des types de message acceptés par le validateur strict V1.0.

Le désérialiseur documente explicitement qu'il n'accepte que les
enveloppes V1.0 et ne convertit que l'action `poser_personnage` portée
par le message générique `action`.

### 11.3. Serveur réseau non opérationnel

`server/cli.py` déclare le point d'entrée `aiematour-serveur`, mais
`servir(config_path)` lève encore `NotImplementedError`.

La présence des modèles, du codec, des adaptateurs, du gestionnaire de
connexions et de la boucle de simulation ne signifie donc pas que le
serveur WebSocket est prêt à accepter des clients.

### 11.4. Défaut à corriger dans le chemin de validation directionnelle du codec

Dans les sources examinées, `commun/protocole.py` importe
`valider_message_v1` lorsque `encoder_message()` ou `decoder_message()`
est appelé avec `direction="client"` ou `direction="serveur"` pour un
message V1.0.

Or `commun/messages.py` expose `valider_message()` mais ne définit pas
`valider_message_v1`.

Il existe donc une incohérence entre ces deux modules : le chemin
directionnel du codec tente d'importer un symbole absent. Le
désérialiseur évite actuellement ce chemin en appelant
`decoder_message()` sans argument `direction`, puis en validant
séparément avec `valider_message()`. En revanche, les fonctions du
sérialiseur qui appellent `encoder_message(..., direction="serveur")`
sont susceptibles de rencontrer cette erreur.

**Action recommandée :** remplacer cet appel par la fonction de
validation V1.0 réellement définie (`valider_message`) ou créer
explicitement l'adaptateur manquant, puis ajouter des tests d'encodage
et de décodage dans les deux directions. Ce point est un défaut de code
identifié par inspection statique ; les tests du dépôt complet n'étaient
pas inclus dans l'archive de sources fournie.

### 11.5. Autres points de cohérence à vérifier

-   `messages.py` définit des modèles stricts et typés, mais
    `DebutPartiePayload.terrain`, `catalogue`, `GameEventPayload.data`
    et `PartieFinishedPayload.statistiques` restent des structures
    génériques (`dict[str, Any]` ou liste de dictionnaires).
-   Les modèles imposent `version_serveur` dans `welcome` et `joueur_id`
    dans le profil de `connecte`. Les exemples de
    `protocole_communication.md` doivent être alignés sur ces champs.
-   `Snapshot` et `Resync` attendent directement un `EtatPublic` dans
    `payload`. Les exemples qui imbriquent un second objet `etat` dans
    `payload` ne correspondent pas au modèle actuel.
-   Le modèle `Pong` réutilise `PingPayload` et attend donc
    `horodatage_client`.
-   Les modèles `abandonner`, `resync_request`, les salons et le
    lancement de partie existent, mais leur orchestration complète n'est
    pas présente dans le serveur réseau.

## 12. Points restant à finaliser

Les modèles définissent une base V1.0, mais certains contrats métier ou
comportements opérationnels restent à préciser ou à relier :

1.  Définir les valeurs autorisées pour `mode` et `difficulte`.
2.  Définir précisément les structures `terrain`, `catalogue`,
    `game_event.data` et `statistiques`.
3.  Définir les durées, rotations et règles de révocation des jetons de
    reprise.
4.  Définir le cycle de vie des salons et les transitions de présence.
5.  Définir le comportement exact de `abandonner`.
6.  Fixer la politique de déduplication et la durée de conservation des
    `action_id`.
7.  Fixer l'ordre d'émission entre `action_result`, événements et
    snapshots.
8.  Définir les règles de reconnexion et de resynchronisation au-delà
    des champs déjà présents.
9.  Implémenter l'orchestrateur WebSocket et relier les modèles au
    gestionnaire de parties.
10. Ajouter et exécuter les tests d'intégration client/serveur.

Ces points ne doivent pas être présentés comme des fonctionnalités déjà
opérationnelles.

## 13. Plan d'action technique recommandé

### Priorité 1 -- Fiabiliser les composants présents

-   Corriger l'import inexistant `valider_message_v1` dans
    `commun/protocole.py`.
-   Ajouter des tests pour `encoder_message` et `decoder_message` avec
    les deux directions.
-   Tester la conformité de chaque modèle client et serveur.
-   Vérifier les exemples JSON contre les modèles Pydantic.
-   Vérifier que le sérialiseur produit un `snapshot` conforme
    (une resynchronisation est servie par un `snapshot`).

### Priorité 2 -- Finaliser le contrat

-   Aligner les exemples de `protocole_communication.md` sur les
    payloads réels.
-   Typiser les structures encore génériques lorsqu'elles sont
    stabilisées.
-   Définir les codes d'erreur et les transitions de cycle de vie.
-   Clarifier la reprise de session, l'abandon et la resynchronisation.

### Priorité 3 -- Assembler le serveur réseau

-   Implémenter le transport WebSocket.
-   Orchestrer `hello` / `welcome`, puis `connexion` / `connecte`.
-   Associer les connexions aux joueurs et aux salons.
-   Router les actions vers `GestionnaireParties`.
-   Attribuer `seq` par connexion destinataire.
-   Diffuser les snapshots et événements.
-   Gérer les fermetures, délais d'attente et reprises de connexion.

### Priorité 4 -- Valider l'ensemble

-   Tests de contrat des messages et payloads.
-   Tests de taille et de décodage JSON.
-   Tests de séquence par connexion.
-   Tests d'idempotence des actions.
-   Tests de snapshot et resynchronisation.
-   Tests d'intégration avec deux clients.
-   Tests de déconnexion et reconnexion.

## 14. Références du code

Chemins relatifs à la racine du dépôt :

  ---------------------------------------------------------------------------------------
  Élément                             Source
  ----------------------------------- ---------------------------------------------------
  Constantes, énumérations de types   `src/aiematour/commun/protocole.py`
  et codec JSON                       

  Enveloppes, payloads, registres et  `src/aiematour/commun/messages.py`
  validation Pydantic                 

  Connexion, états et compteur `seq`  `src/aiematour/server/gestionnaire_connexions.py`

  Validation des messages entrants et `src/aiematour/server/deserializer.py`
  conversion d'action                 

  Construction des snapshots et états `src/aiematour/server/serializer.py`
  publics                             

  Point d'entrée serveur encore       `src/aiematour/server/cli.py`
  incomplet                           
  ---------------------------------------------------------------------------------------

L'archive de sources examinée ne contenait pas le répertoire `tests/`.
Les références et résultats de tests ne peuvent donc pas être certifiés
à partir de cette archive.

## 15. Références documentaires et cohérence

-   `docs/protocole/protocole_communication.md` : référence
    fonctionnelle des échanges, de leur sémantique et du cycle de
    communication.
-   `docs/protocole/protocole_reseau.md` : présent document ; détails
    techniques, modèles, codec et état de l'implémentation.
-   `docs/serveur/decisions_server_v2.0.md` : décisions d'architecture et de
    cycle de vie à confronter aux modèles avant toute évolution.
-   `docs/architecture/architecture_client_serveur.md` : répartition des
    responsabilités entre client, serveur et moteur.
-   `docs/architecture/architecture_jeu.md` : organisation actuelle des modules
    Python.

En cas de divergence, ne pas inventer une règle pour rendre les
documents artificiellement cohérents : identifier l'écart, décider quel
contrat doit prévaloir, puis mettre à jour la spécification et le code
ensemble.

## 16. Synthèse

Le protocole V1.0 dispose désormais de véritables modèles stricts
d'enveloppe et de payload, d'un validateur par direction, d'un codec
JSON, d'un désérialiseur d'actions, d'un sérialiseur de snapshots et
d'un gestionnaire de connexions qui attribue `seq` par connexion.

Les principaux constats sont :

1.  L'enveloppe V1.0 est définie par `Enveloppe`, `EnveloppeClient` et
    `EnveloppeServeur`.
2.  Les messages sont sélectionnés et validés par les registres
    `MESSAGES_CLIENT` et `MESSAGES_SERVEUR`.
3.  Le seul type d'action de jeu actuellement pris en charge par le
    désérialiseur est `poser_personnage`.
4.  `tick` relève de la partie ; `seq` relève de la connexion ;
    `action_id` identifie une demande.
5.  `snapshot` transporte directement un `EtatPublic` dans son payload
    (il n'existe pas de type `resync` : voir `decisions_server_v2.0.md`).
6.  La taille maximale du message JSON est de 4 096 octets.
7.  Le codec conserve des noms historiques dans ses énumérations, mais
    les modèles stricts V1.0 ne les acceptent pas.
8.  Le chemin directionnel du codec référence actuellement une fonction
    absente (`valider_message_v1`) et doit être corrigé.
9.  Le point d'entrée serveur réseau lève encore `NotImplementedError` :
    le transport WebSocket et son orchestration restent à développer.

Le protocole est donc **modélisé et partiellement outillé**, mais il ne
faut pas encore le qualifier de serveur multijoueur opérationnel.
