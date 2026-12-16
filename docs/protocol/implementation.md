# Protocole : modèles, codec et état de l'implémentation

-   **Statut :** Référence (code) ; transport WebSocket serveur implémenté, client multijoueur non intégré
-   **Domaine :** Protocole
-   **Version du protocole :** V1.0
-   **Rôle :** description technique du code qui applique le protocole
    (modèles, codec, désérialiseur, sérialiseur, connexions) et état de
    l'intégration serveur
-   **Documents associés :** `protocol/specification.md` (messages et
    sémantique), `development/decisions.md` (règles de cycle de vie),
    `server/architecture.md` (composants serveur)
-   **Limite du codec JSON :** 4 096 octets
-   **Dernière vérification des sources :** 2026-12-13

Ce document ne redéfinit ni l'enveloppe ni les noms de messages :
`specification.md` en est la référence. Il décrit ce que le code fait
aujourd'hui. Trois niveaux sont à distinguer :

-   **Contrat V1.0** : modèles de `commun/messages.py`.
-   **Implémentation présente** : modules Python fournis.
-   **Intégration serveur** : transport, handshake, salons, reconnexion ;
    elle est opérationnelle (`servir()` lance `ServeurWebSocket`).

La présence d'un modèle de message ne signifie pas que son traitement
est raccordé à un serveur WebSocket.

## 1. Modules

| Couche | Module | Responsabilité |
|---|---|---|
| Modèles de messages | `commun.messages` | Enveloppes strictes, payloads typés, registres `MESSAGES_CLIENT` et `MESSAGES_SERVEUR`, `valider_message(direction=…)` |
| Codec JSON | `commun.protocol` | Taille, syntaxe JSON, constantes interdites, validation par direction |
| Adaptateur entrant | `server.deserializer` | Validation des messages client, conversion de l'action de pose en commande moteur, codes d'erreur stables |
| Connexions | `server.connection_manager` | Objets connexion, états, compteur `seq` sortant |
| Sérialisation | `server.serializer` | État public et enveloppes `snapshot` |
| Parties | `server.game_manager` | Sessions de partie, actions, snapshots, cycle de vie |
| Simulation | `server.moteur` | Règles et état officiel |
| Transport réseau | `server.websocket_server` | Serveur WebSocket asyncio, handshake, identification, salons, échanges de partie, reconnexion et diffusion des messages |

Le moteur ne dépend pas de WebSocket : les adaptateurs convertissent les
messages en commandes internes et les états en structures publiques.

## 2. Enveloppe et connexions dans le code

Tous les modèles V1.0 dérivent de `Enveloppe` (voir `specification.md`
§2 pour la structure JSON).

| Champ | Modèle | Règle |
|---|---|---|
| `version_protocole` | `Literal["1.0"]` | Obligatoire |
| `type` | `Literal[...]` dans chaque message | Porté uniquement par l'enveloppe |
| `payload` | modèle typé par message | Obligatoire |
| `partie_id` | `Identifiant` facultatif | Obligatoire pour les messages de partie qui le déclarent |
| `tick` | entier strict `>= 0` | Obligatoire pour `snapshot`, `game_event`, `partie_finished` |
| `seq` | entier strict `>= 1` | Interdit côté client (`EnveloppeClient`, même `null`), obligatoire côté serveur (`EnveloppeServeur`) |

`server/connection_manager.py` définit `EtatConnexion`
(`EN_ATTENTE`, `PROTOCOLE_ACCEPTE`, `IDENTIFIEE`, `FERMEE`, voir
`development/decisions.md` §3), `Connexion`, `GestionnaireConnexions` et
`preparer_enveloppe_serveur()`.

-   `Connexion.prochain_seq()` incrémente un compteur protégé par un
    verrou ; le premier appel renvoie 1 ; chaque nouvelle `Connexion`
    repart d'un compteur neuf.
-   `preparer_enveloppe_serveur()` attribue le `seq` au moment de
    préparer l'enveloppe : l'intégration doit s'assurer que le message
    est ensuite bien émis sur cette connexion.
-   Le module gère un registre en mémoire, pas les sockets ni les tâches
    de réception et d'émission.
-   Il ne contient ni gestion des jetons, ni association joueur/salon,
    ni reprise : la présence du champ `jeton_reprise` dans les messages
    ne signifie pas que la reprise fonctionne.
-   `GestionnaireParties` mémorise un historique borné d'identifiants
    d'actions (`client_action_id`) ; la règle cible
    `(joueur_id, action_id)` est dans `decisions.md` §7.

## 3. Modèles de messages

Les types ci-dessous sont ceux enregistrés dans `MESSAGES_CLIENT` et
`MESSAGES_SERVEUR`.

### 3.1. Client vers serveur

| Type | Modèle | Payload / champs spécifiques |
|---|---|---|
| `hello` | `Hello` | `version_client` |
| `connexion` | `Connexion` | `pseudo`, `jeton_reprise` facultatif |
| `lister_salons` | `ListerSalons` | Objet vide |
| `creer_salon` | `CreerSalon` | `mode`, `difficulte` facultative, `capacite_max` (défaut 2, de 1 à 16) |
| `rejoindre_salon` | `RejoindreSalon` | `salon_id` |
| `quitter_salon` | `QuitterSalon` | Objet vide |
| `pret` | `Pret` | Objet vide |
| `action` | `Action` | `partie_id` obligatoire ; payload de pose typé |
| `resync_request` | `ResyncRequest` | `partie_id` obligatoire ; `dernier_tick_recu` et `derniere_seq_recue` facultatifs |
| `ping` | `Ping` | `horodatage_client` |
| `abandonner` | `Abandonner` | `partie_id` obligatoire ; objet vide |

À ce stade, le seul type d'action déclaré est `poser_personnage`, avec
les champs :

| Champ | Contrainte |
|---|---|
| `action_id` | Identifiant non vide, 64 caractères maximum |
| `action_type` | Littéral `poser_personnage` |
| `personnage` | Nom non vide, 32 caractères maximum |
| `x`, `y` | Entier strict ou flottant strict fini |

Le désérialiseur convertit cette action en `ActionPoser`. Toute autre
valeur de `action_type` est rejetée comme `action_non_supportee`.

### 3.2. Serveur vers client

| Type | Modèle | Payload / champs spécifiques |
|---|---|---|
| `welcome` | `Welcome` | `version_serveur`, `version_acceptee` |
| `refus` | `Refus` | `code`, `message`, `type_demande` facultatif |
| `error` | `Error` | `code`, `message`, `champ` et `type_demande` facultatifs |
| `connecte` | `Connecte` | `profil` (`pseudo`, `joueur_id`) et `jeton_reprise` |
| `salons` | `Salons` | Liste de `SalonPublic` |
| `salon` | `Salon` | Un `SalonPublic` |
| `debut_partie` | `DebutPartie` | `partie_id` dans l'enveloppe ; `salon_id`, `camp`, `catalogue` (liste d'`EntreeCatalogue`, coût réel éventuellement décimal), `portee_tour`, `graine`, `difficulte` facultative |
| `action_result` | `ActionResult` | `partie_id` ; `action_id`, `status`, `applied_tick` et `reason` |
| `snapshot` | `Snapshot` | `partie_id`, `tick` ; payload `EtatPublic` |
| `game_event` | `GameEvent` | `partie_id`, `tick` ; `event_type`, `data` |
| `partie_finished` | `PartieFinished` | `partie_id`, `tick` ; `vainqueur`, `egalite`, `statistiques`, `raison` |
| `pong` | `Pong` | Même structure de payload que `ping` |

### 3.3. Structure d'un salon public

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

### 3.4. Structure de l'état public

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
-   `tirs` : identifiant entier stable dans la partie, positions de départ et d'arrivée, durée restante et camp ;
-   `difficulte` et `raison_fin`, facultatifs.

Le sérialiseur construit cet état public depuis `Partie`, puis le valide
avec `EtatPublic`. Il n'expose pas les objets Python internes ni le
jeton propriétaire de la session ; il ne contient jamais de jeton de
reprise.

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
    "tirs": [
      {
        "id": 0,
        "depart": [120, 240],
        "arrivee": [180, 260],
        "duree": 0.1,
        "camp": "A"
      }
    ]
  }
}
```

## 4. Contraintes de validation des modèles

Les modèles héritent de `ModeleStrict`, configuré avec :

-   `extra="forbid"` : les champs supplémentaires sont refusés ;
-   `str_strip_whitespace=True` : les espaces périphériques des chaînes
    sont supprimés lors de la validation.

Les alias de types communs sont :

| Type | Contrainte |
|---|---|
| `Identifiant` | Chaîne non vide, 64 caractères maximum |
| `Pseudo` | Chaîne non vide, 32 caractères maximum |
| `NomPersonnage` | Chaîne non vide, 32 caractères maximum |
| `TexteCourt` | Chaîne non vide, 128 caractères maximum |
| `NombreFini` | Entier strict ou flottant strict fini |
| `Tick` | Entier strict supérieur ou égal à 0 |
| `Seq` | Entier strict supérieur ou égal à 1 |

Les types numériques sont stricts : un booléen n'est pas accepté comme
entier ou flottant. Les flottants non finis sont refusés par les
contraintes Pydantic et le codec JSON.

Les payloads vides utilisent le modèle `Vide`. Les champs optionnels
peuvent être omis ; `null` n'est accepté que pour les champs dont le
modèle autorise explicitement `None`.

## 5. Codec JSON

`commun/protocol.py` définit `VERSION_PROTOCOLE = "1.0"`,
`TAILLE_MAX_MESSAGE = 4096` et trois fonctions, toutes avec une
`direction` (`"client"` ou `"serveur"`) **obligatoire** :

-   `decoder_json(texte)` : niveau 1 uniquement. Taille en octets UTF-8,
    syntaxe JSON, constantes `NaN`, `Infinity`, `-Infinity` refusées,
    racine objet. Ne valide pas le message ; sert au désérialiseur ;
-   `decoder_message(texte, direction=…)` : `decoder_json` puis
    validation V1.0 complète par `valider_message` ;
-   `encoder_message(dict, direction=…)` : validation V1.0, JSON compact
    (`ensure_ascii=False`, `allow_nan=False`), refus au-delà de
    4 096 octets.

Les erreurs sont levées sous forme d'`ErreurProtocole`. Aucun message
historique (sans `version_protocole` ni `payload`) n'est accepté : le
mode de compatibilité de l'ancien codec a été supprimé.

## 6. Désérialisation des messages entrants

`server/deserializer.py` expose :

-   `message_depuis_dict()` ;
-   `message_depuis_json()` ;
-   `action_depuis_dict()` ;
-   `action_depuis_json()` ;
-   `ActionPoser` ;
-   `MessageInvalide`.

### 6.1. Validation d'un message client

`message_depuis_dict()` :

-   exige un dictionnaire ;
-   vérifie que `type` est présent et est une chaîne ;
-   appelle `valider_message(..., direction="client")` ;
-   rejette les types inconnus ou réservés au serveur ;
-   convertit les erreurs Pydantic en erreurs applicatives dotées d'un
    code et, si possible, d'un champ.

Le désérialiseur n'accepte que les modèles inscrits dans
`MESSAGES_CLIENT`.

### 6.2. Conversion d'une action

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

### 6.3. Codes d'erreur

Le désérialiseur produit notamment les codes suivants :

| Code | Signification |
|---|---|
| `message_invalide` | Racine ou entrée non exploitable |
| `message_trop_gros` | Limite de 4 096 octets dépassée |
| `json_invalide` | JSON invalide |
| `type_inconnu` | Type inconnu ou interdit dans le sens client |
| `champ_manquant` | Champ obligatoire absent |
| `champ_inconnu` | Champ supplémentaire interdit |
| `champ_invalide` | Type ou contrainte de champ non respecté |
| `version_incompatible` | Version du protocole non acceptée |
| `action_non_supportee` | Type de message ou type d'action non convertible en action moteur |

Ces codes sont ceux de l'adaptateur entrant ; ils ne constituent pas à
eux seuls un catalogue complet de toutes les erreurs serveur V1.0.

## 7. Sérialisation des états serveur

`server/serializer.py` expose notamment :

-   `snapshot_vers_dict()` ;
-   `serialiser_snapshot()` ;
-   `serialiser_partie()` (alias historique de `serialiser_snapshot()`)
    ;
-   `snapshot_vers_json()` ;
-   `session_vers_json()` ;
-   `partie_vers_json()`.

### 7.1. Construction de l'état public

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

### 7.2. Construction de l'enveloppe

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

### 7.3. Attribution de `seq`

Le sérialiseur ne possède pas le compteur de séquence. La connexion le
fournit. `Connexion.prochain_seq()` et `preparer_enveloppe_serveur()`
constituent les mécanismes dédiés à l'attribution de ce numéro.

L'intégration serveur doit attribuer un numéro distinct à chaque message
envoyé à chaque connexion destinataire, y compris lorsque plusieurs
clients reçoivent le même état logique.

## 8. Séparation entre simulation et réseau

Le moteur et les objets de partie n'effectuent aucune opération
WebSocket. Chaîne réalisée : la boucle de simulation fait avancer les
parties, le gestionnaire expose des snapshots, la couche réseau prépare
la représentation publique, attribue le `seq` de la connexion
destinataire, puis la boucle réseau envoie. Le passage entre le thread
de simulation et la boucle `asyncio` est décrit dans
`protocol/websocket_asyncio.md`.

Les sources contiennent `BoucleServeur`, le gestionnaire de parties et
le registre de connexions, mais pas l'orchestrateur WebSocket qui les
relie.

## 9. État de l'implémentation

| Élément | État |
|---|---|
| Enveloppe, modèles client et serveur, validation stricte | Présents |
| Codec JSON avec direction obligatoire, limite 4 096 octets, rejet de `NaN` et `Infinity` | Présent |
| Désérialisation des messages client, conversion de `poser_personnage` | Présentes (`tests/server/games/test_deserializer.py`) |
| Construction de `snapshot` | Présente (`tests/server/games/test_serializer.py`) |
| `seq` par connexion, registre en mémoire | Présents (`tests/server/network/test_connection_manager.py`) |
| Gestionnaire de parties, boucle de simulation | Présents |
| Tests de contrat des modèles et du codec (`tests/commun/test_messages.py`, `test_protocol.py`) | Présents |
| Transport WebSocket, handshake, jetons, salons, reprise | Présents (`server/websocket_server.py`) |
| Client multijoueur connecté au serveur | Non présent |

`server/cli.py` déclare le point d'entrée `aiematour-serveur`, mais
`servir(config_path)` lève encore `NotImplementedError`.

Défauts relevés dans une version précédente de ce document et
**corrigés** dans le code : le chemin directionnel du codec n'importe
plus de fonction absente (`valider_message_v1`) et les types historiques
(`bonjour`, `poser`, `etat_partie`…) ont disparu des énumérations.

Points de cohérence restants :

-   `GameEventPayload.data` et `PartieFinishedPayload.statistiques` sont
    des `dict[str, Any]` ; `mode` et `difficulte` sont des chaînes
    libres, pas des énumérations ;
-   `Snapshot` porte directement un `EtatPublic` dans son payload (pas
    de sous-champ `etat`) ; il n'existe pas de modèle `Resync` ;
-   `Pong` réutilise `PingPayload` et attend `horodatage_client` ;
-   `DebutPartiePayload` ne transporte plus `terrain` (`commun/terrain.py`
    est partagé) ;
-   les modèles `abandonner` et `resync_request`, les salons et le
    lancement de partie existent, sans orchestration serveur.

## 10. Travaux restants

1.  Écrire les tests de contrat : un exemple valide et plusieurs
    invalides par modèle, encodage et décodage dans les deux
    directions, exemples de `specification.md` validés contre les
    modèles (`feat_protocol_v1`, étape 2).
2.  Typer les structures encore génériques quand elles sont stabilisées.
3.  Définir les valeurs de `mode` et `difficulte`, les motifs de refus
    et le catalogue des erreurs (`specification.md` §15).
4.  Implémenter le transport, le handshake, les jetons, les salons et la
    reprise, puis les tests d'intégration à deux clients (étape 3).

## 11. Références du code

| Élément | Source |
|---|---|
| Codec JSON | `src/aiematour/commun/protocol.py` |
| Enveloppes, payloads, registres, validation | `src/aiematour/commun/messages.py` |
| Connexion, états, compteur `seq` | `src/aiematour/server/connection_manager.py` |
| Validation des messages entrants, conversion d'action | `src/aiematour/server/deserializer.py` |
| Snapshots et états publics | `src/aiematour/server/serializer.py` |
| Point d'entrée serveur incomplet | `src/aiematour/server/cli.py` |

En cas de divergence entre documents et code, identifier l'écart,
décider quel contrat prévaut, puis mettre à jour la spécification et le
code ensemble.
