# Vision globale de la stratégie de tests

-   **Statut :** Référence -- inventaire mis à jour le 2026-12-15 sur le code et les tests fournis
-   **Domaine :** Qualité, validation et non-régression
-   **Documents associés :** `tests/engine_tests.md` (commandes, état de référence), `development/roadmap.md`
-   **Outil de test :** pytest
-   **Périmètre examiné :** répertoire `tests/`
-   **Dernière vérification des sources :** 2026-12-15

## 1. Objectif

Ce document présente la stratégie de tests visible dans le dépôt :
organisation des fichiers, responsabilités couvertes, principaux
invariants vérifiés et limites du périmètre actuel.

La suite de tests vise principalement à vérifier :

-   les règles et l'évolution du moteur ;
-   la reproductibilité de la simulation ;
-   le comportement de l'intelligence artificielle ;
-   l'isolation et la concurrence entre plusieurs parties ;
-   les contrats de désérialisation et de sérialisation ;
-   les interactions du client ;
-   le chargement, la validation et l'adaptation des ressources ;
-   le chargement de la configuration.

Ce document décrit les tests de la suite. L'état d'exécution de référence
(tests passés, échecs connus) est consigné dans `development/status.md` §1.

## 2. Vue d'ensemble

La suite contient 40 fichiers de tests, répartis en cinq domaines,
ainsi qu'un `conftest.py` commun.

  Domaine                                Fichiers de tests   Fonctions `test_` recensées
  ------------------------------------ ------------------- -----------------------------
  `server/`                                             27                           390
  `resources/`                                           7                           124
  `client/`                                              2                            22
  `commun/`                                              3                            31
  `config/`                                              1                             7
  **Total des fichiers `test_*.py`**                **40**                       **574**

Le décompte porte sur les fonctions dont le nom commence par `test_`
dans les fichiers `test_*.py`. Il ne mesure ni le nombre de cas
paramétrés réellement exécutés, ni le nombre de scénarios d'exécution
pytest. Un même test paramétré peut produire plusieurs cas.

`tests/conftest.py` fournit des éléments communs, notamment la fixture
`regles_factory`. Il contient également une fonction nommée
`test_regles_factory_imbrique`, mais `conftest.py` n'est pas un fichier
de collecte `test_*.py` ; cette fonction n'est donc pas comprise dans le
total ci-dessus.

## 3. Organisation des tests

``` text
tests/
├── conftest.py
│
├── client/
│   ├── test_game.py
│   ├── test_vue.py
│   ├── test_serveur_local.py
│   ├── test_display.py
│   └── test_player_actions.py
│
├── commun/
│   └── test_timing.py
│
├── config/
│   └── test_app_config.py
│
├── resources/
│   ├── test_pygame_adapter.py
│   ├── test_resource_loader.py
│   ├── test_resource_paths.py
│   ├── test_theme.py
│   ├── test_theme_loader.py
│   └── test_tkinter_audio_adapter.py
│
└── server/
    ├── test_cli.py
    ├── test_config_server.py
    │
    ├── engine/
    │   ├── test_ai.py
    │   ├── test_ai_reference.py
    │   ├── test_ai_rules.py
    │   ├── test_entity_ids.py
    │   ├── test_fixed_step.py
    │   ├── test_game_states.py
    │   └── test_seed.py
    │
    ├── games/
    │   ├── test_deserializer.py
    │   ├── test_duel_session.py
    │   ├── test_game_loop.py
    │   ├── test_game_manager.py
    │   └── test_serializer.py
    │
    └── network/
        ├── test_client_channel.py
        ├── test_connection_manager.py
        ├── test_lobby_broadcast.py
        ├── test_lobby_manager.py
        ├── test_message_handling.py
        ├── test_server_resume.py
        ├── test_websocket_server.py
        └── ws_bench.py
```

La structure suit globalement celle des paquets applicatifs : `client`,
`commun`, `config`, `resources` et `server`.

## 4. Tests du moteur et du serveur

Le domaine `server/` est le plus fourni. Il vérifie le moteur, l'IA,
l'hébergement de plusieurs parties et plusieurs composants préparant
l'architecture réseau.

### 4.1. Règles et états de partie

**Fichier :** `test_game_states.py`

Les tests couvrent notamment :

-   l'état initial d'une partie ;
-   la victoire lorsque toutes les tours adverses sont détruites ;
-   la défaite lorsque toutes les tours du camp A sont détruites ;
-   l'égalité en cas de destruction simultanée ;
-   les limites des points de vie ;
-   le caractère définitif d'un état terminal ;
-   l'arrêt de la simulation après la fin ;
-   le refus d'un placement après la fin.

**Fichier :** `test_ai_rules.py`

Ce fichier vérifie l'intégration entre les décisions de l'IA et le
moteur :

-   création des soldats dans le camp associé à l'IA ;
-   application des multiplicateurs de points de vie, d'attaque et de
    vitesse ;
-   indépendance de l'état temporel des IA entre parties ;
-   prise en charge d'une IA pour A, B ou les deux camps ;
-   arrêt des décisions de l'IA après la fin de partie ;
-   consommation de l'énergie par les placements de l'IA ;
-   refus de placement lorsque l'énergie est insuffisante ;
-   respect de la zone de pose du camp.

Il vérifie aussi plusieurs valeurs de référence des profils Normal et
Duel.

### 4.2. Intelligence artificielle

**Fichier :** `test_ai.py`

Les tests unitaires de l'IA portent sur :

-   le délai avant la première apparition ;
-   le nombre de personnages par vague ;
-   les bornes des positions ;
-   le choix parmi les personnages disponibles ;
-   l'indépendance des temporisations ;
-   la reproductibilité avec un générateur aléatoire déterministe ;
-   le respect du budget énergétique ;
-   le comportement lorsque l'énergie manque ;
-   l'absence de rafale après une longue attente.

**Fichier :** `test_ai_reference.py`

Ce fichier constitue un test de non-régression plus strict. Il compare
les décisions de l'IA à des traces de référence pour les niveaux
déclarés dans `NIVEAUX`.

La référence utilise une graine fixe (`42`) et 1 200 pas de simulation,
soit 60 secondes à 20 Hz. Les déplacements et les tirs sont neutralisés
pour isoler les décisions de déploiement.

Une modification volontaire de l'algorithme ou des paramètres de l'IA
peut donc nécessiter une mise à jour consciente des traces de référence.

### 4.3. Simulation à pas fixe et boucle de jeu

**Fichiers :** `test_fixed_step.py`, `test_game_loop.py` et
`commun/test_timing.py`.

Les tests vérifient plusieurs niveaux du mécanisme temporel :

-   la fréquence de 20 Hz et le pas de 0,05 seconde ;
-   l'accumulation des petits écarts de temps ;
-   la conversion d'une durée en nombre entier de pas ;
-   le plafonnement du rattrapage ;
-   le rejet ou l'ignorance des durées invalides selon le composant ;
-   la recharge d'énergie en fonction des ticks ;
-   les intervalles de déplacement, d'attaque et de tir ;
-   le comportement de la boucle hébergée ;
-   la pause lorsqu'une session n'a pas de connexion ;
-   le démarrage et l'arrêt de la boucle ;
-   l'appel du callback après chaque tick ;
-   le déclenchement de la purge des parties abandonnées.

`test_fixed_step.py` vérifie également que `Partie.avancer()` n'accepte
plus de durée : le moteur progresse par pas, et non en fonction d'un
delta temporel arbitraire transmis par le client.

### 4.4. Gestionnaire de parties

**Fichier :** `test_game_manager.py`

Ce fichier est particulièrement important pour l'architecture
multijoueur future.

Il couvre :

-   la création de parties avec identifiants et jetons uniques ;
-   l'isolation de l'état entre plusieurs parties ;
-   le contrôle du jeton propriétaire ;
-   la recherche et la gestion des parties inconnues ;
-   la production de snapshots ;
-   la non-exposition du jeton propriétaire dans les snapshots ;
-   l'idempotence d'une action grâce à `client_action_id` ;
-   la pause ou la poursuite de la simulation selon la connexion ;
-   la purge des parties abandonnées ;
-   le redémarrage d'une partie ;
-   les verrous propres à chaque session ;
-   l'absence de blocage inutile entre parties différentes ;
-   la cohérence entre simulation et placements concurrents ;
-   la mise en file des actions ;
-   l'exécution des actions au début d'un tick ;
-   l'ordre d'exécution de plusieurs actions ;
-   l'indépendance des compteurs de ticks.

Ces tests vont au-delà du simple fonctionnement nominal : ils vérifient
des propriétés de concurrence et d'isolation qui seront essentielles
lorsque plusieurs joueurs partageront un serveur.

### 4.5. Connexions

**Fichier :** `test_connection_manager.py`

Les tests couvrent :

-   le premier numéro de séquence égal à 1 ;
-   l'incrément strict de `seq` ;
-   l'indépendance des séquences entre connexions ;
-   la remise à 1 lors de la création d'une nouvelle connexion ;
-   l'attribution de `seq` à une enveloppe serveur ;
-   la sûreté du compteur en contexte multithread ;
-   le refus d'attribuer une séquence à une connexion fermée ;
-   les transitions d'état du handshake.

Ces tests valident le gestionnaire de connexions présent dans le code.
Ils ne constituent pas des tests de transport WebSocket.

### 4.6. Sérialisation et désérialisation

**Fichiers :** `test_deserializer.py` et `test_serializer.py`.

`test_deserializer.py` vérifie notamment :

-   les enveloppes V1.0 minimales et complètes ;
-   les entrées JSON en texte et en octets UTF-8 ;
-   la validation des champs obligatoires ;
-   le refus de `seq` dans un message client ;
-   le rejet des types inconnus, historiques ou réservés au serveur ;
-   la validation des coordonnées, du personnage et des identifiants ;
-   les limites de taille en octets ;
-   les JSON invalides et valeurs numériques non finies ;
-   le refus des structures trop profondément imbriquées ;
-   la conversion d'une action exploitable par le gestionnaire ;
-   la production d'erreurs structurées.

`test_serializer.py` vérifie notamment :

-   la structure de l'enveloppe `snapshot` (il n'existe pas de type `resync`) ;
-   la présence de la version, du type, de `partie_id`, de `tick` et de
    `seq` ;
-   l'exposition de l'énergie du camp destinataire ;
-   la présence d'identifiants de tours stables ;
-   l'utilisation du compteur de séquence fourni par l'appelant ;
-   la sérialisation depuis une session ou directement depuis une partie
    ;
-   la non-exposition du jeton propriétaire ;
-   le refus des valeurs invalides pour `seq`, `tick` et `partie_id` ;
-   le refus des nombres non finis.

Ces deux fichiers vérifient les adaptateurs de messages et les
structures produites. Ils ne prouvent pas à eux seuls que les messages
sont échangés avec un pair distant.

### 4.7. Graines aléatoires et identifiants d'entités

**Fichier :** `test_seed.py`

Les tests vérifient :

-   la reproductibilité avec une même graine ;
-   la différence attendue avec des graines distinctes ;
-   la création d'une graine lorsqu'elle n'est pas fournie ;
-   la prise en charge de la graine `0` ;
-   l'absence d'effet sur le générateur aléatoire global ;
-   l'absence d'interférence entre parties ;
-   la transmission de la graine par le gestionnaire ;
-   le comportement de la graine lors d'un redémarrage ;
-   la non-exposition de la graine au client.

**Fichier :** `test_entity_ids.py`

Les tests vérifient que les identifiants des tours et des soldats sont
uniques et stables, qu'ils ne sont pas réutilisés après la mort d'un
soldat, que les soldats des deux camps partagent le compteur prévu au
sein d'une partie et que deux parties disposent de compteurs
indépendants.

## 5. Tests du client

### 5.1. Actions du joueur

**Fichier :** `test_player_actions.py`

Les tests vérifient l'acceptation ou le refus des placements selon :

-   la validité de la position ;
-   l'appartenance à la zone de pose ;
-   l'existence du personnage ;
-   l'énergie disponible ;
-   l'état de la partie.

Ils vérifient aussi que `poser_avec_resultat()` applique effectivement
un placement accepté et renvoie le motif d'un refus sans modifier l'état
de la partie.

Bien que le fichier soit placé sous `tests/client/`, plusieurs cas
vérifient directement le comportement métier du moteur de placement.

### 5.2. Orchestration du jeu et contrôles

**Fichier :** `test_game.py`

Les contrôles et la boucle ne parlent qu'à un `PartieClient`. Les tests
utilisent un faux client (`partie_factice.py`), sans moteur ni réseau.
Ils portent sur :

-   la sélection d'un profil de règles, le repli sur Normal pour un
    niveau inconnu et l'activation du mode triche ;
-   la sélection d'un personnage (touches numériques, clic sur une carte) ;
-   la demande de fermeture (Échap, fermeture de la fenêtre) ;
-   l'envoi d'une pose au client avec le personnage choisi, sans que le
    contrôleur en juge la validité ;
-   l'absence de relance (Espace) et de pause (Ctrl+P) dans le solo ;
-   l'affichage des portées avec la touche `P` ;
-   le son de fin, joué une seule fois au changement d'issue (`son_de_fin`) ;
-   la boucle `executer_boucle` en mode sans fenêtre (`SDL_VIDEODRIVER=dummy`) :
    elle fait vivre le client à chaque image, lui transmet les clics, ne
    bloque pas sans vue et dessine un refus du jeu. Un minuteur interrompt une
    boucle qui ne rendrait pas la main.

### 5.3. Contrat `PartieClient` et adaptateur local

**Fichiers :** `contrat_partie_client.py`, `partie_factice.py`,
`test_partie_client.py` et `test_partie_locale.py`

`contrat_partie_client.py` est une suite de tests de contrat que chaque
adaptateur hérite : une pose donne un seul résultat livré une fois, tout
intervalle de temps est accepté, la fermeture est idempotente et une pose
après fermeture est refusée sans exception. Elle est exécutée sur le faux
client et sur `PartieLocale` ; l'adaptateur réseau la reprendra.
`test_partie_locale.py` vérifie en plus, avec le vrai moteur, les pas
fixes, le plafond de rattrapage, les codes de refus, la fin de partie, la
fermeture et la reproductibilité par graine.

### 5.4. Rendu

**Fichier :** `test_display.py`

Le rendu ne lit que `VueJeu` : les tests dessinent une vue réelle de
solo et chaque issue possible.

Le périmètre est celui de la logique de contrôle et d'orchestration. Il
n'existe pas de suite dédiée à la validation visuelle du rendu Pygame ni
à des tests automatisés du parcours complet dans le menu Tkinter.

## 6. Tests des composants communs et du temps

**Fichier :** `commun/test_timing.py`

Ce fichier vérifie l'accumulateur temporel partagé :

-   fréquence de simulation à 20 Hz ;
-   exécution d'un pas exact ;
-   accumulation de fractions de pas ;
-   exécution de plusieurs pas en une fois ;
-   conversion de dix secondes en deux cents pas ;
-   plafonnement du rattrapage ;
-   traitement d'un temps négatif ;
-   remise à zéro du reliquat ;
-   validation des paramètres.

Le temps est ainsi testé à la fois au niveau du composant commun et au
niveau de son utilisation dans le moteur et la boucle hébergée.

## 7. Tests de configuration

**Fichier :** `config/test_app_config.py`

Les trois tests présents vérifient :

-   le chargement de la configuration applicative ;
-   le refus d'un nom de thème invalide ;
-   le refus d'une ancienne clé `resource`.

Le fichier couvre donc quelques règles importantes du chargement de
configuration, mais ne constitue pas une validation exhaustive de tous
les modèles et paramètres de configuration.

## 8. Tests des ressources et des thèmes

Le domaine `resources/` représente une part importante de la suite. Il
teste les modèles, les chemins, les chargeurs et les adaptateurs
graphiques et audio.

### 8.1. Modèles de thème

**Fichier :** `test_theme.py`

Les tests couvrent :

-   les sections obligatoires et facultatives ;
-   les champs requis et inconnus ;
-   la validation des noms et descriptions ;
-   les couleurs hexadécimales et leur conversion RGB ;
-   la validation des composantes alpha ;
-   les chemins et noms de ressources ;
-   l'immutabilité du thème et de ses sections ;
-   la copie des références lors de la validation ;
-   la sérialisation indépendante des dictionnaires.

### 8.2. Chargement du thème

**Fichier :** `test_theme_loader.py`

Les tests vérifient le chargement des thèmes TOML et le traitement des
erreurs :

-   thème valide ou inexistant ;
-   TOML vide ou syntaxiquement incorrect ;
-   clés dupliquées ;
-   valeurs mal formées ;
-   couleur invalide ;
-   section obligatoire absente ;
-   champ inconnu ;
-   image de personnage obligatoire absente ;
-   ressources facultatives absentes ou présentes ;
-   avertissements associés ;
-   chemins interdits et liens symboliques externes.

### 8.3. Sécurité des chemins de ressources

**Fichier :** `test_resource_paths.py`

Ce fichier vérifie notamment que les ressources restent dans leur racine
autorisée :

-   chemins relatifs et absolus ;
-   sous-répertoires ;
-   traversées de répertoires ;
-   chemins externes ;
-   liens symboliques internes et externes ;
-   accès au fichier TOML du thème ;
-   validation des noms de thèmes ;
-   absence de sortie de racine en cas de ressource manquante.

Cette couverture est importante car les chemins de ressources
proviennent de fichiers de configuration et de thèmes.

### 8.4. Chargeur de ressources

**Fichier :** `test_resource_loader.py`

Les tests vérifient :

-   le chargement des ressources déclarées ;
-   le caractère bloquant de l'absence d'une image obligatoire ;
-   les remplacements pour les images facultatives ;
-   les polices système de remplacement ;
-   les sons silencieux de remplacement ;
-   le refus des ressources non déclarées ;
-   les tailles de police invalides ;
-   la conversion des échecs de remplacement ;
-   le refus des chemins symboliques sortant de la racine.

### 8.5. Adaptateurs graphiques et audio

**Fichiers :** `test_pygame_adapter.py` et
`test_tkinter_audio_adapter.py`.

Les tests utilisent des objets factices pour contrôler les interactions
avec les bibliothèques externes.

Pour l'adaptateur Pygame, ils vérifient notamment le chargement
d'images, la création de surfaces de remplacement, le chargement des
polices, les paramètres de style, la validation des dimensions et
couleurs et la fermeture.

Pour l'adaptateur audio Tkinter, ils vérifient l'initialisation et la
réutilisation du mixer, le chargement et la lecture des sons, l'arrêt
des canaux, le traitement des sons silencieux et la fermeture sans
arrêter un mixer qui appartenait à un autre composant.

## 9. Techniques de test observées

Les fichiers montrent plusieurs pratiques utiles :

-   **Paramétrisation pytest :** utilisée pour couvrir plusieurs camps,
    profils de difficulté, valeurs ou entrées invalides.
-   **Fixtures :** `conftest.py` fournit notamment une fabrique de
    règles ; les fichiers déclarent également leurs propres fixtures.
-   **Doubles de test :** faux adaptateurs, faux canaux audio et IA
    contrôlées permettent d'isoler le composant testé.
-   **Monkeypatch :** utilisé pour neutraliser les déplacements ou tirs
    lorsqu'un test veut isoler une autre responsabilité.
-   **Graine déterministe :** permet de vérifier la reproductibilité du
    moteur et des décisions de l'IA.
-   **Tests de concurrence :** plusieurs scénarios vérifient les
    verrous, les actions concurrentes et l'isolation des sessions.
-   **Traces de référence :** les décisions de l'IA sont comparées à des
    séquences attendues.
-   **Tests de validation négative :** les entrées incorrectes, les
    champs inconnus, les chemins interdits et les valeurs non finies
    sont explicitement rejetés.

Ces techniques sont adaptées aux propriétés sensibles du projet :
déterminisme, sécurité des données, isolation et cohérence temporelle.

## 10. Exécution de la suite

Les commandes usuelles avec pytest sont :

``` bash
# Toute la suite
python -m pytest

# Un domaine
python -m pytest tests/server
python -m pytest tests/client
python -m pytest tests/commun
python -m pytest tests/config
python -m pytest tests/resources

# Un fichier
python -m pytest tests/server/games/test_game_manager.py

# Afficher les tests collectés sans les exécuter
python -m pytest --collect-only
```

Les dépendances de test sont déclarées dans `pyproject.toml` (groupe `dev`),
qui contient aussi la configuration pytest (`asyncio_mode = "auto"`).

Pour diagnostiquer les échecs, il est utile de commencer par le fichier
concerné, puis de lancer le domaine complet et enfin la suite entière.

## 11. Couverture fonctionnelle et limites visibles

### 11.1. Points déjà bien couverts

La suite est particulièrement développée sur :

-   les règles du moteur et les états terminaux ;
-   le pas fixe et le comportement temporel ;
-   l'IA et la reproductibilité de ses décisions ;
-   l'isolation de plusieurs parties ;
-   les accès concurrents au gestionnaire de parties ;
-   la validation des messages entrants ;
-   la production des snapshots (y compris pour une resynchronisation) ;
-   les chemins, thèmes et ressources ;
-   les comportements de repli en cas de ressource absente ou illisible.

### 11.2. Zones couvertes depuis l'inventaire initial

Les zones listées comme absentes dans l'inventaire du 2026-12-11 sont
désormais couvertes dans `tests/server/network/` et `tests/commun/` :

| Sujet | Fichiers |
|---|---|
| Transport WebSocket réel | `test_websocket_server.py`, `test_game_exchanges.py`, `test_client_channel.py` |
| Handshake et gestion des connexions | `test_connection_manager.py`, `test_message_handling.py` |
| Salons : création, jonction, démarrage, diffusion | `test_lobby_manager.py`, `test_lobby_manager_start.py`, `test_lobby_broadcast.py`, `test_game_start.py` |
| Reconnexion, reprise, suspension | `test_game_resume.py`, `test_server_resume.py` |
| Critères d'acceptation de bout en bout (décisions §9) | `test_acceptance_lan.py` |
| Modèles de messages et codec V1.0 | `tests/commun/test_messages.py`, `tests/commun/test_protocol.py` |

### 11.3. Limites actuelles

-   Aucun test du client réseau réel : `test_acceptance_lan.py` utilise un
    client simulé ; la détection des trous de `seq` par le vrai client reste
    à tester avec le client réseau (voir `development/status.md`, sujets 7
    et 9).
-   `tests/architecture/test_dependances.py` verrouille les frontières entre
    paquets, mais le client dépend encore du serveur par 6 exceptions
    listées (`EXCEPTIONS_CLIENT`) que l'étape 1 doit supprimer.
-   Pas d'essai sur deux machines physiques (critère de l'étape 2).
-   Rendu Pygame : pas de test visuel ni de comparaison d'images.
-   Menu Tkinter : pas de test d'interface automatisé (le menu sera
    remplacé à la version V4).
-   Configuration : `tests/config/test_app_config.py` ne couvre qu'une partie
    des sections (7 tests).
-   Un test dépend du dossier `resources/themes/` du dépôt ; il échoue si
    ce dossier est absent.
-   `mypy` est configuré en strict sur `src` et `tests` mais n'est pas
    encore propre (voir `development/status.md` §1).

## 12. Compléments recommandés pour la suite du projet

Recommandations déduites des limites du §11.3 ; elles ne décrivent pas
des tests déjà présents.

1.  **Contrat de pose en réseau côté client :** tester avec le vrai client
    réseau qu'un refus métier d'un placement lui parvient (le serveur et le
    client local sont déjà testés).
2.  **Client réseau :** tests de détection des trous de `seq`, de
    resynchronisation et de reprise avec le vrai client.
3.  **Client graphique et configuration :** transformations de coordonnées
    et redimensionnement, démarrage avec configuration invalide ou
    ressources manquantes, libération des ressources.
4.  **Fermeture du serveur en cours de partie.**

## 13. Règles de maintenance de la suite

Pour conserver une suite utile au fil des évolutions :

1.  Toute nouvelle règle métier doit être accompagnée de tests positifs
    et négatifs.
2.  Toute correction de bug doit ajouter un test de non-régression qui
    reproduit le défaut.
3.  Toute modification du protocole doit mettre à jour les tests de
    modèles, de sérialisation et de désérialisation.
4.  Toute modification volontaire de l'IA doit faire l'objet d'une
    décision explicite sur les traces de référence.
5.  Les tests de temps doivent privilégier les ticks déterministes
    plutôt que les attentes réelles, sauf lorsqu'ils vérifient
    spécifiquement le thread ou l'horloge de la boucle.
6.  Les tests de concurrence doivent vérifier les invariants
    observables, pas dépendre d'un ordre d'ordonnancement non garanti.
7.  Les tests doivent rester indépendants : une partie, une graine ou un
    état mutable ne doivent pas contaminer les autres cas.
8.  Les tests qui utilisent des bibliothèques graphiques ou audio
    doivent privilégier des doubles lorsque le but est de vérifier la
    logique de l'adaptateur plutôt que le rendu réel.

## 14. Synthèse

La suite fournie comporte 22 fichiers `test_*.py` et 307 fonctions de
test recensées. Elle est structurée par domaines et couvre déjà une part
importante des risques du projet.

Ses points forts sont la validation du moteur, le déterminisme, le pas
fixe, l'IA, l'isolation et la concurrence des parties, ainsi que la
robustesse du système de ressources.

La partie réseau est testée du composant jusqu'au serveur WebSocket réel
et aux critères d'acceptation LAN (`test_acceptance_lan.py`), avec un
client simulé.

La prochaine étape de la stratégie de tests est de tester le vrai client
réseau et de valider un duel de bout en bout entre deux clients, puis
sur deux machines (voir §11.3 et §12).

**Ce document décrit la couverture de la suite. L'état d'exécution est
consigné dans `development/status.md` §1.**

**Manques restants :** voir §11.3 ; recommandations au §12.
