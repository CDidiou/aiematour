# Boucle de simulation

- **Statut :** Référence
- **Domaine :** Serveur
- **Dernière vérification :** À vérifier (non relue depuis la migration)
- **Documents associés :** `server/game_manager.md`, `protocol/websocket_asyncio.md`

## 1. Objectif

La boucle de simulation transforme le temps réel en une succession de pas de simulation de durée constante. Elle orchestre l'avancement des parties sans intégrer elle-même les règles du jeu.

Cette séparation permet d'utiliser le même moteur dans plusieurs contextes :

- le client desktop, qui doit aussi traiter les événements Pygame et dessiner l'écran ;
- le serveur, qui fait progresser plusieurs parties hébergées et peut déclencher l'envoi de leurs états aux clients.

Le moteur ne mesure pas le temps réel. Il avance d'un pas lorsqu'on lui demande de le faire. La responsabilité de déterminer quand appeler ce pas appartient à la boucle appelante.

## 2. Principes

La boucle repose sur les principes suivants :

1. **Pas fixe** : la simulation avance à 20 pas par seconde.
2. **Temps indépendant du moteur** : `Partie.avancer()` ne lit pas l'horloge et ne reçoit pas de durée.
3. **Accumulation** : les fractions de pas non encore exécutables sont conservées pour l'itération suivante.
4. **Rattrapage borné** : après un blocage, la boucle ne tente pas de simuler tout le temps perdu.
5. **Isolation des parties** : chaque partie conserve son propre état et son compteur `tick`.
6. **Séparation transport / simulation** : la boucle serveur ne dépend pas du protocole réseau ; un callback permet à une couche supérieure de réagir après un tick.

## 3. Pas de simulation

Les constantes temporelles sont définies dans `src/aiematour/commun/timing.py` :

| Constante | Valeur | Signification |
|---|---:|---|
| `FREQUENCE_SIMULATION` | 20 | Nombre de pas par seconde |
| `DT` | 0,05 s | Durée logique d'un pas |
| `MAX_RATTRAPAGE` | 0,25 s | Durée maximale ajoutée à l'accumulateur lors d'un appel |

Un pas correspond donc à 50 millisecondes de temps de simulation.

Les temporisations du moteur — régénération, déplacements, recharges et autres délais — sont exprimées en secondes de simulation. Elles évoluent selon le nombre de pas exécutés, et non selon le temps mural directement observé par le moteur.

### Pourquoi un pas fixe ?

Un pas fixe évite que la vitesse du jeu dépende du nombre d'images affichées ou de la puissance de la machine. À règles, graine aléatoire et ordre d'actions identiques, le moteur peut reproduire la même évolution.

La fréquence de rendu peut être différente de la fréquence de simulation : dessiner davantage d'images ne doit pas accélérer les règles.

## 4. Accumulateur de temps

### 4.1. Rôle de `AccumulateurDePas`

`AccumulateurDePas` reçoit une durée réelle écoulée et calcule le nombre entier de pas devenus dus.

Son état principal est :

- `dt` : durée d'un pas, égale à `DT` par défaut ;
- `max_rattrapage` : plafond de temps ajouté lors d'un appel ;
- `reste` : fraction de temps accumulée qui n'a pas encore formé un pas complet.

La méthode `pas_dus(ecoule)` :

1. ignore une durée négative en la ramenant à zéro ;
2. ajoute la durée écoulée au reliquat ;
3. plafonne le total à `max_rattrapage` ;
4. calcule le nombre entier de pas disponibles ;
5. retire la durée correspondant à ces pas ;
6. conserve le reliquat inférieur à un pas.

Une petite constante `epsilon` compense les erreurs d'arrondi des nombres flottants. Elle évite notamment qu'une accumulation théoriquement égale à une seconde ne manque un pas à cause de représentations binaires approximatives.

`remettre_a_zero()` efface le reliquat.

### 4.2. Exemple

Avec `DT = 0,05 s` :

| Temps ajouté | Pas dus | Reliquat après calcul |
|---:|---:|---:|
| 0,02 s | 0 | 0,02 s |
| 0,02 s | 0 | 0,04 s |
| 0,02 s | 1 | 0,01 s |
| 0,09 s | 2 | 0,00 s |

Les valeurs illustrent le principe d'accumulation ; les pas sont toujours entiers.

### 4.3. Limitation du rattrapage

Le plafond `MAX_RATTRAPAGE = 0,25 s` correspond à cinq pas à 20 Hz. Si la boucle reprend après une longue pause, elle ne transforme pas plusieurs secondes de retard en une longue rafale de simulation.

Le jeu peut donc ralentir temporairement par rapport au temps réel, plutôt que de monopoliser le processus pour rattraper tout le retard. Ce choix protège la réactivité de l'application et évite les rattrapages excessifs après une mise en veille ou un blocage.

## 5. Cycle d'un pas moteur

La boucle appelle le gestionnaire de parties ; celui-ci décide quelles sessions peuvent avancer et délègue le pas à leur moteur `Partie`.

Pour une session éligible, `GestionnaireParties.avancer()` exécute, sous le verrou de la session :

1. l'application des actions préalablement placées dans `file_actions` ;
2. l'appel à `session.partie.avancer()` ;
3. l'incrément de `session.tick`.

Le compteur `tick` est propre à chaque session. Il ne faut pas le confondre avec `seq`, qui est un compteur de séquence des messages sortants attribué par la couche de connexion.

### 5.1. Conditions d'avancement

`GestionnaireParties.doit_avancer()` vérifie les conditions suivantes :

- une session en pause n'avance pas ;
- une partie dont l'état n'est plus `en_cours` n'avance pas ;
- une session connectée peut avancer ;
- après une déconnexion, la session peut continuer pendant la durée configurée par `pause_sans_connexion_secondes` ;
- une fois ce délai dépassé, la simulation de cette session cesse d'avancer.

La valeur par défaut du délai sans connexion est de 10 secondes. Cette règle concerne l'avancement de la simulation ; elle est distincte du délai de purge d'une partie inactive.

### 5.2. Ordre interne du moteur

Quand la partie est encore en cours, `Partie.avancer()` réalise les phases décrites dans `architecture/engine.md` :

1. régénération de l'énergie ;
2. décisions des IA ;
3. validation et application des placements proposés par les IA ;
4. actions des soldats (déplacement ou attaque) ;
5. actions des tours (recherche de cible et tir) ;
6. nettoyage des soldats détruits et des effets temporaires ;
7. vérification de la fin de partie.

Si la partie est déjà terminée au début de l'appel, le moteur ne modifie plus son état.

## 6. Boucle serveur : `BoucleServeur`

Le fichier `src/aiematour/server/game_loop.py` contient la boucle périodique destinée aux parties hébergées.

Elle dépend de :

- `GestionnaireParties`, pour faire avancer et nettoyer les sessions ;
- `DT`, `MAX_RATTRAPAGE` et `AccumulateurDePas`, pour gérer le temps ;
- une horloge monotone, injectable pour les tests ;
- un callback facultatif `sur_tick`.

Elle ne dépend d'aucune implémentation WebSocket.

### 6.1. Initialisation

Le constructeur reçoit le gestionnaire et peut recevoir :

- `max_rattrapage`, pour remplacer le plafond par défaut ;
- `sur_tick`, appelé après chaque tick global ;
- `horloge`, une fonction renvoyant le temps monotone courant.

Il crée un accumulateur configuré avec `DT`, ainsi qu'un événement d'arrêt et les éléments nécessaires à la gestion du thread. Le compteur `ticks` compte les ticks globaux exécutés par cette instance de boucle.

### 6.2. Exécution d'un tick global

`tick_une_fois()` exécute les opérations suivantes dans cet ordre :

1. `gestionnaire.avancer_toutes()` fait avancer d'un pas chaque partie éligible ;
2. `gestionnaire.purger_abandonnees()` supprime les parties dont l'inactivité atteint le TTL configuré ;
3. le compteur global `ticks` est incrémenté ;
4. le callback `sur_tick`, s'il existe, est appelé avec le gestionnaire.

Le callback est invoqué après le traitement du tick global. Il peut servir de point d'intégration pour une couche de diffusion d'états, sans faire entrer le transport réseau dans la boucle elle-même.

### 6.3. Avancement d'une durée donnée

`avancer_du_temps(ecoule)` :

1. transmet la durée à `AccumulateurDePas.pas_dus()` ;
2. exécute `tick_une_fois()` autant de fois que le nombre de pas calculé ;
3. renvoie le nombre de ticks exécutés.

Cette méthode permet de tester l'ordonnanceur temporel sans démarrer de thread ni attendre réellement le passage du temps.

### 6.4. Thread de fond

`demarrer()` lance `_run()` dans un thread daemon nommé `aiematour-game-loop`. Un appel effectué alors que la boucle est déjà active ne crée pas un second thread.

La méthode `_run()` :

1. mémorise une première valeur de l'horloge monotone ;
2. lit périodiquement une nouvelle valeur ;
3. calcule le temps écoulé depuis la lecture précédente ;
4. appelle `avancer_du_temps()` avec cette durée ;
5. calcule le temps restant avant le prochain pas ;
6. attend au moins une milliseconde, ou le temps restant calculé, en utilisant l'événement d'arrêt.

L'utilisation d'une horloge monotone évite que les changements de l'heure système (synchronisation, fuseau horaire, réglage manuel) perturbent le calcul des durées.

`arreter(timeout=1.0)` demande l'arrêt, attend la fin du thread dans la limite du délai indiqué, puis remet la référence au thread à `None` si elle correspond au thread arrêté.

La propriété `active` indique si le thread référencé existe et est vivant.

## 7. Vue synthétique du fonctionnement serveur

```text
Horloge monotone
      |
      v
Calcul du temps écoulé
      |
      v
AccumulateurDePas.pas_dus()
      |
      v
Nombre entier de pas dus
      |
      +---- pour chaque pas dû ----+
      |                            |
      v                            |
BoucleServeur.tick_une_fois()      |
      |                            |
      v                            |
GestionnaireParties.avancer_toutes()
      |
      v
Pour chaque session :
  - vérifier pause / état / connexion
  - appliquer les actions en attente
  - appeler Partie.avancer()
  - incrémenter session.tick
      |
      v
Purger les parties inactives
      |
      v
Incrémenter le compteur global
      |
      v
Callback sur_tick (facultatif)
      |
      +----------------------------+
```

## 8. Boucle desktop

L'architecture desktop suit le même principe de séparation entre temps réel et moteur, mais son orchestration comprend également les responsabilités propres à Pygame :

- traiter les événements de fenêtre, de clavier et de souris ;
- convertir les intentions du joueur en actions transmises au gestionnaire ;
- faire avancer la session ;
- dessiner l'état courant ;
- gérer la fermeture de l'application.

Le document `architecture/overview.md` décrit `executer_boucle()` comme l'orchestrateur du temps, des événements, de la simulation et de l'affichage. Il indique également que le desktop fait avancer la simulation par `GestionnaireParties.avancer`.

Le moteur `Partie` ne doit pas dépendre de Pygame. La cadence de rendu ne doit pas être confondue avec la cadence logique de 20 Hz. L'archive source examinée pour ce document contient l'accumulateur commun et la boucle serveur ; elle ne permet pas de décrire ici chaque détail d'implémentation de la boucle Pygame.

## 9. Synchronisation et accès concurrents

La boucle serveur peut s'exécuter dans un thread distinct des gestionnaires de connexions et des handlers réseau.

`SessionPartie` possède donc un verrou réentrant (`threading.RLock`). Les opérations qui accèdent à l'instance `Partie` doivent prendre ce verrou, notamment :

- l'avancement ;
- l'application des actions ;
- les placements immédiats ;
- le redémarrage ;
- la sérialisation d'un snapshot.

Le verrou protège l'état d'une partie contre les modifications concurrentes. Le gestionnaire possède également son propre verrou pour protéger le registre des sessions.

L'ordre de verrouillage documenté dans `SessionPartie` est : verrou du gestionnaire puis verrou de session, ou bien un seul de ces verrous. Il faut préserver cette convention pour éviter les interblocages.

La boucle ne doit pas conserver un verrou global sur l'ensemble du registre pendant toute la simulation : `avancer_toutes()` copie d'abord les identifiants sous le verrou du gestionnaire, puis traite les sessions une par une.

## 10. Actions et cohérence temporelle

Le gestionnaire propose deux chemins distincts :

- `poser(...)` valide et applique immédiatement un placement ;
- `programmer_poser(...)` ajoute une intention à la file d'actions, destinée à être appliquée au début du prochain tick.

La file est traitée avant l'appel à `Partie.avancer()`. Une action programmée pour le prochain tick est donc appliquée avant les décisions et mouvements exécutés pendant ce pas moteur.

Lorsqu'un `client_action_id` est fourni, le gestionnaire évite de dupliquer une action déjà exécutée ou déjà présente dans la file. Les résultats des actions exécutées sont conservés dans un historique borné pour permettre le traitement idempotent des renvois.

Le compteur de session `tick` désigne le nombre de pas effectivement exécutés pour cette partie. Le numéro de tick retourné par `programmer_poser()` indique le prochain tick auquel l'action doit être traitée (`session.tick + 1`).

## 11. Nettoyage des sessions

À chaque tick global, la boucle appelle `purger_abandonnees()`.

Le gestionnaire compare le temps écoulé depuis `derniere_activite` avec `ttl_abandon_secondes`. Lorsque le TTL est atteint, la session est retirée du registre.

Les valeurs par défaut documentées dans `GestionnaireParties` sont :

| Paramètre | Valeur par défaut | Rôle |
|---|---:|---|
| `pause_sans_connexion_secondes` | 10 s | Durée pendant laquelle une partie déconnectée peut continuer à avancer |
| `ttl_abandon_secondes` | 300 s | Durée d'inactivité avant suppression de la session |

Ces deux délais ne sont pas interchangeables : le premier décide si la simulation avance ; le second décide si la session reste hébergée.

## 12. Tests et vérifiabilité

Les tests identifiés dans l'archive `tests.zip` couvrent notamment :

- `tests/commun/test_timing.py` : accumulateur, pas fixe et gestion du temps ;
- `test_game_loop.py` : orchestration de la boucle serveur ;
- `test_game_manager.py` : progression, sessions et gestion des parties ;
- les tests du moteur : ordre et effets des pas, états terminaux et comportement des IA.

`BoucleServeur` expose des points de test utiles :

- `tick_une_fois()` permet d'exécuter un tick sans attendre ;
- `avancer_du_temps()` permet de fournir une durée contrôlée ;
- `horloge` peut être injectée ;
- `sur_tick` permet de vérifier qu'un callback est appelé après le tick.

Ce document identifie les tests présents dans l'archive fournie ; il ne prétend pas que la suite a été exécutée dans l'environnement de rédaction.

## 13. Limites et points d'attention

- **Le plafond de rattrapage implique un ralentissement possible** : la boucle privilégie la réactivité plutôt que la simulation de tout le temps écoulé après un blocage.
- **Le compteur global et les compteurs de session ont des sens différents** : `BoucleServeur.ticks` compte les cycles globaux, tandis que `SessionPartie.tick` ne progresse que lorsque la session avance effectivement.
- **Le callback n'est pas le transport** : il constitue un point d'extension. La diffusion effective des snapshots et leur séquencement relèvent de la couche de connexion.
- **Une partie terminée reste dans le registre jusqu'à sa destruction ou sa purge** : son moteur ne progresse plus, mais sa session n'est pas automatiquement supprimée à la fin de partie par `doit_avancer()`.
- **Le serveur réseau complet n'est pas décrit comme opérationnel par la seule présence de cette boucle** : le point d'entrée `server/cli.py` indique encore que le démarrage effectif du serveur réseau relève de l'étape d'intégration correspondante.

## 14. Fichiers et responsabilités

| Fichier | Responsabilité |
|---|---|
| `src/aiematour/commun/timing.py` | Constantes de fréquence, durée de pas, plafond de rattrapage et accumulateur |
| `src/aiematour/server/game_loop.py` | Boucle périodique serveur, thread, ticks globaux et callback |
| `src/aiematour/server/game_manager.py` | Avancement des sessions, actions en attente, compteurs de tick, pause et purge |
| `src/aiematour/server/moteur/rules.py` | Simulation métier d'un pas de partie |
| `src/aiematour/server/cli.py` | Point d'entrée prévu pour démarrer le serveur et sa boucle |

## 15. Références du projet

- `docs/architecture/engine.md` — pas fixe, accumulateur et ordre interne d'un pas.
- `docs/architecture/overview.md` — orchestration desktop et séparation des responsabilités.
- `src/aiematour/commun/timing.py` — implémentation de `DT`, `MAX_RATTRAPAGE` et `AccumulateurDePas`.
- `src/aiematour/server/game_loop.py` — implémentation de `BoucleServeur`.
- `src/aiematour/server/game_manager.py` — gestion des sessions et progression des parties.
- `tests/commun/test_timing.py` et `tests/server/games/test_game_loop.py` — tests temporels et d'orchestration identifiés dans l'archive de tests.

**Emplacement recommandé dans le dépôt :** `docs/server/simulation_loop.md`.
