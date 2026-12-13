# Thread de simulation et boucle `asyncio`

- **Statut :** Conception (conclusion à confirmer à l'étape 3)
- **Domaine :** Protocole / serveur
- **Dernière vérification :** 2026-12-13
- **Documents associés :** `server/architecture.md` §7.1, `server/simulation_loop.md`, `protocol/implementation.md` §8

**Conclusion retenue (à confirmer à l'étape 3 de `development/roadmap.md`) :** garder `BoucleServeur` dans son thread à 20 Hz ; `sur_tick` ne fait que préparer un snapshot indépendant et le transmet à la boucle `asyncio` par `loop.call_soon_threadsafe` ; les envois WebSocket et le `seq` par connexion relèvent de la boucle réseau. Le callback reste court et n'attend jamais un client. Les sections suivantes expliquent le problème et justifient ce choix ; voir aussi `server/architecture.md` §7.1.

## 1. Le contexte dans AieMaTour

Le serveur aura deux travaux qui doivent avancer en parallèle :

1.  **La simulation du jeu** doit avancer régulièrement à 20 Hz (un pas
    toutes les 0,05 seconde).
2.  **Le réseau WebSocket** doit recevoir les messages des joueurs et
    leur envoyer les états des parties.

Dans le code actuel, `BoucleServeur` (`server/game_loop.py`) lance la
simulation dans un **thread Python dédié**. Après chaque pas, elle
appelle éventuellement `sur_tick(gestionnaire)`.

La future couche WebSocket, elle, fonctionnera avec **`asyncio`**. Une
boucle `asyncio` exécute les coroutines réseau et gère les connexions
WebSocket.

Ces deux mécanismes peuvent coexister, mais ils ne sont pas
interchangeables.

## 2. Un thread et une coroutine, ce n'est pas la même chose

### Le thread de simulation

Un thread est un fil d'exécution du programme. Ici, le thread créé par
`threading.Thread` exécute la méthode `_run()` de `BoucleServeur` :

``` text
Thread de simulation
    attend le prochain pas
        fait avancer les parties
        appelle sur_tick(gestionnaire)
    recommence à 20 Hz
```

Le callback `sur_tick` est appelé **directement et de façon synchrone**
dans ce thread. La simulation attend que ce callback ait terminé avant
de continuer.

### La boucle `asyncio`

`asyncio` utilise une boucle d'événements pour faire progresser les
coroutines lorsqu'elles peuvent avancer. Les opérations réseau, comme
l'envoi d'un message WebSocket, sont généralement asynchrones :

``` python
await websocket.send(message)
```

Le mot-clé `await` signifie que la coroutine peut céder la main pendant
l'attente de l'envoi, afin que la boucle `asyncio` puisse s'occuper
d'autres connexions.

Une connexion WebSocket et les tâches qui la manipulent appartiennent
normalement à la boucle `asyncio` qui les gère.

## 3. Pourquoi ne pas envoyer directement depuis `sur_tick` ?

Imaginons que le callback soit écrit ainsi :

``` python
async def sur_tick(gestionnaire):
    await websocket.send("nouvel état")
```

Or `BoucleServeur` l'appelle comme une fonction ordinaire :

``` python
self.sur_tick(self.gestionnaire)
```

Cela **n'exécute pas** le corps de la coroutine. L'appel produit un
objet coroutine, mais personne ne l'attend avec `await`. Le message
n'est donc pas envoyé et Python peut signaler qu'une coroutine n'a
jamais été attendue.

Autre tentative incorrecte :

``` python
def sur_tick(gestionnaire):
    asyncio.create_task(websocket.send("nouvel état"))
```

`asyncio.create_task()` doit être appelé depuis la boucle d'événements
qui va exécuter la tâche. Le callback est ici dans le thread de
simulation, pas dans le thread de la boucle réseau. Il n'y a pas
nécessairement de boucle `asyncio` active dans ce thread.

Enfin, appeler directement une méthode de WebSocket depuis le thread de
simulation n'est pas une solution : les objets et primitives `asyncio`
ne sont généralement pas conçus pour être utilisés librement depuis
plusieurs threads.

**Règle à retenir : le thread de simulation ne doit pas manipuler
directement les connexions WebSocket.**

## 4. Le dessin de l'architecture souhaitée

Le thread de simulation calcule le nouvel état. Il transmet ensuite une
information à la boucle réseau, qui se charge de l'envoi.

``` text
             THREAD DE SIMULATION
             (threading.Thread)
                     |
              tick à 20 Hz
                     |
              moteur avance
                     |
                 sur_tick
                     |
          prépare une notification
                     |
          passage thread -> asyncio
                     |
          -------------------------
                     |
             BOUCLE ASYNCIO
             (réseau WebSocket)
                     |
             récupère la notification
                     |
          envoie les messages aux clients
```

La frontière entre les deux doit être explicite et thread-safe : cela
signifie que le passage des informations est organisé pour éviter que
les deux threads modifient ou lisent simultanément des données partagées
de manière incohérente.

## 5. Comment transmettre une information à `asyncio` ?

Python fournit des mécanismes prévus pour communiquer entre threads.

### Solution simple : `loop.call_soon_threadsafe`

La boucle `asyncio` fournit une méthode spécialement prévue pour
demander, depuis un autre thread, l'exécution d'une fonction dans son
propre thread :

``` python
loop.call_soon_threadsafe(callback, donnees)
```

Par exemple, le callback de simulation peut demander à la boucle réseau
de traiter un snapshot :

``` python
def sur_tick(gestionnaire):
    snapshot = construire_snapshot(gestionnaire)
    loop.call_soon_threadsafe(diffuser_snapshot, snapshot)
```

Ici :

-   `sur_tick` s'exécute dans le thread de simulation ;
-   `construire_snapshot` prépare les données à transmettre ;
-   `call_soon_threadsafe` programme `diffuser_snapshot` dans la boucle
    `asyncio` ;
-   `diffuser_snapshot` s'exécute dans le thread réseau et peut
    créer/attendre les tâches d'envoi.

La fonction programmée peut être une fonction ordinaire qui crée une
tâche :

``` python
def diffuser_snapshot(snapshot):
    asyncio.create_task(diffuser_aux_clients(snapshot))
```

Cette dernière fonction est appelée dans la boucle `asyncio`, donc
`create_task` y est approprié.

### Variante : une file de messages

Si les notifications deviennent plus nombreuses ou si l'on veut mieux
séparer les responsabilités, on peut utiliser une file.

Une `asyncio.Queue` est destinée à être utilisée dans la boucle
`asyncio` ; elle n'est pas elle-même thread-safe. Depuis le thread de
simulation, il faut donc programmer son alimentation dans la boucle :

``` python
# Dans le thread de simulation :
loop.call_soon_threadsafe(file_reseau.put_nowait, snapshot)

# Dans une coroutine de la boucle réseau :
while True:
    snapshot = await file_reseau.get()
    await diffuser_aux_clients(snapshot)
```

La file découple le rythme de production des snapshots et celui de leur
envoi. Il faudra toutefois décider quoi faire si elle grossit : limiter
sa taille, remplacer les anciens snapshots par le plus récent, ou
conserver certains messages. Pour un état de jeu, envoyer un snapshot
récent peut être plus utile que transmettre une longue file d'états déjà
dépassés.

## 6. Attention aux données partagées

Le callback actuel reçoit le `GestionnaireParties` complet :

``` python
TickCallback = Callable[[GestionnaireParties], None]
```

Il ne faut pas transmettre cet objet mutable à la boucle réseau en
supposant qu'il restera inchangé pendant que celle-ci le lit.

Pourquoi ? Parce que le thread de simulation peut continuer à modifier
les parties pendant que le thread réseau construit ou envoie une
réponse. On risque alors de lire un état à moitié mis à jour ou
incohérent.

Une meilleure frontière consiste à préparer un **snapshot indépendant**
après le tick :

-   données simples (nombres, chaînes, booléens, listes et
    dictionnaires) ;
-   aucune référence vers les objets internes `Partie`, `Soldat` ou
    `GestionnaireParties` ;
-   données cohérentes correspondant à un tick précis ;
-   idéalement, un numéro de tick pour identifier l'état.

La création du snapshot doit elle-même respecter la synchronisation du
gestionnaire : elle ne doit pas parcourir des objets pendant qu'ils sont
modifiés sans protection adaptée. Il faudra définir précisément cette
protection avec les verrous déjà utilisés par le gestionnaire.

## 7. Répartition retenue pour AieMaTour

Pour la première version WebSocket, on garde les
responsabilités suivantes :

  -----------------------------------------------------------------------
  Élément                             Responsabilité
  ----------------------------------- -----------------------------------
  `BoucleServeur`                     Faire avancer les parties à 20 Hz
                                      dans son thread

  `sur_tick`                          Déclencher la préparation d'une
                                      notification après un tick

  Sérialiseur                         Construire un snapshot indépendant
                                      des objets du moteur

  `loop.call_soon_threadsafe`         Transférer la notification vers la
                                      boucle `asyncio`

  Gestionnaire réseau                 Diffuser les snapshots aux
                                      connexions WebSocket

  Boucle `asyncio`                    Gérer les connexions, réceptions et
                                      envois réseau
  -----------------------------------------------------------------------

Le callback doit rester **court** : il ne doit pas attendre que tous les
clients aient reçu leur message. Sinon, un client lent pourrait ralentir
la simulation à 20 Hz.

Il faudra également prévoir la gestion des erreurs et de l'arrêt : ne
plus programmer de notifications lorsque la boucle réseau est arrêtée,
fermer proprement les connexions et arrêter le thread de simulation.

## 8. Est-ce qu'il faut absolument conserver deux threads ?

Non. Il existe une autre architecture possible : faire tourner la
simulation elle-même comme une tâche `asyncio`. Cela évite le passage
entre thread et boucle réseau, mais impose de concevoir la simulation
pour ne jamais bloquer la boucle d'événements.

Pour le code actuel, `BoucleServeur` est déjà conçue autour d'un thread
et d'une horloge monotone. **on conserve ce
fonctionnement dans un premier temps**, puis d'utiliser
`loop.call_soon_threadsafe` pour transmettre les snapshots à la boucle
WebSocket.

Ce choix évite de réécrire la simulation en même temps que l'on
construit le réseau.

## À retenir

-   `sur_tick` est appelé dans le thread de simulation, pas dans la
    boucle `asyncio`.
-   Une fonction `async def` appelée directement ne s'exécute pas comme
    une fonction synchrone : elle renvoie une coroutine qui doit être
    attendue ou planifiée.
-   Les WebSockets et les tâches réseau doivent être manipulés depuis
    leur boucle `asyncio`.
-   `loop.call_soon_threadsafe` permet au thread de simulation de
    demander à la boucle réseau d'exécuter du travail.
-   Il vaut mieux transmettre un snapshot indépendant que partager les
    objets vivants du moteur.
-   Le callback ne doit pas attendre les envois réseau : la simulation
    doit garder sa cadence de 20 Hz.

**Image mentale :** le moteur écrit le nouvel état du jeu ; il dépose un
message dans la boîte aux lettres du réseau ; la boucle `asyncio` relève
cette boîte et s'occupe de parler aux joueurs. Le moteur n'a pas besoin
de connaître les WebSockets.
