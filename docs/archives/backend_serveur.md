!! Document obsolète: le jeu passe sur architecture_client_serveur.md !!

# Couche serveur : `game_manager`, `game_loop`, `serializer`, `deserializer`

Ce document décrit les quatre modules qui séparent le moteur de jeu
(`moteur/regles.py`) de ses consommateurs : le futur backend Flask /
Socket.IO, mais aussi le client Pygame ou les tests. Aucun de ces modules ne
dépend de Pygame, de Flask ou de Socket.IO.

## 1. Vue d'ensemble

```text
 Navigateur                       Backend web (à écrire)                    Moteur
 ──────────                       ──────────────────────                    ──────
 message JSON ──► deserializer ──► ActionPoser ──► game_manager.poser() ──► Partie
                  (forme)                          (accès, idempotence)     (règles)

                                   game_loop (thread)
                                     │  tick toutes les ~50 ms
                                     ▼
                                   game_manager.avancer_toutes(dt) ──────► Partie.avancer(dt)
                                     │
                                     └─ callback sur_tick ──► serializer ──► JSON ──► navigateur
```

| Module | Rôle | Sens |
| --- | --- | --- |
| `deserializer.py` | Valider la **forme** d'un message entrant et le convertir en action typée | navigateur → serveur |
| `game_manager.py` | Héberger plusieurs parties isolées, contrôler l'accès, appliquer les actions | cœur |
| `game_loop.py` | Faire avancer toutes les parties dans le temps | cœur |
| `serializer.py` | Convertir l'état d'une partie en JSON | serveur → navigateur |

Principe directeur, repris du document de portage : le serveur fait autorité.
Le navigateur n'envoie que des **intentions** ; le moteur décide si elles sont
valides.

Répartition des responsabilités de validation :

| Question | Où elle est tranchée |
| --- | --- |
| Le message est-il du JSON bien formé, avec les bons champs et des nombres finis ? | `deserializer` |
| Ce client a-t-il le droit d'agir sur cette partie ? | `game_manager` (`owner_token`) |
| Ce `client_action_id` a-t-il déjà été traité ? | `game_manager` |
| La position est-elle dans la zone du joueur ? L'énergie suffit-elle ? Le personnage existe-t-il ? | `Partie.valider_placement` (moteur) |

---

## 2. `game_manager.py` : gestionnaire de parties

### 2.1 Objets

**`SessionPartie`** : les métadonnées d'hébergement autour d'une `Partie`.

| Champ | Rôle |
| --- | --- |
| `partie_id` | Identifiant public, aléatoire (`uuid4().hex`) |
| `owner_token` | Secret du propriétaire (`secrets.token_urlsafe(32)`). Jamais sérialisé |
| `partie` | L'instance du moteur |
| `difficulte` | Nom du niveau, par exemple `"normal"` |
| `seq` | Compteur de snapshots émis, pour ordonner les états côté client |
| `connecte` | Un propriétaire est-il présent ? |
| `derniere_activite` | Horodatage monotone, base de la pause et de la purge |
| `verrou` | `RLock` propre à la partie (voir 2.4) |

**`GestionnaireParties`** : registre en mémoire de toutes les sessions.

```python
GestionnaireParties(
    ttl_abandon_secondes=300.0,  # purge après 5 min sans activité
    pause_sans_connexion_secondes=10.0,  # gel de la simulation sans propriétaire
    horloge=None,  # injectable pour les tests (défaut : time.monotonic)
)
```

**Exceptions** : `PartieInconnue` (aucune partie sous cet id) et
`AccesRefuse` (le jeton ne correspond pas). Le backend les traduit en erreurs
de protocole.

### 2.2 Cycle de vie d'une partie

| Méthode | Effet |
| --- | --- |
| `creer(difficulte, *, regles=None, seed=None)` | Crée une session et la renvoie, avec son `owner_token`. C'est le seul moment où le jeton est communiqué |
| `recommencer(partie_id, owner_token, *, seed=None)` | Remplace la `Partie`, en gardant le même id et le même jeton. Remet `seq` et l'historique d'actions à zéro, et tire une **nouvelle** graine par défaut |
| `detruire(partie_id)` | Supprime la session |
| `purger_abandonnees()` | Supprime les sessions inactives depuis plus de `ttl_abandon_secondes`. Renvoie leur nombre |
| `nombre_parties()` | Nombre de sessions actives |

### 2.3 Accès contrôlé

- `obtenir(partie_id)` renvoie la session sans vérifier de jeton. Il est
  réservé au code interne (la boucle de simulation).
- `autoriser(partie_id, owner_token)` vérifie le jeton avec
  `secrets.compare_digest`, résistant aux attaques par mesure du temps de
  comparaison.
- Toutes les méthodes qui agissent au nom d'un joueur (`poser`, `snapshot`,
  `recommencer`, `marquer_connecte`) exigent le jeton.

### 2.4 Verrou par session

La boucle de simulation et les handlers réseau tournent dans des threads
différents. Chaque `SessionPartie` possède donc un verrou propre, pris par
`avancer`, `poser`, `recommencer`, `snapshot` et `marquer_connecte`.

- Il est **par partie** : une partie qui avance ne bloque pas les autres.
- Le verrou du registre (`_verrou`) et celui de la session ne sont jamais
  imbriqués dans ce sens : on ne prend pas le verrou du registre en tenant
  celui d'une session.
- Il ne protège que ce qui passe par le gestionnaire. Un code qui lit la
  `Partie` directement (par exemple `serialiser_partie(session)` dans un
  callback) doit lui-même faire `with session.verrou:`.

### 2.5 Poser un personnage

```python
resultat = gm.poser(partie_id, owner_token, "Golem", x, y, client_action_id="a-42")
```

Étapes, dans une seule section critique :

1. contrôle du jeton, mise à jour de l'activité ;
2. si `client_action_id` a déjà été vu, **le résultat mémorisé est renvoyé
   sans rien rejouer** (idempotence : un message réseau reçu deux fois ne
   pose pas deux personnages) ;
3. sinon `Partie.poser_avec_resultat()` valide et applique ;
4. le résultat est mémorisé (les 64 derniers identifiants sont conservés).

Le retour est un `ResultatAction(acceptee, code, message, cout)`. Les codes de
refus viennent du moteur : `partie_terminee`, `personnage_inconnu`,
`position_invalide`, `energie_insuffisante`.

### 2.6 Simulation

| Méthode | Rôle |
| --- | --- |
| `doit_avancer(session)` | Vrai si la partie est `en_cours` **et** qu'un propriétaire est connecté, ou que la pause sans connexion (10 s par défaut) n'est pas écoulée |
| `avancer(partie_id, dt)` | Avance une partie si elle est éligible |
| `avancer_toutes(dt)` | Avance chaque partie éligible, sous le verrou de chacune |

Une partie terminée (victoire ou défaite) n'avance plus, mais reste
enregistrée jusqu'à `recommencer`, `detruire` ou la purge.

### 2.7 Snapshot

`snapshot(partie_id, owner_token)` renvoie l'état sérialisé et **incrémente
`seq`**. Il met aussi à jour `derniere_activite` (voir « Points d'attention »).

---

## 3. `game_loop.py` : boucle de simulation

`BoucleServeur` fait avancer périodiquement toutes les parties. Elle est
indépendante du transport : le backend lui fournit un callback pour émettre
les états.

```python
boucle = BoucleServeur(
    gm,
    intervalle=0.05,  # cadence visée : 20 ticks par seconde
    dt_max=0.05,  # plafond du pas de simulation
    sur_tick=None,  # callback(gestionnaire, dt) appelé après chaque tick
    horloge=None,  # injectable pour les tests
)
boucle.demarrer()  # thread daemon "aiematour-game-loop" (sans effet si déjà actif)
...
boucle.arreter()  # demande l'arrêt et attend la fin du thread
```

### 3.1 Un tick

1. `dt` = temps réellement écoulé depuis le tick précédent, mesuré avec une
   horloge **monotone** ;
2. `dt` est borné à `dt_max` : après une pause du serveur ou un ralentissement,
   la simulation ne « saute » pas de plusieurs secondes d'un coup ;
3. `gestionnaire.avancer_toutes(dt)` ;
4. `gestionnaire.purger_abandonnees()` ;
5. le callback `sur_tick(gestionnaire, dt)`, s'il existe ;
6. la boucle attend le reste de l'`intervalle`.

Conséquence : si le serveur est surchargé, le jeu ralentit au lieu de
s'emballer. La durée simulée est alors inférieure au temps réel.

### 3.2 Pour les tests

- `tick_une_fois(dt=None)` exécute un seul cycle sans thread, avec les mêmes
  bornes, et renvoie le `dt` appliqué.
- `ticks` compte les cycles exécutés ; `active` indique si le thread tourne.

### 3.3 Le callback `sur_tick`

Il s'exécute **dans le thread de la boucle**. C'est l'endroit prévu pour
émettre les états aux clients. Il doit rester rapide : tant qu'il s'exécute,
aucune partie n'avance. Il doit sérialiser sous `session.verrou`.

---

## 4. `serializer.py` : moteur → JSON

La frontière de sortie. Elle ne produit que des types JSON natifs (`dict`,
`list`, `str`, `int`, `float`, `bool`, `None`) ; aucun objet moteur n'est
exposé.

| Fonction | Rôle |
| --- | --- |
| `partie_vers_dict(partie, *, partie_id, seq, difficulte)` | Une `Partie` vers un dictionnaire |
| `serialiser_partie(session, seq=None)` | Une `SessionPartie` vers un dictionnaire |
| `partie_vers_json(...)` | Idem, directement en chaîne JSON |
| `session_vers_json(session, seq=None)` | Idem pour une session |

### 4.1 Format d'un état

```json
{
  "type": "etat_partie",
  "partie_id": "3f9c…",
  "seq": 128,
  "difficulte": "normal",
  "etat": "en_cours",
  "energie": 6.5,
  "energie_max": 10,
  "tours": [
    {"id": 0, "camp": "ennemi", "x": 90.0, "y": 110.0,
     "pv": 800, "pv_max": 800, "vivant": true, "rayon": 28}
  ],
  "soldats": [
    {"id": 4, "camp": "joueur", "nom": "Golem", "x": 120, "y": 450,
     "pv": 420.0, "pv_max": 420.0, "rayon": 16}
  ],
  "tirs": [
    {"depart": [90.0, 110.0], "arrivee": [120.0, 450.0],
     "duree": 0.12, "camp": "ennemi"}
  ]
}
```

- `etat` vaut `"en_cours"`, `"victoire"` ou `"defaite"`.
- `partie_id`, `seq` et `difficulte` n'apparaissent que si on les fournit.
- Les valeurs ci-dessus sont des exemples : les nombres réels dépendent du
  niveau.

### 4.2 Identifiants stables

`tours[].id` et `soldats[].id` sont les entiers attribués par le moteur :

- un soldat garde son `id` tant qu'il existe, même quand d'autres soldats
  meurent. Le client peut donc suivre une entité d'un état à l'autre
  (interpolation, barres de vie) ;
- un `id` n'est **jamais réutilisé** dans une partie ;
- les `id` n'ont de sens qu'à l'intérieur d'une partie ;
- les tirs n'ont pas d'id : ce sont des événements éphémères.

### 4.3 Garanties

- `NaN` et les valeurs infinies sont refusés (`ValueError`), ce qui garantit un
  JSON valide.
- `seq` doit être un entier positif ou nul.
- Le jeton propriétaire et la graine aléatoire ne sont **jamais** sérialisés.
  La graine permettrait de prévoir les apparitions du bot.

---

## 5. `deserializer.py` : JSON → actions

La frontière d'entrée. Elle transforme un message non fiable en action typée,
ou lève `MessageInvalide`.

| Fonction | Rôle |
| --- | --- |
| `action_depuis_json(texte)` | Décode une chaîne ou des octets JSON, puis valide |
| `action_depuis_dict(donnees)` | Valide un message déjà décodé |

### 5.1 Message accepté

```json
{
  "type": "poser_personnage",
  "personnage": "Golem",
  "x": 240,
  "y": 470,
  "client_action_id": "a-42",
  "partie_id": "3f9c…"
}
```

`client_action_id` et `partie_id` sont facultatifs. Le résultat est un
`ActionPoser(personnage, x, y, client_action_id, partie_id)` immuable, que l'on
transmet à `GestionnaireParties.poser`.

### 5.2 Ce qui est vérifié, et ce qui ne l'est pas

Vérifié (la **forme**) :

- le message est un objet JSON ; `type` est présent et connu ;
- les champs obligatoires sont présents, les champs inconnus sont refusés
  (ce qui exclut par exemple un `owner_token` glissé dans le message) ;
- `x` et `y` sont des nombres **finis** : les booléens, les chaînes, `NaN`,
  `Infinity` et `1e999` sont refusés ;
- chaînes non vides, de 32 caractères au plus pour `personnage` et de 64 pour
  les identifiants ;
- taille du message : 4096 octets au plus (comptés en octets, pas en
  caractères) ; une imbrication extrême que le décodeur ne supporte pas est
  refusée en `json_invalide`.

**Non** vérifié ici (les **règles**), c'est le rôle du moteur : zone de pose,
énergie, existence du personnage, état de la partie. Un message avec un
personnage inconnu ou une position hors terrain est donc accepté par le
deserializer, puis refusé par `valider_placement`. Cela évite de dupliquer les
règles à deux endroits.

### 5.3 Erreurs

`MessageInvalide` porte un `code` stable, un `message` lisible et, quand il y
en a un, le `champ` fautif. `vers_dict()` produit la réponse à renvoyer :

```json
{"type": "erreur", "code": "champ_invalide", "message": "x doit être un nombre.", "champ": "x"}
```

| Code | Cause |
| --- | --- |
| `json_invalide` | JSON mal formé, littéral `NaN` / `Infinity`, imbrication excessive |
| `message_trop_gros` | Plus de 4096 octets |
| `message_invalide` | Le message n'est pas un objet JSON |
| `champ_manquant` | Champ obligatoire absent |
| `champ_invalide` | Mauvais type, nombre non fini, longueur hors limites |
| `champ_inconnu` | Champ non prévu pour ce type de message |
| `type_inconnu` | Valeur de `type` non reconnue |

### 5.4 Authentification

Le deserializer n'authentifie personne. Le `owner_token` est **rattaché à la
connexion** (il est fourni une fois à la création de la partie, puis mémorisé
côté serveur pour cette connexion) et vérifié par
`GestionnaireParties.autoriser`. S'il est présent, le `partie_id` du message
sert de contrôle de cohérence : le backend le compare à celui de la connexion.

---

## 6. Reproductibilité : la graine

`Partie(regles, seed=...)` crée un générateur `random.Random` propre à la
partie et le donne à l'IA. Le générateur global du module `random` n'est ni
utilisé ni modifié, donc plusieurs parties simultanées sont indépendantes.

- Sans `seed`, une graine est tirée au hasard. Elle est lisible dans
  `partie.seed` et écrite dans les logs : une partie observée peut être
  rejouée.
- `creer(..., seed=...)` et `recommencer(..., seed=...)` la transmettent.
- Même graine, mêmes actions du joueur aux mêmes instants et mêmes `dt` :
  même partie.

---

## 7. Exemple d'assemblage

Squelette du futur backend, hors transport (pseudo-code simplifié) :

```python
gm = GestionnaireParties()


def emettre(gestionnaire, dt):
    # exécuté dans le thread de la boucle, après chaque tick
    for session in gestionnaire.sessions():  # n'existe pas encore, voir §8
        with session.verrou:
            etat = serialiser_partie(session, session.prochaine_seq())
        envoyer(session.partie_id, etat)


boucle = BoucleServeur(gm, sur_tick=emettre)
boucle.demarrer()


def sur_message(connexion, texte):
    try:
        action = action_depuis_json(texte)
        resultat = gm.poser(
            connexion.partie_id,
            connexion.owner_token,
            action.personnage,
            action.x,
            action.y,
            client_action_id=action.client_action_id,
        )
    except MessageInvalide as e:
        return e.vers_dict()
    except (PartieInconnue, AccesRefuse):
        return {"type": "erreur", "code": "acces_refuse"}
    return resultat_vers_dict(resultat)  # n'existe pas encore, voir §8
```

---

## 8. Points d'attention et limites actuelles

À traiter avant ou pendant l'écriture de `app.py` :

1. **Le niveau `"cheat"` est accessible.** `NIVEAUX` contient `"cheat"`, donc
   `creer("cheat")` est accepté. Le backend doit imposer une liste blanche de
   niveaux et ne jamais transmettre telle quelle une difficulté venue du
   client. Un niveau inconnu retombe silencieusement sur `"normal"`.
2. **`snapshot()` prolonge la vie des parties.** Il met à jour
   `derniere_activite`. Si la boucle émet les états avec lui, les parties
   abandonnées ne sont jamais purgées et la pause sans connexion ne se
   déclenche jamais. Il faudra une méthode d'émission interne, sans jeton et
   sans mise à jour d'activité.
3. **Pas d'accès à la liste des sessions.** Le callback `sur_tick` n'a aucun
   moyen public d'énumérer les sessions (`sessions()` du §7 n'existe pas).
4. **Pas de sérialisation du `ResultatAction`.** Le client ne peut pas encore
   recevoir l'accusé de réception d'une pose, ni la raison d'un refus
   (`resultat_vers_dict` du §7 n'existe pas).
5. **Seul `poser_personnage` est un message entrant.** La création de partie,
   le choix de la difficulté et `recommencer` devront être validés de la même
   manière, que ce soit en HTTP ou en Socket.IO.
6. **Stockage en mémoire.** Un redémarrage du serveur interrompt toutes les
   parties (acceptable pour la première version, voir le document de portage).
7. **Mode asynchrone de Flask-SocketIO non choisi.** `BoucleServeur` utilise un
   thread natif. Avec eventlet ou gevent, il faudra adapter son démarrage.

## 9. Tests associés

| Fichier | Couvre |
| --- | --- |
| `tests/test_game_manager.py` | Isolation, jetons, idempotence, pause, purge, verrou par session |
| `tests/test_game_loop.py` | Ticks, plafond de `dt`, callback, pause sans connexion |
| `tests/test_serializer.py` | Format, ids stables, absence du jeton, refus des valeurs non finies |
| `tests/test_deserializer.py` | Messages valides, chaque code d'erreur, entrées hostiles |
| `tests/test_ids_entites.py` | Ids stables et jamais réutilisés |
| `tests/test_graine.py` | Reproductibilité, indépendance des parties, graine non exposée |
