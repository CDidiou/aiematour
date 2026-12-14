# Vision globale de la stratégie de tests

-   **Statut :** Référence -- inventaire établi à partir de l'archive
    `tests.zip`
-   **Domaine :** Qualité, validation et non-régression
-   **Documents associés :** `tests/engine_tests.md` (commandes, état de référence), `development/roadmap.md`
-   **Outil de test :** pytest
-   **Périmètre examiné :** répertoire `tests/`
-   **Dernière vérification des sources :** 2026-12-11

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

Ce document décrit les tests présents dans l'archive. Il ne constitue
pas un compte rendu d'exécution : les sources applicatives et
l'environnement du projet n'étant pas inclus dans `tests.zip`, la
réussite effective de la suite n'a pas été vérifiée ici.

## 2. Vue d'ensemble

L'archive contient 22 fichiers de tests, répartis en cinq domaines,
ainsi qu'un `conftest.py` commun.

  Domaine                                Fichiers de tests   Fonctions `test_` recensées
  ------------------------------------ ------------------- -----------------------------
  `server/`                                             13                           158
  `resources/`                                           6                           117
  `client/`                                              2                            20
  `commun/`                                              1                             9
  `config/`                                              1                             3
  **Total des fichiers `test_*.py`**                **22**                       **307**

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
│   ├── test_actions_joueur.py
│   └── test_jeu.py
│
├── commun/
│   └── test_temps.py
│
├── config/
│   └── test_app_config.py
│
├── resources/
│   ├── test_adaptateur_audio_tkinter.py
│   ├── test_adaptateur_pygame.py
│   ├── test_chargeur_ressources.py
│   ├── test_chargeur_theme.py
│   ├── test_chemins_ressources.py
│   └── test_theme.py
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
`commun/test_temps.py`.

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

**Fichier :** `test_actions_joueur.py`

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

**Fichier :** `test_jeu.py`

Les tests portent sur :

-   la sélection d'un profil de règles ;
-   le comportement de repli sur Normal pour un niveau inconnu ;
-   l'activation du mode triche ;
-   la sélection d'un personnage avec les touches numériques ;
-   la demande de fermeture avec Échap ;
-   la transmission des demandes de quitter ;
-   la transmission des placements et de leurs résultats ;
-   le redémarrage après une partie terminée ;
-   l'absence de redémarrage pendant une partie en cours.

Le périmètre visible est celui de la logique de contrôle et
d'orchestration. L'archive ne montre pas de suite dédiée à la validation
visuelle du rendu Pygame ni à des tests automatisés du parcours complet
dans le menu Tkinter.

## 6. Tests des composants communs et du temps

**Fichier :** `commun/test_temps.py`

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

**Fichier :** `test_chargeur_theme.py`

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

**Fichier :** `test_chemins_ressources.py`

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

**Fichier :** `test_chargeur_ressources.py`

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

**Fichiers :** `test_adaptateur_pygame.py` et
`test_adaptateur_audio_tkinter.py`.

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

Les dépendances de test doivent être installées dans l'environnement du
projet. Les sources de l'archive ne contiennent pas le fichier de
dépendances ni la configuration pytest ; les options supplémentaires
éventuelles doivent être vérifiées dans `pyproject.toml`.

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

### 11.2. Zones non couvertes ou non démontrées par l'archive

Les points suivants ne disposent pas de tests dédiés identifiables dans
l'archive fournie :

  -----------------------------------------------------------------------
  Sujet                               Constat
  ----------------------------------- -----------------------------------
  Transport WebSocket réel            Aucun test de serveur WebSocket ou
                                      de connexion réseau réelle dans
                                      l'arborescence fournie

  Intégration de bout en bout à deux  Non identifiée
  clients                             

  Handshake complet sur transport     Le cycle d'états de
                                      `GestionnaireConnexions` est testé,
                                      mais pas un échange réseau complet

  Création et cycle de vie des salons Les tests de gestionnaire de salons
                                      ne sont pas présents dans cette
                                      archive

  Reconnexion et reprise avec jeton   Aucun scénario complet de reprise
                                      réseau identifié

  Ordre réel des émissions réseau     Non vérifié par transport

  Gestion des pertes et délais réseau Non identifiée

  Tests dédiés des modèles de         Pas de fichier distinct
  messages communs                    `tests/commun/test_messages.py`
                                      dans l'archive

  Tests dédiés du codec commun        Pas de fichier distinct
                                      `tests/commun/test_protocole.py`
                                      dans l'archive ; une partie des cas
                                      de décodage est couverte par
                                      `test_deserializer.py`

  Rendu Pygame                        Pas de tests visuels ou de
                                      comparaison d'images identifiés

  Parcours complet du menu Tkinter    Pas de tests d'interface
                                      automatisés identifiés

  Configuration exhaustive            Un seul fichier de trois tests est
                                      présent
  -----------------------------------------------------------------------

« Non identifié » signifie que le scénario n'apparaît pas dans l'archive
analysée. Il ne permet pas d'affirmer qu'aucun test manuel ou autre test
externe n'existe dans le projet complet.

### 11.3. Attention à la portée des tests réseau actuels

Les tests de désérialisation, de sérialisation et de gestionnaire de
connexions valident des composants unitaires ou des intégrations
internes.

Ils ne valident pas encore :

-   l'ouverture d'un serveur WebSocket ;
-   l'acceptation et la fermeture de connexions réelles ;
-   l'échange effectif des messages entre deux processus ;
-   le routage d'une action reçue depuis un client jusqu'à une partie
    hébergée ;
-   la diffusion d'un snapshot aux deux camps ;
-   la reprise après une coupure réseau.

Ces scénarios devront compléter la suite lorsque le serveur réseau sera
implémenté.

## 12. Compléments recommandés pour la suite du projet

Les propositions suivantes sont des recommandations déduites des zones
non couvertes visibles dans l'archive. Elles ne décrivent pas des tests
déjà présents.

### Priorité 1 -- Contrats communs et protocole

Créer des tests dédiés aux modèles et au codec communs :

-   validation de chaque modèle client ;
-   validation de chaque modèle serveur ;
-   refus des champs supplémentaires ;
-   validation des directions client et serveur ;
-   encodage puis décodage d'un message V1.0 ;
-   limites exactes de taille ;
-   cas Unicode ;
-   valeurs numériques non finies ;
-   cohérence entre les exemples documentaires et les modèles.

### Priorité 2 -- Intégration du serveur réseau

Lorsque le transport sera implémenté, ajouter des tests d'intégration :

-   handshake complet ;
-   identification d'un joueur ;
-   création et jonction d'un salon ;
-   lancement d'une partie ;
-   placement d'un personnage ;
-   refus d'une action invalide ;
-   réception d'un résultat d'action ;
-   réception des snapshots ;
-   séquencement indépendant pour chaque client ;
-   fermeture propre d'une connexion.

### Priorité 3 -- Reconnexion et robustesse

Ajouter des scénarios pour :

-   déconnexion pendant une partie ;
-   expiration d'une connexion ;
-   reconnexion avec un jeton valide ;
-   rejet d'un jeton invalide ou expiré ;
-   resynchronisation depuis un tick connu ;
-   action dupliquée après reconnexion ;
-   reconnexions simultanées ;
-   fermeture du serveur pendant une partie.

Les comportements attendus devront d'abord être spécifiés dans le
protocole et l'architecture serveur.

### Priorité 4 -- Tests d'intégration client/serveur

Prévoir un scénario automatisé avec deux clients indépendants :

1.  les deux clients se connectent ;
2.  ils rejoignent le même salon ;
3.  une partie est créée ;
4.  chaque client reçoit le camp qui lui est attribué ;
5.  chaque client peut envoyer une action ;
6.  le serveur valide les actions ;
7.  les deux clients reçoivent des états cohérents ;
8.  la partie se termine et les deux clients constatent le même
    résultat.

### Priorité 5 -- Client graphique et configuration

Selon les besoins de maintenance :

-   tests des transformations de coordonnées et du redimensionnement ;
-   tests des interactions du menu ;
-   tests de fermeture et de libération des ressources ;
-   tests de validation des différentes sections de configuration ;
-   tests de démarrage du client avec configuration invalide ou
    ressources manquantes.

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

La partie réseau est en revanche encore testée au niveau de ses briques
: désérialisation, sérialisation, séquences et états de connexion.
L'archive ne contient pas de tests d'un serveur WebSocket opérationnel
ni de parties multijoueurs complètes entre deux clients.

La prochaine grande étape de la stratégie de tests est donc de passer
des tests de composants réseau aux tests d'intégration du serveur
autoritaire, puis aux tests de bout en bout avec deux clients.

**Ce document décrit la couverture visible dans l'archive `tests.zip`.
Il ne certifie pas que les tests passent : cette vérification nécessite
le dépôt complet, ses dépendances et l'exécution de pytest.**

**Manques identifiés lors de la migration documentaire :** pas de tests de contrat du protocole (`tests/commun/test_messages.py`, `test_protocole.py`) ; pas de test de `GestionnaireRessources` ; pas de test de `definir_pause` ni de `PrivilegeRefuse` pour le mode triche ; pas de test de salons (composant non implémenté). Suivi : `development/roadmap.md` et `development/status.md`.
