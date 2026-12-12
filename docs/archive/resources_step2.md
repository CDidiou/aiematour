# AieMaTour --- Spécification technique de l'étape 2

## Gestionnaire central des ressources

**Document de spécification d'implémentation**

-   Projet : AieMaTour
-   Domaine : Architecture client / Gestion des ressources
-   Étape : 2 --- Gestionnaire central
-   Document de conception associé :
    [`../resources/architecture.md`](../resources/architecture.md)
-   Document de suivi associé : [`../resources/resource_suivi.md`](../resources/resource_suivi.md)
-   Statut : Spécification de référence pour l'implémentation de l'étape
    2

------------------------------------------------------------------------

## 1. Objectif et périmètre

L'étape 2 consiste à implémenter un gestionnaire central qui fournit aux
clients AieMaTour un accès uniforme aux ressources définies dans le
thème actif, sans exposer leurs chemins physiques ni les détails de leur
chargement.

Le projet conserve son architecture graphique hybride :

-   le menu est une application Tkinter ;
-   le jeu est une application Pygame ;
-   le menu et le jeu sont lancés dans des processus distincts ;
-   chaque processus possède sa propre instance du gestionnaire et ses
    propres objets graphiques.

Le gestionnaire doit donc adapter le chargement au contexte graphique,
sans tenter de partager des objets entre Tkinter et Pygame.

### 1.1 Inclus dans l'étape

-   création de `resources/chargeur.py` ;
-   création de `resources/gestionnaire.py` ;
-   intégration du modèle `Theme` et du chargement TOML existants ;
-   chargement à la demande des images et des polices ;
-   chargement à la demande des effets sonores et de la musique dans le
    contexte Pygame ;
-   caches séparés par catégorie ;
-   préchargement explicite ;
-   gestion explicite des erreurs et des ressources facultatives ;
-   fermeture idempotente et libération des références détenues ;
-   tests unitaires et tests d'intégration ciblés.

### 1.2 Hors périmètre

L'étape 2 ne doit pas :

-   modifier les règles métier ou le gameplay ;
-   refondre `menu.py`, `jeu.py` ou `affichage.py` ;
-   remplacer Tkinter ou Pygame ;
-   modifier le mécanisme de lancement des processus ;
-   introduire un chargement asynchrone ou multithread ;
-   installer automatiquement des polices sur le système ;
-   ajouter Pillow comme dépendance obligatoire ;
-   créer un nouveau thème ou réaliser la migration complète des
    interfaces ;
-   modifier la configuration générale au-delà de ce qui serait
    strictement indispensable et validé séparément.

L'intégration progressive dans le menu et le jeu reste l'objet des
étapes 3 et 4.

------------------------------------------------------------------------

## 2. État initial à respecter

L'étape 1 fournit déjà les éléments suivants :

-   `theme.py` contient les modèles Pydantic du thème ;
-   `chargeur_theme.py` lit le TOML, valide le thème et résout les
    références de ressources ;
-   les chemins sont contrôlés afin d'empêcher les sorties du répertoire
    racine, y compris via les liens symboliques ;
-   les six images de personnages sont obligatoires ;
-   les ressources facultatives peuvent être absentes ;
-   les mappings des ressources sont immuables ;
-   les couleurs sont représentées par `CouleurHex`, avec conversion
    `.rgb` centralisée.

Le gestionnaire doit réutiliser ces éléments. Il ne doit pas
réimplémenter la lecture TOML, la validation Pydantic ou la sécurité des
chemins.

Le thème classique actuel référence notamment :

-   les images obligatoires des six personnages ;
-   les polices `normale` et `titre`, sous forme de chemins TTF ;
-   `musique_jeu` ;
-   `victoire`.

Les références actuelles ne déclarent pas d'images spécifiques au menu.
Le gestionnaire ne doit donc pas rendre obligatoires des ressources
d'interface qui ne figurent pas dans le thème.

------------------------------------------------------------------------

## 3. Architecture des modules

### 3.1 `theme.py`

Responsabilités conservées :

-   définir les modèles de données du thème ;
-   valider les valeurs et les références déclarées ;
-   exposer les couleurs et les mappings immuables ;
-   fournir les chemins résolus par le chargeur de thème.

Aucun chargement d'objet Tkinter ou Pygame ne doit être ajouté dans ce
module.

### 3.2 `chargeur_theme.py`

Responsabilités conservées :

-   localiser le fichier TOML du thème ;
-   lire et valider le contenu ;
-   résoudre les chemins des ressources ;
-   vérifier les contraintes de sécurité et d'existence déjà définies.

Ce module reste indépendant des contextes graphiques.

### 3.3 `chargeur.py`

Ce module réalise le chargement physique des fichiers. Il ne décide pas
du thème actif, ne gère pas de cache global et ne porte pas le cycle de
vie de l'application.

Il fournit des fonctions ou une classe de chargement spécialisées par
type de ressource et par contexte.

Responsabilités :

-   ouvrir et décoder une image dans le format attendu par le contexte ;
-   créer une police utilisable par le contexte ;
-   charger les effets sonores et la musique pour Pygame ;
-   traduire les erreurs de bibliothèque ou de fichier en erreurs
    explicites du domaine ressources.

### 3.4 `gestionnaire.py`

Ce module est la façade publique utilisée par les clients.

Responsabilités :

-   charger le thème une seule fois à l'initialisation ;
-   exposer le thème validé ;
-   fournir les accès `images`, `polices` et `sons` ;
-   effectuer le chargement différé ;
-   gérer les caches propres à l'instance ;
-   proposer le préchargement ;
-   gérer les erreurs et la fermeture.

Le gestionnaire ne doit pas contenir de code de dessin ni de logique
métier.

------------------------------------------------------------------------

## 4. Contextes graphiques

### 4.1 Énumération

Définir une énumération explicite, par exemple :

``` python
from enum import Enum


class ContexteGraphique(Enum):
    TKINTER = "tkinter"
    PYGAME = "pygame"
```

Le contexte est obligatoire à la création du gestionnaire. Il ne doit
pas être déduit implicitement de l'état global des bibliothèques.

### 4.2 Règles par contexte

  Catégorie        Contexte Tkinter       Contexte Pygame
  ---------------- ---------------------- ----------------------------------
  Images           `tkinter.PhotoImage`   `pygame.Surface`
  Polices          `tkinter.font.Font`    `pygame.font.Font`
  Effets sonores   Non pris en charge     `pygame.mixer.Sound`
  Musique          Non prise en charge    API `pygame.mixer.music`
  Couleurs         Valeur hexadécimale    Propriété `.rgb` de `CouleurHex`

Une demande de son ou de musique depuis un gestionnaire Tkinter doit
produire une erreur explicite de contexte non pris en charge. Elle ne
doit pas renvoyer silencieusement `None`, un objet neutre ou un faux
son.

### 4.3 Initialisation des bibliothèques

Le chargement physique d'une ressource graphique ne doit avoir lieu
qu'après l'initialisation du contexte qui la prend en charge :

-   Tkinter : une fenêtre racine / un interpréteur Tcl-Tk doit exister
    avant la création de `PhotoImage` ou de polices Tk ;
-   Pygame : les modules nécessaires doivent être initialisés avant le
    chargement correspondant ;
-   Pygame font : `pygame.font` doit être initialisé ;
-   Pygame audio : le mixer doit être initialisé avant les sons.

Le gestionnaire peut charger et valider le modèle de thème avant
l'initialisation graphique, mais il ne doit pas créer prématurément des
objets dépendants de Tkinter ou Pygame.

Le gestionnaire Tkinter reçoit ou connaît la racine Tk nécessaire à la
création des objets Tk. Il ne crée pas une seconde racine de sa propre
initiative.

------------------------------------------------------------------------

## 5. API publique attendue

### 5.1 Construction

L'API de construction doit rendre explicites le répertoire des
ressources, le nom du thème et le contexte graphique.

Signature indicative :

``` python
GestionnaireRessources(
    dossier_ressources,
    nom_theme,
    contexte,
    *,
    racine_tk=None,
)
```

Contraintes :

-   `dossier_ressources` correspond au répertoire racine transmis par la
    configuration ;
-   `nom_theme` est transmis au chargeur de thème existant ;
-   `contexte` est une valeur de `ContexteGraphique` ;
-   `racine_tk` est obligatoire pour le contexte Tkinter et interdit ou
    ignoré explicitement pour Pygame ;
-   la construction échoue clairement si les arguments sont incohérents.

Le nom exact des paramètres peut être ajusté à la convention du projet,
mais les informations doivent rester explicites.

### 5.2 Accès au thème

``` python
ressources.theme
```

Retourne le modèle `Theme` validé. Cet accès ne charge pas les objets
physiques des ressources.

### 5.3 Accès aux catégories

Interface souhaitée :

``` python
image = ressources.images["archer"]
police = ressources.polices["normale"]
son = ressources.sons["victoire"]
```

Les propriétés de catégorie offrent une interface de type mapping en
lecture :

-   `__getitem__(nom)` : retourne la ressource, en la chargeant si
    nécessaire ;
-   `__contains__(nom)` : indique si le nom logique est déclaré dans le
    thème, sans charger le fichier ;
-   `keys()` : expose les noms logiques déclarés ;
-   une demande portant sur un nom inconnu déclenche une erreur
    explicite.

Les mappings exposés ne doivent pas permettre de modifier le thème ni
les déclarations de ressources.

La propriété `sons` existe dans l'API commune, mais l'accès à une
ressource sonore depuis le contexte Tkinter déclenche l'erreur de
contexte non pris en charge décrite au chapitre 4.

### 5.4 Préchargement

Prévoir une méthode explicite :

``` python
ressources.precharger(
    images=("golem", "archer"),
    polices=("normale",),
    sons=("victoire",),
)
```

Les catégories non prises en charge dans le contexte courant doivent
être refusées explicitement si elles sont demandées.

Le préchargement doit utiliser exactement les mêmes fonctions de
chargement et les mêmes caches que l'accès individuel. Il ne doit jamais
créer de doublon.

### 5.5 Fermeture et état

API attendue :

``` python
ressources.fermer()
ressources.est_ferme
```

La fermeture est idempotente. Après fermeture, tout nouvel accès
nécessitant une ressource doit échouer avec une erreur dédiée et
documentée.

------------------------------------------------------------------------

## 6. Chargement des images

### 6.1 Pygame

Le chargeur Pygame doit :

-   utiliser le chemin résolu fourni par le thème ;
-   charger l'image avec les API Pygame adaptées ;
-   retourner une `pygame.Surface` ;
-   ne pas effectuer de redimensionnement implicite ;
-   ne pas effectuer de conversion dépendant de l'écran si le contexte
    d'affichage n'est pas prêt.

Une conversion de surface (`convert()` ou `convert_alpha()`) ne peut
être réalisée que lorsque l'affichage Pygame est initialisé. Si le
gestionnaire est utilisé avant cette étape, le chargement doit rester
valide sans conversion ou échouer de façon documentée si le choix
technique retenu l'exige.

Le chargeur ne modifie pas les dimensions de l'image. Le
redimensionnement relève de l'appelant ou d'une future fonctionnalité
explicitement paramétrée.

### 6.2 Tkinter

Le chargeur Tkinter doit :

-   utiliser `tkinter.PhotoImage` avec la racine Tcl-Tk associée au
    gestionnaire ;
-   conserver les références Python aux objets image pendant leur
    utilisation ;
-   prendre en charge les formats réellement gérés par la version Tk
    utilisée, notamment PNG avec Tk 8.6+ ;
-   produire une erreur explicite si le format ou le fichier n'est pas
    pris en charge.

Pillow n'est pas une dépendance obligatoire de cette étape. Il pourra
être ajouté ultérieurement comme dépendance optionnelle si un besoin
réel de conversion, de redimensionnement ou de prise en charge de
formats supplémentaires apparaît.

### 6.3 Images obligatoires et facultatives

Les six images de personnages sont obligatoires et déjà contrôlées par
l'étape 1. Leur échec de décodage au moment du chargement doit produire
une erreur explicite.

Une image facultative absente ou illisible doit produire un
avertissement et une erreur de chargement exploitable par l'appelant. Le
gestionnaire ne doit pas inventer une image de remplacement ni mettre en
cache un objet invalide.

------------------------------------------------------------------------

## 7. Chargement des polices

### 7.1 Pygame : fichiers TTF

Dans le contexte Pygame :

-   les noms logiques du thème (`normale`, `titre`, etc.) pointent vers
    des fichiers de polices ;
-   le chargeur utilise `pygame.font.Font(chemin, taille)` ;
-   la taille est un paramètre de chargement et fait partie de la clé de
    cache ;
-   les demandes de tailles différentes produisent des entrées de cache
    distinctes.

Exemple :

``` python
police = ressources.polices["normale", 20]
```

L'interface exacte peut être un mapping avec méthode dédiée si un tuple
comme clé n'est pas suffisamment lisible. Dans tous les cas, la taille
doit être explicite et intégrée à la clé de cache.

### 7.2 Tkinter : familles système

Tkinter ne charge pas directement un fichier TTF à partir d'un chemin de
la même manière que Pygame. `tkinter.font.Font` attend notamment un nom
de famille disponible dans l'environnement système.

Par conséquent :

-   le chemin TTF existant dans `[polices]` reste la référence utilisée
    par Pygame ;
-   Tkinter utilise une famille système configurée ou une famille de
    repli ;
-   le gestionnaire ne tente pas de charger le fichier TTF du thème dans
    Tkinter ;
-   aucune installation de police sur le système n'est réalisée
    automatiquement.

Pour rendre cette correspondance explicite et propre aux thèmes, ajouter
au modèle et au TOML une section facultative dédiée, par exemple :

``` toml
[polices_systeme]
normale = "Arial"
titre = "Calibri"
```

Cette section est facultative pour préserver la compatibilité avec les
thèmes existants. En son absence, le chargeur Tkinter utilise des
familles de repli configurées dans le code (par exemple `TkDefaultFont`
ou `TkHeadingFont`) et disponibles dans Tk.

Les noms indiqués sont des familles, pas des chemins. Le gestionnaire
doit gérer proprement une famille indisponible : journaliser un
avertissement et utiliser la famille de repli prévue. Il ne doit pas
échouer au démarrage du menu pour la seule absence d'une famille
facultative.

La validation de cette nouvelle section doit respecter les principes de
`theme.py` : types stricts, mapping immuable, refus des champs inconnus
et compatibilité avec les fichiers TOML qui ne la déclarent pas.

### 7.3 Paramètres de police

Le cache des polices doit tenir compte de tous les paramètres qui
influencent l'objet retourné :

-   nom logique ;
-   chemin ou famille résolue ;
-   contexte ;
-   taille ;
-   gras / italique si ces options sont exposées.

Ne pas ajouter des options de style qui ne sont pas nécessaires à
l'usage actuel. L'API minimale doit au moins prendre en charge la
taille.

------------------------------------------------------------------------

## 8. Chargement audio --- Pygame uniquement

### 8.1 Effets sonores

Les effets sonores sont chargés sous forme de `pygame.mixer.Sound`.

Le chargement nécessite un mixer initialisé. Une demande prématurée doit
produire une erreur explicite indiquant que le contexte audio n'est pas
prêt.

Les objets `Sound` sont conservés dans le cache des effets sonores.

### 8.2 Musique

La musique Pygame utilise l'API globale `pygame.mixer.music`, qui ne
fonctionne pas comme un objet `pygame.mixer.Sound` indépendant.

La musique doit donc être traitée séparément des effets sonores :

-   ne pas placer un objet musique fictif dans le cache des `Sound` ;
-   prévoir une méthode dédiée, par exemple `charger_musique(nom)` ou un
    accès spécialisé ;
-   conserver le chemin validé et, si nécessaire, l'identité de la
    musique chargée ;
-   documenter que le canal `pygame.mixer.music` est global au processus
    Pygame.

La lecture, la pause, la reprise et le volume de la musique peuvent
rester pilotés par l'application. L'étape 2 doit au minimum centraliser
la résolution et le chargement du fichier, sans imposer une refonte du
contrôleur audio.

### 8.3 Contexte Tkinter

Le gestionnaire Tkinter ne charge aucun son. Une demande de son ou de
musique dans ce contexte doit lever une exception de contexte non pris
en charge.

------------------------------------------------------------------------

## 9. Caches

### 9.1 Principe

Les caches sont propres à chaque instance du gestionnaire. Aucun cache
global partagé entre processus ne doit être créé.

Caches logiques :

-   images ;
-   polices ;
-   effets sonores ;
-   référence / état de musique si la musique est prise en charge.

### 9.2 Clés de cache

La clé doit inclure le chemin physique résolu et les paramètres qui
influencent le résultat.

Exemples :

-   image : chemin résolu et paramètres de transformation éventuels ;
    aucun paramètre de transformation n'est requis dans la première
    version ;
-   police Pygame : chemin résolu et taille ;
-   police Tkinter : famille résolue, taille et options de style prises
    en charge ;
-   son : chemin résolu.

Le contexte est fixé par l'instance. Il peut être inclus dans les clés
internes par explicitation, mais il ne faut pas créer un cache global
commun aux contextes.

Deux noms logiques pointant vers le même fichier et les mêmes paramètres
peuvent partager le même objet dans une instance donnée.

### 9.3 Garanties

-   Une ressource identique demandée deux fois avec les mêmes paramètres
    retourne le même objet en cache.
-   Une ressource demandée avec des paramètres différents possède une
    entrée distincte.
-   Un échec de chargement ne crée aucune entrée de cache.
-   Aucun mécanisme d'éviction automatique n'est requis.
-   Les caches sont vidés à la fermeture du gestionnaire.

------------------------------------------------------------------------

## 10. Erreurs et journalisation

Définir une hiérarchie d'exceptions dédiée, par exemple :

-   `ErreurRessource` : erreur générale ;
-   `RessourceInconnueError` : nom logique non déclaré ;
-   `RessourceIndisponibleError` : fichier absent ou illisible au
    chargement ;
-   `ContexteRessourceIncompatibleError` : catégorie non disponible dans
    le contexte ;
-   `GestionnaireFermeError` : utilisation après fermeture ;
-   `ContexteGraphiqueNonInitialiseError` : bibliothèque ou composant
    requis non initialisé.

Les noms peuvent être adaptés aux conventions existantes, mais les cas
doivent être distinguables et testables.

Chaque erreur doit inclure autant que possible :

-   la catégorie de ressource ;
-   le nom logique ;
-   le chemin résolu, s'il existe ;
-   le contexte graphique ;
-   la cause initiale via le chaînage d'exception.

La journalisation utilise le mécanisme de logging déjà adopté par le
projet. Le chargeur ne doit pas configurer le système global de
journalisation.

Les ressources facultatives absentes doivent générer un avertissement,
sans transformer une absence attendue en erreur silencieuse.

------------------------------------------------------------------------

## 11. Cycle de vie

### 11.1 Menu Tkinter

Le gestionnaire du menu est créé dans le processus Tkinter et associé à
sa racine.

Lorsque le menu lance le jeu avec le mécanisme de processus existant et
se masque temporairement, son gestionnaire reste actif. Il ne doit pas
être fermé lors de `withdraw()`.

À la fermeture définitive du menu :

1.  arrêter la boucle Tkinter ;
2.  détruire les widgets qui utilisent les images et les polices ;
3.  fermer le gestionnaire ;
4.  supprimer les références conservées par l'application ;
5.  détruire la racine Tk.

Les objets `PhotoImage` et les polices Tk doivent être libérés avant la
destruction de l'interpréteur Tcl-Tk.

### 11.2 Jeu Pygame

Le gestionnaire du jeu est créé dans le processus Pygame.

Ordre général :

1.  lire la configuration ;
2.  charger et valider le thème ;
3.  initialiser Pygame ;
4.  initialiser la fenêtre et les composants nécessaires ;
5.  initialiser le mixer si l'audio est requis ;
6.  créer le gestionnaire ou finaliser son initialisation graphique ;
7.  précharger les ressources nécessaires ;
8.  démarrer la session et la boucle de jeu.

L'implémentation doit permettre de charger le modèle du thème avant
Pygame, mais différer tout objet physique jusqu'à ce que son contexte
soit prêt.

À la fermeture :

1.  arrêter la boucle de jeu ;
2.  terminer la session ;
3.  arrêter les sons / la musique gérés par l'application ;
4.  fermer le gestionnaire ;
5.  libérer les autres références graphiques ;
6.  appeler `pygame.quit()`.

Le gestionnaire ne doit pas appeler `pygame.quit()` lui-même : la
fermeture globale de Pygame appartient au processus applicatif.

### 11.3 Méthode `fermer()`

`fermer()` doit :

-   être idempotente ;
-   empêcher tout nouveau chargement ;
-   arrêter ou décharger uniquement les ressources audio dont le
    gestionnaire a la responsabilité ;
-   supprimer les références de ses caches ;
-   libérer les polices Tk dans le bon ordre lorsque cela est possible ;
-   ne pas détruire la racine Tk ;
-   ne pas appeler `pygame.quit()` ni arrêter globalement le mixer ;
-   poursuivre le nettoyage des autres catégories si une opération de
    nettoyage échoue ;
-   journaliser les erreurs de nettoyage.

`vider_cache(categorie)` peut être proposé pour les besoins ciblés, mais
ne doit pas libérer une ressource encore utilisée par un composant
applicatif. La première version peut limiter cette méthode à la
suppression des références détenues par le gestionnaire.

Après `fermer()`, `est_ferme` vaut `True` et tout nouvel accès aux
ressources est refusé.

------------------------------------------------------------------------

## 12. Tests à réaliser

Les tests unitaires doivent être isolés des véritables ressources
graphiques autant que possible, en utilisant des doubles ou mocks pour
les appels Tkinter et Pygame. Des tests d'intégration ciblés complètent
cette couverture lorsque les bibliothèques et leur environnement sont
disponibles.

### 12.1 Construction et thème

-   création avec un thème valide ;
-   conservation du thème validé ;
-   refus d'un contexte invalide ;
-   refus d'une racine Tk absente en contexte Tkinter ;
-   absence de chargement physique pendant la seule lecture de `theme` ;
-   propagation claire des erreurs du chargeur de thème.

### 12.2 Images

-   chargement d'une image Pygame ;
-   chargement d'une image Tkinter ;
-   réutilisation de l'objet mis en cache ;
-   deux tailles / transformations distinctes si une transformation est
    ultérieurement prise en charge ;
-   nom logique inconnu ;
-   fichier devenu illisible après validation du thème ;
-   erreur de contexte ou de bibliothèque non initialisée ;
-   aucune entrée de cache après un échec.

### 12.3 Polices

-   chargement d'une police TTF dans Pygame ;
-   distinction des tailles dans le cache ;
-   chargement d'une famille système dans Tkinter ;
-   fonctionnement sans section `[polices_systeme]` ;
-   repli si une famille déclarée n'est pas disponible ;
-   refus de traiter un chemin TTF comme une famille Tkinter ;
-   aucune entrée de cache après un échec.

### 12.4 Sons et musique

-   chargement d'un effet sonore avec mixer initialisé ;
-   refus explicite si le mixer n'est pas initialisé ;
-   réutilisation du son en cache ;
-   refus des sons dans le contexte Tkinter ;
-   séparation du traitement musique / effets sonores ;
-   arrêt ou déchargement des ressources audio possédées lors de la
    fermeture.

### 12.5 Cache et préchargement

-   deux accès identiques retournent le même objet ;
-   deux paramètres de police différents créent des entrées distinctes ;
-   deux noms logiques vers le même fichier peuvent réutiliser la même
    entrée ;
-   le préchargement alimente le cache ;
-   le préchargement ne charge pas deux fois une ressource déjà présente
    ;
-   les caches de deux gestionnaires sont indépendants.

### 12.6 Cycle de vie et erreurs

-   fermeture normale ;
-   appels répétés à `fermer()` ;
-   vidage des caches ;
-   refus d'accès après fermeture ;
-   nettoyage poursuivi malgré une erreur dans une catégorie ;
-   aucune destruction de la racine Tk ;
-   aucun appel à `pygame.quit()` depuis le gestionnaire ;
-   aucune ressource graphique partagée entre instances.

------------------------------------------------------------------------

## 13. Critères d'acceptation

L'étape 2 est considérée comme terminée lorsque les conditions suivantes
sont toutes remplies :

1.  `chargeur.py` charge les images et polices selon le contexte et les
    sons dans le contexte Pygame.
2.  `gestionnaire.py` expose le thème, les catégories de ressources, le
    préchargement et la fermeture.
3.  Le chargement physique est différé jusqu'à la première demande ou au
    préchargement explicite.
4.  Les ressources chargées sont mises en cache avec des clés tenant
    compte des paramètres pertinents.
5.  Les contextes Tkinter et Pygame ne partagent aucun objet graphique.
6.  Les polices Tkinter utilisent des familles système et non les
    chemins TTF du thème.
7.  Le contexte Tkinter refuse explicitement les accès audio.
8.  La musique Pygame est distinguée des effets `pygame.mixer.Sound`.
9.  Les erreurs de ressource, de contexte et de cycle de vie sont
    explicites et testées.
10. La fermeture est idempotente et respecte le cycle de vie de Tkinter
    et Pygame.
11. Les tests unitaires et d'intégration ciblés passent.
12. Les étapes 3 et 4 peuvent intégrer le gestionnaire sans devoir
    réécrire son API publique.

------------------------------------------------------------------------

## 14. Ordre d'implémentation recommandé

1.  Définir les exceptions et `ContexteGraphique`.
2.  Définir les interfaces internes de chargement.
3.  Implémenter les images Pygame et Tkinter.
4.  Implémenter les polices Pygame et Tkinter, avec la correspondance
    facultative des familles système.
5.  Implémenter les effets sonores Pygame et le traitement distinct de
    la musique.
6.  Implémenter les mappings paresseux et les caches.
7.  Implémenter le préchargement.
8.  Implémenter `vider_cache()`, `fermer()` et `est_ferme`.
9.  Ajouter les tests unitaires au fur et à mesure.
10. Ajouter les tests d'intégration des contextes lorsque
    l'environnement le permet.
11. Mettre à jour `../resources/architecture.md` si une décision
    d'implémentation diffère de cette spécification.
12. Mettre à jour `../resources/resource_suivi.md` uniquement après vérification
    effective du code et des tests.

**Règle de validation :** aucune tâche ne doit être cochée dans le suivi
sur la seule base de l'écriture de cette spécification. Les cases ne
seront mises à jour qu'après implémentation et exécution des tests
correspondants.
