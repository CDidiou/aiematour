# Gestionnaire de parties

- **Statut :** Référence
- **Domaine :** Serveur
- **Dernière vérification :** À vérifier (non relue depuis la migration)
- **Documents associés :** `server/architecture.md`, `server/simulation_loop.md`

## 1. Rôle du composant

`GestionnaireParties` est la couche d'hébergement située entre le moteur de jeu (`Partie`) et les composants qui pilotent une session : boucle de simulation, client local ou futur handler réseau.

Son rôle est de gérer le cycle de vie des parties indépendantes et de fournir un accès contrôlé à leur moteur. Il ne contient pas les règles de combat ou de placement : ces règles restent dans `Partie`, dans `server/moteur/rules.py`.

Le module est implémenté dans :

```text
src/aiematour/server/game_manager.py
```

Il ne dépend pas de Pygame ni d'un framework de transport web. Il importe le moteur, le type `Camp` et le sérialiseur de snapshots.

> **Périmètre actuel :** registre en mémoire de parties indépendantes, solo (un humain au camp A contre l'IA) ou duel (`creer_duel()` : deux humains, camps A et B, sans IA). Il ne gère ni salons (`server/lobby_manager.md`) ni sockets (`server/architecture.md` §13).

### Ajouts pour le duel réseau

- `ParticipantPartie` : jeton, camp et présence propres à chaque humain ; la partie est suspendue dès qu'un participant est absent.
- `programmer_poser(partie_id, token, ...)` est la seule voie de commande des joueurs. Elle met la pose en file et renvoie un accusé `ReponseAction` (`en_attente`, `applied_tick`, `rejouee`, `conflit`, `resultat`). L'accusé ne dit rien de l'issue métier : la pose est jugée et appliquée au début du tick suivant (`appliquer_actions`), et son résultat est livré par `SessionPartie.retirer_poses_executees()` sous forme de `PoseExecutee` (`joueur_id`, `client_action_id`, `resultat`, `applied_tick`). Rejouer un même `(joueur_id, action_id)` avec la même action renvoie le résultat d'origine ; une action encore en file n'est pas dupliquée ; l'utiliser pour une action différente lève un conflit. Une pose reçue pendant une suspension est refusée (`partie_suspendue`) sans être mémorisée, pour pouvoir être renvoyée après la reprise.
- `reconnecter(partie_id, token, seq=...)` marque le participant présent et construit son snapshot dans la même section critique, après application d'une éventuelle expiration.
- `abandonner(partie_id, token)` : idempotent ; `raison_fin = "abandon"`, l'adversaire gagne (l'IA en solo).
- Passé le délai de reconnexion, l'absent perd par abandon au prochain tick.

## 2. Responsabilités

Le gestionnaire regroupe les responsabilités suivantes :

- créer et enregistrer une nouvelle partie ;
- attribuer un identifiant de partie et un jeton propriétaire ;
- retrouver une session et vérifier les droits d'accès ;
- détruire ou recommencer une partie ;
- suivre la connexion et l'activité du propriétaire ;
- appliquer immédiatement une action de pose ;
- programmer une action pour le prochain tick ;
- faire avancer une partie ou l'ensemble des parties ;
- produire un snapshot destiné à un camp ;
- supprimer les parties devenues inactives.

Il fournit ainsi une API d'hébergement autour du moteur sans rendre celui-ci dépendant des connexions réseau.

## 3. Vue d'ensemble

```text
                   Client / Handler
                          |
              partie_id + owner_token
                          |
                          v
                 GestionnaireParties
                          |
                    SessionPartie
            +-------------+-------------+
            |             |             |
         sécurité      activité      synchronisation
            |             |             |
            +-------------+-------------+
                          |
               +----------+----------+
               |                     |
          Actions joueur        Simulation
               |                     |
        poser / programmer     avancer / tick
               |                     |
               +----------+----------+
                          |
                       Partie
                 server/moteur/rules.py
                          |
                 règles et état du jeu

      Snapshot : SessionPartie -> serialiser_snapshot()
      Tick global : BoucleServeur -> avancer_toutes()
```

Le gestionnaire conserve les sessions dans un dictionnaire en mémoire, indexé par `partie_id`. Chaque session enveloppe une instance indépendante du moteur.

## 4. Les structures de données

### 4.1. `ActionPose`

`ActionPose` est une dataclass immuable (`frozen=True`) qui représente une intention de placement en attente.

| Champ | Type | Rôle |
|---|---|---|
| `nom` | `str` | Nom du personnage à déployer. |
| `x` | `float` | Coordonnée horizontale demandée. |
| `y` | `float` | Coordonnée verticale demandée. |
| `client_action_id` | `str \| None` | Identifiant facultatif fourni par le client pour éviter les doublons. |

Cette structure ne valide pas elle-même le placement et ne crée pas de soldat. Elle transporte une intention jusqu'au prochain tick.

Le commentaire du code envisage d'autres actions à terme, comme abandonner ou changer de contrôleur. Elles ne sont pas représentées par `ActionPose` dans l'implémentation actuelle.

### 4.2. `SessionPartie`

`SessionPartie` regroupe l'instance du moteur et les métadonnées nécessaires à son hébergement.

| Champ | Rôle |
|---|---|
| `partie_id` | Identifiant unique de la session, généré sous forme d'UUID hexadécimal. |
| `owner_token` | Jeton secret autorisant les opérations du propriétaire. |
| `partie` | Instance du moteur `Partie`. |
| `difficulte` | Nom du profil associé à la session. |
| `camp` | Camp associé au propriétaire ; `Camp.A` par défaut. |
| `connecte` | Indique si le propriétaire est considéré connecté ; vrai par défaut. |
| `cheat_mode` | Partie « triche » : autorise les commandes privilégiées (pause) et rend la session non classée. Fixé à la création, faux par défaut. |
| `cree_a` | Instant monotone de création. |
| `derniere_activite` | Instant monotone de la dernière activité. |
| `_actions_vues` | Résultats des actions identifiées déjà traitées. |
| `_actions_ordre` | Ordre de mémorisation permettant de borner l'historique. |
| `en_pause` | Indique une pause explicite de la session. |
| `verrou` | Verrou réentrant propre à cette session. |
| `tick` | Compteur de pas de simulation de cette partie. |
| `file_actions` | File FIFO des actions de pose à appliquer. |
| `_actions_en_attente` | Ensemble des identifiants déjà présents dans la file. |

Les champs précédés d'un soulignement sont des détails internes de gestion.

### 4.3. Méthodes de `SessionPartie`

- `toucher(maintenant=None)` actualise `derniere_activite`, avec l'horloge monotone si aucun instant n'est fourni.
- `memoriser_action(client_action_id, resultat, limite=64)` conserve le résultat d'une action et retire les plus anciennes entrées lorsque la limite est dépassée.
- `action_connue(client_action_id)` renvoie le résultat mémorisé ou `None`.

L'historique d'idempotence est donc borné à 64 actions par défaut. Il ne s'agit pas d'un journal persistant.

### 4.4. Exceptions

Trois exceptions spécialisées sont définies :

- `PartieInconnue` : aucun enregistrement ne correspond à l'identifiant demandé ;
- `AccesRefuse` : le jeton fourni ne correspond pas au jeton propriétaire de la partie ;
- `PrivilegeRefuse` : la commande est privilégiée et la partie n'est pas en mode triche.

Elles permettent à la couche appelante de distinguer une session absente, un refus d'authentification et un refus de privilège.

## 5. Création et identification d'une partie

### 5.1. Identifiant et jeton

Deux valeurs distinctes sont créées :

- `_nouveau_id()` utilise `uuid.uuid4().hex` pour produire `partie_id` ;
- `_nouveau_token()` utilise `secrets.token_urlsafe(32)` pour produire `owner_token`.

L'identifiant permet de retrouver la session. Le jeton est le secret nécessaire pour agir sur cette session. Le jeton ne doit pas être transmis dans un état de jeu ou un snapshot public.

La comparaison du jeton utilise `secrets.compare_digest`, plutôt qu'une comparaison ordinaire de chaînes.

### 5.2. `creer()`

Signature :

```python
creer(
    difficulte: str = "normal",
    *,
    regles: Regles | None = None,
    seed: int | None = None,
    cheat_mode: bool | None = None,
) -> SessionPartie
```

Le fonctionnement est le suivant :

1. si `regles` n'est pas fourni, le profil est recherché dans `NIVEAUX` ; le profil normal est utilisé comme valeur de repli ;
2. l'horloge configurée fournit l'instant de création ;
3. une instance de `Partie` est construite avec les règles et la graine éventuelle ;
4. un nouvel identifiant et un nouveau jeton sont générés ;
5. une `SessionPartie` est créée avec le camp propriétaire `Camp.A`, connectée et non en pause ;
6. la session est ajoutée au registre `_parties` sous le verrou du gestionnaire ;
7. la session est renvoyée à l'appelant.

Le paramètre `regles` permet notamment au client desktop de fournir un profil particulier, comme le mode triche, sans contourner le gestionnaire.

Le paramètre `cheat_mode` fixe l'autorisation des commandes privilégiées. Sans valeur explicite (`None`), il vaut vrai uniquement si `regles` est `REGLES_CHEAT` : une partie aux règles de triche est toujours une partie de triche. Une valeur explicite l'emporte. Il est décidé par le créateur de la partie (le processus local en solo, le serveur en réseau), jamais par un client distant, et ne change plus ensuite (`recommencer()` le conserve).

Le paramètre `seed` rend les choix aléatoires du moteur et du bot reproductibles. En l'absence de graine fournie, le moteur crée sa propre graine.

Le champ `difficulte` est conservé si le nom appartient à `NIVEAUX`. Sinon, le code applique une étiquette `"cheat"` ou `"normal"` selon les règles passées. Cette étiquette est une métadonnée de session ; les règles effectives sont celles de l'objet `Regles` fourni au moteur.

### 5.3. `detruire()`

`detruire(partie_id)` retire l'identifiant du dictionnaire `_parties`, sous le verrou global.

La méthode ne lève pas `PartieInconnue` si l'identifiant n'existe pas : le `pop(..., None)` rend la suppression idempotente.

## 6. Accès et autorisation

### 6.1. `obtenir()`

`obtenir(partie_id)` recherche la session sous le verrou du gestionnaire. Si aucune session n'est trouvée, la méthode lève `PartieInconnue`.

Elle renvoie la `SessionPartie`, sans vérifier le jeton propriétaire. C'est donc une primitive d'accès interne à utiliser avec discernement par les couches qui ont déjà établi leur autorisation.

### 6.2. `autoriser()` et `_exiger()`

`autoriser(partie_id, owner_token)` délègue à `_exiger()`.

`_exiger()` :

1. retrouve la session avec `obtenir()` ;
2. compare le jeton reçu à `session.owner_token` avec `secrets.compare_digest` ;
3. lève `AccesRefuse` si les valeurs ne correspondent pas ;
4. renvoie la session autorisée dans le cas contraire.

Les opérations sensibles du gestionnaire s'appuient sur cette vérification.

### 6.3. `nombre_parties()`

Retourne le nombre de sessions enregistrées. La lecture du dictionnaire est protégée par le verrou global.

## 7. Cycle de vie d'une session

### 7.1. Recommencer : `recommencer()`

Signature :

```python
recommencer(
    partie_id: str,
    owner_token: str,
    *,
    seed: int | None = None,
) -> SessionPartie
```

Cette opération remplace l'objet moteur par une nouvelle instance, mais conserve l'identité de la session et son jeton propriétaire.

Sous le verrou de la session, elle :

1. construit un nouveau `Partie` avec les mêmes règles que le moteur précédent ;
2. remet `tick` à zéro ;
3. vide `file_actions` ;
4. vide `_actions_en_attente` ;
5. efface `_actions_vues` et `_actions_ordre` ;
6. actualise l'activité ;
7. marque le propriétaire comme connecté.

Sans graine explicite, une nouvelle graine est utilisée. Le redémarrage ne reproduit donc pas systématiquement la même partie.

La difficulté et les règles de session sont conservées. L'état du moteur, les actions en attente, le compteur de tick et l'historique d'idempotence sont réinitialisés.

### 7.2. Connexion : `marquer_connecte()`

`marquer_connecte(partie_id, owner_token, connecte=True)` vérifie le jeton, puis modifie le booléen `session.connecte` sous le verrou de la session et actualise l'activité.

Cette méthode suit l'état de connexion du propriétaire de la session. Elle ne gère pas plusieurs joueurs ou plusieurs connexions attachés à une même partie.

### 7.3. Pause explicite : `definir_pause()`

`definir_pause(partie_id, owner_token, pause_value)` est une commande de triche. Elle vérifie d'abord l'accès (`AccesRefuse`), puis le privilège (`PrivilegeRefuse` si `session.cheat_mode` est faux), affecte `session.en_pause` et actualise l'activité sous le verrou de session. Le privilège est revérifié à chaque appel : le client ne décide jamais seul.

Elle ne renvoie pas de résultat métier. Cette pause volontaire est distincte de la suspension automatique après déconnexion (§9.1 et §11.2).

## 8. Traitement des actions joueur

Le gestionnaire propose deux modes de traitement d'une pose : immédiat et programmé.

### 8.1. Pose immédiate : `poser()`

Signature :

```python
poser(
    partie_id: str,
    owner_token: str,
    nom: str,
    x: float,
    y: float,
    *,
    client_action_id: str | None = None,
) -> ResultatAction
```

La méthode :

1. retrouve la session et vérifie le jeton propriétaire ;
2. prend le verrou de la session ;
3. actualise l'activité ;
4. si `client_action_id` est fourni et déjà connu, renvoie le résultat mémorisé ;
5. appelle `session.partie.poser_avec_resultat(session.camp, nom, x, y)` ;
6. mémorise le résultat si un identifiant client a été fourni ;
7. renvoie le `ResultatAction`.

La validation métier n'est pas dupliquée ici : elle est déléguée à `Partie.poser_avec_resultat()`.

### 8.2. Idempotence des actions

Le champ facultatif `client_action_id` permet au client de renvoyer une action sans provoquer une deuxième pose lorsque le premier résultat a été perdu ou retardé.

Le test de l'identifiant, l'application de l'action et la mémorisation du résultat ont lieu dans la même section protégée par le verrou de session. Deux appels concurrents portant le même identifiant ne peuvent donc pas appliquer deux fois la pose.

L'idempotence dépend de la présence de `client_action_id`. Sans identifiant, le gestionnaire ne peut pas reconnaître deux requêtes comme étant la même action.

L'historique étant limité à 64 résultats par défaut, un identifiant ancien peut sortir de la mémoire. Cette garantie est donc une idempotence à fenêtre bornée, pas une déduplication permanente.

### 8.3. Programmer une pose : `programmer_poser()`

Signature :

```python
programmer_poser(
    partie_id: str,
    owner_token: str,
    nom: str,
    x: float,
    y: float,
    *,
    client_action_id: str | None = None,
) -> int
```

Cette méthode ne modifie pas immédiatement le moteur. Elle ajoute une instance d'`ActionPose` à la file FIFO de la session et renvoie le tick prévu, `session.tick + 1`.

Si un `client_action_id` est fourni :

- une action déjà exécutée et connue n'est pas ajoutée ;
- une action portant déjà cet identifiant dans la file n'est pas ajoutée une deuxième fois ;
- dans ces deux cas, la méthode renvoie le prochain tick prévu.

Sinon, l'identifiant est inscrit dans `_actions_en_attente`, puis l'action est ajoutée à `file_actions`.

Le retour est un numéro de tick prévu ; il ne signifie pas que le placement sera accepté par les règles du jeu.

### 8.4. Appliquer la file : `appliquer_actions()`

`appliquer_actions(session)` vide la file dans l'ordre FIFO.

Pour chaque action :

1. elle est retirée de la file ;
2. si elle possède un identifiant client, celui-ci est retiré de `_actions_en_attente` ;
3. si le résultat de cet identifiant est déjà mémorisé, l'action est ignorée ;
4. sinon, le moteur reçoit `poser_avec_resultat()` avec le camp de la session ;
5. le résultat est mémorisé lorsque l'identifiant client est présent.

Les actions sont donc validées au moment de leur exécution, et non au moment de leur mise en file. Entre la programmation et l'application, l'énergie ou l'état de la partie peuvent avoir changé.

La méthode est appelée au début de l'avancement d'une partie éligible.

## 9. Conditions d'avancement

### 9.1. `doit_avancer()`

La simulation progresse si les trois conditions suivantes sont satisfaites :

1. la session n'est pas en pause (`en_pause` est faux) ;
2. la partie moteur est toujours dans l'état `"en_cours"` ;
3. le propriétaire est connecté, ou le délai de tolérance après déconnexion n'est pas écoulé.

Si le propriétaire est connecté, la méthode renvoie vrai.

Sinon, le temps écoulé depuis `derniere_activite` est calculé avec l'horloge configurée. L'avancement continue tant que ce temps est strictement inférieur à `pause_sans_connexion_secondes`.

La valeur par défaut du délai est de **10 secondes**.

### 9.2. `avancer()`

`avancer(partie_id)` :

1. retrouve la session ;
2. prend son verrou ;
3. appelle `doit_avancer()` ;
4. si la session est éligible, applique les actions en attente ;
5. appelle `session.partie.avancer()` pour un pas du moteur ;
6. incrémente le compteur `session.tick` de 1 ;
7. renvoie la session.

Si la partie est en pause, terminée ou au-delà du délai de tolérance de déconnexion, le moteur n'avance pas et le compteur de tick ne progresse pas.

Le compteur `tick` est donc propre à la session et représente les pas effectivement exécutés par le gestionnaire.

### 9.3. `avancer_toutes()`

Cette méthode prend brièvement le verrou global pour copier la liste des identifiants de parties, puis appelle `avancer()` pour chaque identifiant.

Le verrou global n'est pas conservé pendant toute la simulation de toutes les parties. Chaque partie est avancée sous son propre verrou de session. Cela permet aux opérations sur une session de ne pas bloquer inutilement les opérations sur les autres.

## 10. Snapshots et sérialisation

### 10.1. `snapshot()`

Signature actuelle :

```python
snapshot(
    partie_id: str,
    owner_token: str,
    *,
    seq: int,
    pour_camp: Camp | None = None,
) -> dict[str, Any]
```

La méthode :

1. vérifie le jeton propriétaire ;
2. prend le verrou de la session ;
3. actualise l'activité ;
4. appelle `serialiser_snapshot()` avec la session, `seq`, le camp destinataire et le type de message ;
5. renvoie le dictionnaire produit.

Le paramètre `seq` est obligatoire dans la signature actuelle. Il est fourni par la couche de connexion qui prépare l'émission réseau. Le gestionnaire de parties ne possède pas de compteur `seq`.

Le `tick`, en revanche, provient de la session. La distinction est importante :

| Valeur | Portée | Source |
|---|---|---|
| `tick` | Partie | `SessionPartie.tick` |
| `seq` | Connexion destinataire | Gestionnaire de connexions / couche d'émission |

### 10.2. Camp destinataire

`pour_camp` permet de demander un snapshot du point de vue d'un camp donné. S'il vaut `None`, le sérialiseur applique son comportement par défaut.

Le détail du contenu public et la validation de l'enveloppe V1.0 relèvent de `server/serializer.py`, pas du gestionnaire de parties.

### 10.3. Protection des informations privées

Le gestionnaire ne construit pas lui-même le dictionnaire public. Il délègue au sérialiseur spécialisé. Le jeton `owner_token` est une donnée privée de session et ne doit pas être diffusé dans le snapshot.

## 11. Nettoyage des parties abandonnées

### 11.1. `purger_abandonnees()`

La méthode parcourt le registre sous le verrou global et sélectionne les sessions dont l'inactivité atteint ou dépasse `ttl_abandon_secondes`.

Les sessions sélectionnées sont retirées du dictionnaire. La méthode renvoie le nombre de parties supprimées.

La valeur par défaut du TTL est de **300 secondes**.

La purge se base sur `derniere_activite`, qui est actualisée par les opérations du gestionnaire telles que pose, snapshot, connexion/déconnexion, pause, redémarrage et programmation d'action.

### 11.2. Pause et purge : deux mécanismes distincts

Il faut distinguer :

- **pause après déconnexion** : après 10 secondes sans connexion, la simulation cesse d'avancer ;
- **purge après inactivité** : après 300 secondes sans activité, la session est supprimée du registre.

Une partie peut donc rester enregistrée après que sa simulation a été mise en pause.

## 12. Synchronisation et concurrence

### 12.1. Verrou global

`GestionnaireParties._verrou` protège le dictionnaire `_parties` :

- insertion lors de `creer()` ;
- recherche dans `obtenir()` ;
- retrait dans `detruire()` ;
- comptage dans `nombre_parties()` ;
- copie des identifiants dans `avancer_toutes()` ;
- parcours et retrait dans `purger_abandonnees()`.

Il ne doit pas servir à sérialiser toutes les opérations de simulation de toutes les parties.

### 12.2. Verrou de session

Chaque `SessionPartie` possède son propre `threading.RLock`.

Il protège les accès concurrents aux données de la session et au moteur :

- pose immédiate ;
- programmation et application des actions ;
- avancement du moteur ;
- redémarrage ;
- modification de l'état de connexion ou de pause ;
- construction du snapshot.

Le verrou est réentrant pour permettre les appels imbriqués dans une même section protégée.

### 12.3. Ordre de verrouillage

Le commentaire du code fixe la règle suivante : prendre le verrou du gestionnaire avant celui d'une session, ou prendre un seul de ces verrous ; ne pas prendre le verrou global depuis une section qui détient déjà un verrou de session.

Cette règle évite les cycles d'attente entre threads.

### 12.4. Isolation entre parties

Chaque session possède son verrou. Une opération bloquée sur la partie A ne doit pas empêcher l'avancement de la partie B.

Les tests vérifient également que :

- l'avancement attend la fin d'une opération déjà engagée sur la même session ;
- les poses et les ticks concurrents préservent la cohérence de l'énergie ;
- plusieurs requêtes concurrentes avec le même `client_action_id` ne créent qu'un seul personnage.

## 13. Horloge injectable et testabilité

Le constructeur accepte `horloge`, une fonction sans argument qui renvoie un temps numérique. Si elle n'est pas fournie, `time.monotonic` est utilisée.

Cette injection rend les tests temporels déterministes. Ils peuvent faire avancer artificiellement le temps pour vérifier :

- la tolérance de simulation après déconnexion ;
- la purge après expiration ;
- l'actualisation de l'activité.

Le gestionnaire utilise une horloge monotone plutôt que l'heure civile, car les durées d'inactivité ne doivent pas dépendre d'un changement d'heure système.

## 14. Interface avec les autres composants

### 14.1. Avec le moteur

Le gestionnaire crée et conserve les instances de `Partie`. Il délègue au moteur :

- la validation et l'application des poses ;
- l'évolution de la simulation ;
- la détermination de l'état de jeu.

Le gestionnaire s'occupe du cycle de vie de la session et de la synchronisation autour de ces appels.

### 14.2. Avec `BoucleServeur`

`BoucleServeur` appelle `GestionnaireParties.avancer_toutes()` à chaque tick global. Elle appelle aussi la purge des parties abandonnées.

Le gestionnaire ne possède pas sa propre horloge de boucle : il reçoit des appels d'avancement de la boucle qui l'héberge.

### 14.3. Avec le gestionnaire de connexions

Le gestionnaire de parties ne gère pas les sockets et ne possède pas le compteur réseau `seq`.

La couche de connexion attribue un `seq` pour chaque message sortant. Cette valeur est ensuite fournie à `snapshot()`.

Le gestionnaire suit la présence de chaque participant (`marquer_connecte`, `reconnecter`). L'association entre connexions, joueurs, camps et parties est tenue par `ServeurWebSocket` (`PartieReseau`).

### 14.4. Avec le protocole

Le gestionnaire reçoit des paramètres métier typés et retourne un `ResultatAction` ou un snapshot. Il ne décode pas directement le JSON entrant.

La désérialisation des messages et leur adaptation en actions sont des responsabilités de `server/deserializer.py`. La construction de l'enveloppe réseau est confiée au sérialiseur.

## 15. Limites de l'implémentation actuelle

Les points suivants découlent du code fourni :

- **Registre en mémoire** : les sessions ne sont pas persistées ; un arrêt du processus détruit le registre et ses parties.
- **Jetons internes** : `owner_token` est celui du premier participant ; les jetons de chaque participant ne sortent jamais du serveur.
- **Présence par participant** : le gestionnaire ignore les sockets ; la couche réseau (`ServeurWebSocket`) relie connexions, joueurs et participants.
- **Actions limitées** : `ActionPose` et les méthodes de file ne couvrent que le placement de personnage.
- **Idempotence bornée** : seuls les 64 derniers résultats sont conservés par défaut.
- **Pas de salon** : l'attente, le statut prêt et le choix des camps relèvent de `GestionnaireSalons`.
- **Pas de transport réseau** : aucune connexion WebSocket n'est créée ou envoyée par ce module.
- **Pause administrative simple** : `definir_pause()` modifie un booléen et ne renvoie pas de résultat métier.
- **Purge fondée sur l'activité** : le TTL ne constitue pas une persistance ou une stratégie de récupération après crash.

Ces limites ne remettent pas en cause le rôle du gestionnaire comme couche d'hébergement du moteur ; elles délimitent le périmètre de la version actuelle.

## 16. Tests associés

Les tests présents dans `tests/server/games/test_game_manager.py` couvrent notamment :

| Domaine | Comportement vérifié |
|---|---|
| Création | Création d'une session et attribution des identifiants/jetons. |
| Accès | Récupération d'une partie, refus d'un jeton invalide et exception pour une partie inconnue. |
| Snapshot | Structure de l'état, progression du `seq` fourni dans les tests historiques et absence du jeton dans l'état. |
| Idempotence | Un même `client_action_id` immédiat ne pose pas plusieurs personnages. |
| Déconnexion | La simulation s'arrête après le délai de tolérance si le propriétaire reste déconnecté. |
| Avancement | Une session connectée progresse normalement. |
| Purge | Les sessions dépassant le TTL sont supprimées. |
| Redémarrage | L'identifiant et le jeton sont conservés ; l'état moteur est réinitialisé. |
| Verrous | Chaque session a son verrou ; une partie n'empêche pas une autre d'avancer. |
| Concurrence | Les opérations concurrentes sur une même session restent cohérentes. |
| File d'actions | Une pose programmée n'est appliquée qu'au début du tick suivant. |
| Ordre FIFO | Plusieurs actions sont appliquées dans leur ordre d'arrivée. |
| Compteur `tick` | Chaque partie possède son propre compteur. |
| Réinitialisation | Le redémarrage vide la file et remet le tick à zéro. |

`tests/server/games/test_game_loop.py` complète ces vérifications sur l'appel périodique du gestionnaire. `tests/server/network/test_connection_manager.py` couvre le compteur `seq` et le cycle d'état des connexions, qui sont des responsabilités distinctes.

### Signature de `snapshot`

`GestionnaireParties.snapshot(partie_id, owner_token, *, seq, ...)` exige le paramètre `seq`, fourni par l'appelant ; les tests l'utilisent ainsi (`seq=1`, `seq=2`...).

## 17. Évolutions possibles

Les pistes ci-dessous sont des évolutions, pas des fonctionnalités présentes :

1. **Étendre le modèle de session** pour gérer plusieurs joueurs et leurs jetons, sans confondre propriétaire de session et joueur.
2. **Ajouter un gestionnaire de salons** distinct du gestionnaire de parties : un salon organise les participants ; une partie contient la simulation.
3. **Généraliser les actions** au-delà de `ActionPose`, tout en gardant une validation métier unique dans le moteur.
4. **Définir une politique d'idempotence réseau** et une durée de rétention des identifiants adaptée aux retries du protocole.
5. **Prévoir une persistance** si les parties doivent survivre à un redémarrage du serveur.
6. **Formaliser les transitions de présence** en lien avec `GestionnaireConnexions`, les déconnexions et les reconnexions.
7. **Ajouter des tests d'intégration** entre le transport, le protocole, le gestionnaire de parties et le moteur.

Le principe à préserver est que `GestionnaireParties` orchestre et sécurise l'accès aux sessions, tandis que `Partie` demeure l'autorité sur les règles et l'état de jeu.
