# AieMaTour — Architecture de gestion des ressources côté client

**Document de conception technique**

> Le suivi de l’avancement et la feuille de route opérationnelle sont maintenus dans [`resource_suivi.md`](resource_suivi.md).

- Projet : AieMaTour
- Domaine : Architecture client / Gestion des ressources
- Statut : Référence de conception
- Approche : Évolution progressive de l'existant

---

## 1. Objectifs

L'objectif est de mettre en place une architecture centralisée de gestion des ressources côté client.

Cette architecture doit permettre de dissocier les ressources graphiques et sonores du code applicatif, tout en facilitant la personnalisation de l'apparence du jeu.

La gestion des ressources doit couvrir l'ensemble de l'application :

- Interface du menu (Tkinter).
- Interface de jeu (Pygame).
- Images et illustrations.
- Polices de caractères.
- Sons et musiques.
- Thèmes graphiques.

### 1.1. Principes directeurs

L'architecture devra respecter les principes suivants :

1. Centraliser le chargement et l'accès aux ressources.
2. Séparer les données visuelles de la logique métier.
3. Permettre de changer de thème sans modifier le code du jeu.
4. Éviter les chargements répétés grâce à des mécanismes de cache.
5. Valider les fichiers de configuration et les ressources référencées.
6. Conserver une séparation entre le client et le serveur.
7. Préserver l'architecture existante et privilégier une migration progressive.
8. Assurer la compatibilité avec une future distribution PyInstaller.

## 2. Décisions architecturales

Les choix suivants sont retenus :

| Sujet | Décision |
|---|---|
| Périmètre | Ensemble de l'application |
| Interface graphique | Tkinter et Pygame |
| Format de configuration générale | YAML |
| Format des thèmes | TOML |
| Validation des modèles | Pydantic |
| Gestion des images | Pygame |
| Gestion des sons | Pygame |
| Gestion des polices | Pygame et Tkinter selon l'interface |
| Architecture | Gestionnaire central de ressources |
| Développement | Progressif, sans refonte générale |

### 2.1. Séparation configuration / thème

Deux niveaux de configuration sont distingués.

**Configuration générale : `config_app.yaml`**

Elle contient les paramètres de fonctionnement de l'application :

- Répertoire racine des ressources (`resources.subdir`).
- Nom du thème actif (`affichage.theme`).
- Mode de fenêtre (`windowed`, `fullscreen` ou `borderless`).
- Largeur et hauteur de la fenêtre.
- Autorisation du redimensionnement.

La résolution logique du terrain reste gérée par le moteur et `resolution.py` ;
elle ne doit pas être confondue avec la taille de la fenêtre.

Exemple de structure retenue :

```yaml
resources:
  subdir: resources

display:
  theme: classic
  window:
    mode: windowed
    width: 500
    height: 900
    resizable: true
```

**Configuration visuelle : `resources/themes/*.toml`**

Elle contient les caractéristiques visuelles et les références aux ressources :

- Couleurs.
- Effets graphiques.
- Polices.
- Images.
- Sons.

Le thème ne doit pas contenir de paramètres liés aux règles métier ou au gameplay.

Par exemple, les dégâts d'une tour, sa portée ou sa vitesse ne sont pas des propriétés du thème.

### 2.2. Contrat du gestionnaire central

`GestionnaireRessources` reçoit le répertoire racine `resources/`, le nom du
thème et deux adaptateurs injectés (`AdaptateurGraphique` et
`AdaptateurAudio`). Il charge et valide le thème, construit le
`ChargeurRessources`, possède les adaptateurs et centralise les caches. Une
instance d'adaptateur ne doit pas être partagée entre plusieurs gestionnaires.

L'accès public s'effectue par les méthodes suivantes :

| Méthode | Résultat / règle |
|---|---|
| `image(nom)` | Image mise en cache par nom logique. |
| `police(nom, taille)` | Police mise en cache par couple `(nom, taille)`. |
| `son(nom)` | Son mis en cache par nom logique. |
| `precharger(categorie, noms)` | Précharge les catégories `images`, `polices` ou `sons`. |
| `fermer()` | Arrête les sons, ferme les adaptateurs et vide les caches. |

Le préchargement des polices accepte `taille_police` (16 par défaut). Les noms
non déclarés dans le thème sont ignorés pendant le préchargement ; une erreur
de chargement d'une ressource déclarée conserve le comportement du chargeur.
La fermeture est idempotente. Chaque opération de nettoyage est indépendante :
une erreur est journalisée sans empêcher les autres opérations ni le vidage
des caches. Tout accès ou préchargement après fermeture déclenche
`GestionnaireFermeError`.

Les caches sont détenus exclusivement par le gestionnaire ;
`ChargeurRessources` ne conserve aucun objet chargé.

## 3. Organisation des ressources

### 3.1. Arborescence existante

Le projet dispose déjà d'une organisation de ressources :

```text
resources/
├── images/
│   ├── decors/
│   ├── interface/
│   └── personnages/
│
├── polices/
│
├── sounds/
│   ├── effects/
│   └── musics/
│
└── themes/
    └── classic.toml
```

Cette organisation est conservée.

### 3.2. Organisation cible du code

Un nouveau package sera introduit :

```text
src/aiematour/
│
├── resources/
│   ├── __init__.py
│   ├── theme.py
│   ├── chargeur_theme.py
│   ├── chargeur.py
│   └── gestionnaire.py
│
├── config/
│   ├── app_config.py
│   └── config_models.py
│
├── client/
│   ├── affichage.py
│   ├── controles.py
│   ├── jeu.py
│   ├── menu.py
│   └── resolution.py
│
├── commun/
│
└── server/
```

Les nouveaux modules auront les responsabilités suivantes :

| Module | Responsabilité |
|---|---|
| `theme.py` | Modèles de données et validation des thèmes |
| `chargeur_theme.py` | Lecture TOML, validation et résolution des références |
| `chargeur.py` | Chargement physique des images, polices et sons |
| `gestionnaire.py` | Centralisation et mise à disposition des ressources |

## 4. Structure d'un thème

Le thème classique constitue la première implémentation de référence.

### 4.1. Sections du fichier TOML

Le fichier `classic.toml` est organisé selon les sections suivantes :

| Section | Contenu |
|---|---|
| `[nom]` | Nom et description du thème |
| `[general]` | Couleurs générales |
| `[menu]` | Palette et options d'affichage du menu d'accueil |
| `[game]` | Éléments transverses de la vue de jeu (couleur de sélection) |
| `[game.terrain]` | Couleurs du terrain, de la rivière et des camps (`camp_a`, `camp_b`, `neutre`) |
| `[game.hud]` | Bandeau d'interface : surface, barre d'énergie, texte, taille de police |
| `[game.resultats]` | Couleurs de victoire, défaite et égalité |
| `[game.effets]` | Paramètres des effets graphiques (opacité de la portée) |
| `[polices]` | Références aux fichiers de polices |
| `[images]` | Références aux images |
| `[sons]` | Références aux sons et musiques |

### 4.2. Exemple de configuration

```toml
[nom]
valeur = "Classique"
description = "Thème original AieMaTour"

[general]
fond = "#FFFFFF"
texte = "#141414"
texte_secondaire = "#505050"

[menu]
fond = "#5AA050"
surface = "#282837"
accent = "#C846D2"
primaire = "#DC3C3C"
secondaire = "#326EE6"
texte = "#FFFFFF"
afficher_image = true
taille_titre = 26

[game]
selection = "#FFE600"

[game.terrain]
terrain = "#5AA050"
riviere = "#4696D2"
camp_a = "#326EE6"
camp_b = "#DC3C3C"
neutre = "#505050"

[game.hud]
surface = "#282837"
energie = "#C846D2"
texte = "#FFFFFF"
taille_police = 12

[game.resultats]
victoire = "#64EB82"
defaite = "#FF7373"
egalite = "#DCDCDC"

[game.effets]
portee_alpha = 45
contour_portee_alpha = 120

[polices]
normale = "polices/normale.ttf"
titre = "polices/titre.ttf"

[images]
golem = "images/personnages/golem.png"
ninja = "images/personnages/ninja.png"
archer = "images/personnages/archer.png"

[sons]
musique_menu = "sons/musiques/menu.ogg"
musique_jeu = "sons/musiques/jeu.ogg"
clic = "sons/effets/clic.wav"
victoire = "sons/effets/victoire.wav"
defaite = "sons/effets/defaite.wav"
```

Les références aux fichiers devront correspondre aux ressources réellement présentes dans le projet.

Les fichiers absents ne devront pas être considérés comme disponibles simplement parce qu'ils sont déclarés dans le TOML.

## 5. Modélisation et validation

Pydantic sera utilisé pour représenter et valider les données des thèmes.

Le modèle principal `Theme` regroupera les différentes sections :

- `NomTheme`
- `CouleursGeneral`
- `MenuTheme`
- `GameTheme`, qui regroupe `TerrainGameTheme`, `HudGameTheme`, `ResultatsGameTheme` et `EffetsGameTheme`

Les champs de couleur ont le type `CouleurHex` (conversion RGB via `.rgb`).
- Références de polices, images et sons, validées par `RessourcesTheme`.

### 5.1. Règles de validation

Les règles suivantes devront être appliquées :

**Couleurs**
- Format hexadécimal `#RRGGBB` dans les fichiers TOML.
- Validation stricte des valeurs, sans conversion implicite.
- Le type `CouleurHex` conserve la chaîne hexadécimale et expose la propriété `rgb` sous forme de tuple `(rouge, vert, bleu)` d'entiers compris entre 0 et 255.
- La conversion est centralisée dans `theme.py` ; les consommateurs Pygame utilisent `couleur.rgb` et les consommateurs Tkinter peuvent conserver la chaîne hexadécimale.
- La sérialisation Pydantic conserve le format `#RRGGBB`.

**Effets**
- Valeurs numériques contrôlées.
- Alpha compris entre 0 et 255.

**Ressources**
- Clés uniques.
- Chemins relatifs au répertoire `resources/`.
- Interdiction de sortir du répertoire autorisé.
- Vérification de l'existence des fichiers.

**Structure**
- Sections obligatoires.
- Champs inconnus refusés.
- Valeurs par défaut explicites lorsque cela est pertinent.

Les modèles seront immuables (`frozen=True`) afin d'éviter les modifications accidentelles de la configuration en cours d'exécution. Les dictionnaires de références de ressources doivent également être immuables : `frozen=True` seul ne protège pas le contenu d'un dictionnaire. Le modèle utilise donc des mappings dédiés non modifiables, tout en conservant une sérialisation vers des dictionnaires ordinaires.

### 5.2. Ressources obligatoires
Les données qui définissent l'identité visuelle du thème sont obligatoires. Les six images de personnages sont également obligatoires, à la fois dans la déclaration du thème et sur le disque. Les polices, les sons et les images décoratives restent facultatifs.

| Section TOML	| Décision	| Justification |
| --- | --- | --- |
| [nom]	| Obligatoire	| Identification du thème |
| [general]	| Obligatoire	| Couleurs fondamentales |
| [menu]	| Obligatoire	| Apparence du menu d'accueil |
| [game]	| Obligatoire	| Couleur de sélection et sous-sections de la vue de jeu |
| [game.terrain]	| Obligatoire	| Apparence du terrain et identification des camps |
| [game.hud]	| Obligatoire	| Apparence du bandeau d'interface |
| [game.resultats]	| Obligatoire	| Affichage des résultats |
| [game.effets]	| Obligatoire	| Paramètres des effets graphiques |
| [polices]	| Facultative	| Possibilité d'utiliser les polices système |
| [images]	| Obligatoire dans le modèle	| Déclaration des six images de personnages |
| [sons]	| Facultative	| Un thème peut être silencieux |

- Obligatoire : les sections `[nom]`, `[general]`, `[menu]` et `[game]` (avec ses quatre sous-sections `terrain`, `hud`, `resultats` et `effets`)
- Facultatif : les sections [polices] et [sons]. La section [images] est obligatoire et doit déclarer les six personnages.

#### Images

Les six personnages sont :
- golem
- ninja
- archer
- dragon
- pirate
- mage
Le moteur utilise leurs images pour représenter les unités et les cartes de sélection.
Ces six images sont indispensables au fonctionnement normal du jeu.

En revanche, les images de décor et d'interface sont facultatives.

- Les six images de personnages doivent être déclarées dans chaque thème et les fichiers doivent exister.
- L'absence d'une déclaration ou du fichier d'un personnage bloque le chargement du thème.
- Les images décoratives sont facultatives.
- Les images d'interface sont facultatives.
- Une image facultative absente utilise une solution de remplacement.
- Une image obligatoire absente entraîne une erreur explicite.

#### Police

Facultatif.
- Tkinter sait utiliser les polices installées sur le système.
- Pygame sait utiliser sa police par défaut.
- Un thème peut vouloir conserver une apparence très simple.
- Cela facilite la création de thèmes personnalisés.

| Clé	| Usage	| Remplacement |
| --- | --- | --- |
| normale	| Textes courants	| Police système |
| titre	| Titres et éléments importants	| Police système en gras |

Si une police déclarée est absente ou illisible, le gestionnaire devra avertir et utiliser la police de remplacement.

#### Son

Facultatif
| Clé	| Usage	| Obligatoire |
| --- | --- | --- |
| musique_menu	| Musique du menu	| Non |
| musique_jeu	| Musique du jeu	| Non |
| clic	| Interaction	| Non |
| victoire	| Résultat de victoire	| Non |
| defaite	| Résultat de défaite	| Non |

Un thème sans section [sons] doit fonctionner normalement.
Un thème avec une section [sons] vide doit également fonctionner.
Si un son est absent, l'application continue sans jouer ce son.

### 5.3 Règles de validation des ressources

3 niveaux de comportement:
| Situation	| Comportement |
| --- | --- |
| Ressource obligatoire absente	| Erreur bloquante |
| Ressource facultative absente	| Avertissement et remplacement |
| Ressource facultative non déclarée	| Aucun avertissement |

Il faut également distinguer deux contrôles :
1. La validation du TOML : structure, types, chemins et clés.
2. La validation physique : existence et lisibilité des fichiers.
Une image présente mais illisible doit être considérée comme indisponible, exactement comme une image absente.

Pour les ressources obligatoires, cela doit bloquer le démarrage du jeu avec un message explicite.
Pour les ressources facultatives, cela doit déclencher le remplacement prévu.


## 6. Chargement des thèmes

Le module `chargeur_theme.py` aura pour mission de charger un thème à partir de son nom.

Exemple d'utilisation :

```python
theme = charger_theme(
    dossier_ressources,
    "classic",
)
```

### 6.1. Séquence de chargement

1. Récupération du nom du thème depuis la configuration générale.
2. Vérification du nom du fichier.
3. Localisation du fichier TOML.
4. Lecture du fichier.
5. Validation des données avec Pydantic.
6. Vérification des chemins des ressources.
7. Vérification de la présence des fichiers.
8. Mise à disposition du modèle `Theme`.

Les erreurs de structure ou de validation devront être remontées clairement.

Les ressources facultatives manquantes pourront initialement produire des avertissements. L'absence d'une des six images de personnages obligatoires bloque le chargement.

### 6.2. Tests des noms et de la localisation des thèmes

Les noms de thèmes doivent respecter une convention stricte :

- Caractères ASCII alphanumériques.
- Tirets et underscores autorisés.
- Aucun espace.
- Aucun séparateur de chemin.
- Aucune extension de fichier dans le nom.

Les tests devront vérifier les noms valides, les noms vides, les caractères interdits et les tentatives de traversée de répertoires.

Le fichier TOML du thème devra également être situé physiquement dans le répertoire `resources/themes`, sans possibilité de sortir de cette racine par un lien symbolique. Le répertoire `resources/themes` lui-même ne doit pas être un lien symbolique.

Pour les ressources, les liens symboliques internes à `resources/` sont autorisés si leur cible résolue reste dans cette racine. Tout lien symbolique dont la cible sort de `resources/` est refusé. Les chemins sont contrôlés avant normalisation : les segments vides, `.` et `..`, les chemins absolus, les séparateurs Windows, les deux-points et les caractères NUL sont interdits.

### 6.3. Tests de lecture TOML

Les tests devront couvrir :

- Un fichier TOML valide.
- Un fichier vide.
- Un fichier syntaxiquement incorrect.
- Des clés déclarées plusieurs fois.
- Des sections déclarées plusieurs fois.
- Des chaînes mal formées.
- Un fichier inaccessible.
- Un encodage invalide.

Les erreurs de syntaxe TOML devront être distinguées des erreurs de validation Pydantic.

### 6.4. Tests de validation du modèle

Les tests devront vérifier :

- L'absence de chacune des sections obligatoires.
- L'absence de champs obligatoires.
- La présence de champs inconnus.
- Les valeurs incorrectes des couleurs.
- Les valeurs numériques hors limites.
- Les types de données incorrects.
- Les sections facultatives absentes ou vides.

Les erreurs de validation devront être remontées explicitement.

### 6.5. Tests des ressources

Les tests devront vérifier :

- La présence des six images obligatoires des personnages.
- L'absence d'une image obligatoire.
- L'absence d'images facultatives.
- L'absence de polices personnalisées.
- L'absence de sons.
- Les sections de ressources absentes ou vides.

Une ressource obligatoire absente entraînera une erreur bloquante.

Une ressource facultative absente produira un avertissement sans empêcher le chargement du thème.

### 6.6. Tests de sécurité des chemins

Les tests devront couvrir :

- Les chemins relatifs valides.
- Les chemins absolus.
- Les chemins contenant `..`.
- Les chemins contenant `.`.
- Les séparateurs Windows et Unix.
- Les chemins contenant un caractère deux-points.
- Les clés de ressources invalides.
- Les liens symboliques pointant hors du répertoire autorisé (fichier et répertoire).
- Les liens symboliques internes dont la cible reste dans le répertoire autorisé.
- Les chemins intermédiaires contenant des liens symboliques.
- Un répertoire `resources/themes` remplacé par un lien symbolique.
- Un fichier TOML lié vers un fichier extérieur à `resources/themes`, même si sa cible reste dans `resources/`.

Aucune ressource située en dehors du répertoire racine autorisé ne devra être acceptée.

### 6.7. Tests d'existence des fichiers

Les tests devront distinguer :

- Les fichiers présents.
- Les fichiers absents.
- Les chemins correspondant à des répertoires.
- Les fichiers vides.

La vérification du chargeur de thème porte sur la présence physique des fichiers.

La vérification de leur contenu et de leur lisibilité sera réalisée ultérieurement par le chargeur physique des ressources.

### 6.8. Tests de journalisation

Les avertissements devront être vérifiés pour les ressources facultatives absentes.

Les messages devront identifier la catégorie, le nom logique et le chemin de la ressource concernée.

Une ressource facultative non déclarée ne devra produire aucun avertissement.

Les erreurs concernant les ressources obligatoires devront être distinguées des simples avertissements.

### 6.9. Organisation et isolation des tests

Les tests devront être indépendants du thème réel et ne jamais modifier `classic.toml`.

L'utilisation de fixtures temporaires (`tmp_path`) est recommandée pour créer les fichiers TOML et les arborescences nécessaires aux scénarios de test.

Les tests seront organisés en trois groupes :

- `test_theme.py` : validation des modèles Pydantic.
- `test_chemins_ressources.py` : validation et sécurité des chemins.
- `test_chargeur_theme.py` : lecture TOML, chargement, existence des fichiers et journalisation.

Les tests du chargement physique des images, polices et sons seront réalisés dans le cadre de l'étape 2.

## 7. Gestionnaire central des ressources

Le module `gestionnaire.py` constituera le point d'accès principal aux ressources du client.

Il devra exposer une interface simple et homogène, tout en masquant les mécanismes internes de chargement physique et de mise en cache.

Le principe retenu est celui du **chargement différé (lazy loading)** : une ressource physique n'est chargée que lorsqu'elle est effectivement demandée.

### 7.1. Interface cible

Exemple d'utilisation :

```python
ressources.theme.game.terrain.terrain

ressources.theme.game.terrain.camp_a

ressources.images["archer"]

ressources.polices["normale"]

ressources.sons["clic"]
```

Les propriétés `images`, `polices` et `sons` devront proposer une interface de type dictionnaire.

L'accès à une ressource déclenchera automatiquement son chargement si elle n'est pas encore présente dans le cache.

L'appelant ne devra pas avoir à gérer directement les chemins physiques ni les mécanismes de cache.

### 7.2. Chargement différé

Le chargement du thème et celui des ressources physiques sont deux opérations distinctes.

**Chargement immédiat :**

- Lecture du fichier TOML.
- Validation des données avec Pydantic.
- Résolution des références des ressources.
- Vérification des chemins et de l'existence des fichiers.
- Mise à disposition du modèle `Theme`.

**Chargement différé :**

- Images.
- Polices.
- Sons et musiques.

Les ressources physiques seront chargées uniquement lors de leur première demande.

La vérification initiale de l'existence des fichiers ne doit pas provoquer leur décodage ni la création des objets graphiques correspondants.

Les ressources obligatoires devront être chargées avant leur utilisation effective dans l'interface concernée. Leur absence ou leur illisibilité entraînera une erreur explicite.

### 7.3. Gestion du cache

Le gestionnaire disposera de trois caches indépendants :

- Cache des images.
- Cache des polices.
- Cache des sons.

Chaque ressource sera chargée une seule fois par instance du gestionnaire et par contexte de chargement.

Lorsqu'une ressource est demandée :

1. Vérification de sa présence dans le cache.
2. Si elle existe, retour immédiat de l'objet déjà chargé.
3. Sinon, chargement physique de la ressource.
4. Enregistrement de l'objet dans le cache.
5. Retour de l'objet chargé.

Deux demandes successives portant sur une même ressource et les mêmes paramètres de chargement devront retourner le même objet.

L'identification interne des ressources reposera sur leur type, leur chemin physique résolu et les éventuels paramètres influençant leur chargement.

Deux références logiques pointant vers le même fichier et le même contexte de chargement pourront ainsi partager un objet en cache.

Les ressources chargées resteront en mémoire jusqu'à la fermeture du gestionnaire ou à une demande explicite de libération.

Aucun mécanisme d'éviction automatique du cache ne sera implémenté dans la première version.

### 7.4. Préchargement volontaire

Le chargement différé constitue le comportement par défaut.

Le gestionnaire devra néanmoins proposer une méthode de préchargement permettant d'anticiper le chargement de certaines ressources.

Exemple :

```python
ressources.precharger(images=["golem", "archer", "dragon"])
```

Cette fonctionnalité sera notamment utilisée pour :

- Charger les images des personnages au démarrage du jeu.
- Charger les ressources nécessaires à l'affichage initial du menu.
- Préparer certaines ressources avant une séquence de jeu.

Le préchargement devra utiliser les mêmes mécanismes que le chargement à la demande et alimenter les mêmes caches.

Il ne devra pas provoquer de chargement en double.

### 7.5. Gestion des erreurs et ressources de remplacement

Le gestionnaire devra distinguer les ressources obligatoires des ressources facultatives.

**Ressources obligatoires :**

- Une ressource absente ou illisible entraîne une erreur explicite.
- L'erreur devra identifier la ressource logique et son chemin.
- Aucun objet invalide ne devra être conservé dans le cache.

**Ressources facultatives :**

- Une ressource absente ou illisible produit un avertissement.
- Une solution de remplacement adaptée à son type est utilisée.
- L'avertissement ne devra pas être répété à chaque demande.
- Une ressource facultative non déclarée ne provoque aucun avertissement.

Les solutions de remplacement seront adaptées à chaque catégorie :

- Images : image ou surface de remplacement.
- Polices : police système ou police par défaut.
- Sons : absence de lecture audio.

Les ressources de remplacement devront également être réutilisées afin d'éviter leur recréation systématique.

### 7.6. Séparation des contextes graphiques

Le gestionnaire doit respecter la séparation entre Tkinter et Pygame.

Les deux interfaces utilisent le même modèle de thème, mais créent et conservent leurs propres objets graphiques.

Les caches sont indépendants pour chaque instance du gestionnaire.

Le chargement des ressources Pygame devra respecter l'ordre d'initialisation des composants concernés :

- Initialisation de Pygame avant le chargement des polices.
- Initialisation de l'affichage avant les conversions de surfaces qui en dépendent.
- Initialisation du mixer avant le chargement des sons.

Aucun objet graphique ne devra être partagé entre les processus Tkinter et Pygame.

### 7.7. Libération des ressources

Le gestionnaire devra proposer deux mécanismes :

- `vider_cache(categorie)` : libération du contenu d'un cache donné.
- `fermer()` : fermeture du gestionnaire et libération de l'ensemble des caches.

La fermeture devra être idempotente et ne pas provoquer d'erreur si elle est appelée plusieurs fois.

Les ressources ne devront pas être libérées automatiquement pendant leur utilisation par l'application.

### 7.8. Contraintes de performance

Le fonctionnement normal du jeu ne devra jamais entraîner de lecture répétée des fichiers de ressources à chaque image affichée ou interaction.

Les opérations de chargement physique seront réalisées en dehors de la boucle de rendu lorsque cela est possible, notamment par préchargement des ressources nécessaires.

La première version utilisera un chargement synchrone, sans mécanisme de chargement multithread.

Une évolution vers un chargement asynchrone pourra être envisagée ultérieurement si des mesures de performance le justifient.

## 8. Intégration dans l'application

L'application possède deux interfaces graphiques :

- Tkinter pour le menu.
- Pygame pour le jeu.

Les deux interfaces devront utiliser le même thème, mais chacune chargera ses propres ressources dans son processus.

### 8.1. Menu Tkinter

Le menu devra utiliser le thème pour définir :

- Les couleurs de fond.
- Les couleurs des textes.
- Les couleurs des boutons.
- Les couleurs des sélections.
- Les polices.
- Les éventuelles images d'interface.

Le but est d'éviter les couleurs et les styles codés directement dans `menu.py`.

### 8.2. Jeu Pygame

Le moteur graphique devra accéder aux ressources via le gestionnaire.

Exemple :

```python
def dessiner(
    ecran,
    partie,
    choisi,
    ressources,
    resultat_action=None,
    camp=Camp.A,
):
    theme = ressources.theme

    ecran.fill(theme.game.terrain.terrain.rgb)
```

Les couleurs ne seront plus définies directement dans les fonctions de dessin.

Les images et les polices seront également récupérées auprès du gestionnaire.

### 8.3. Module de résolution

Le module `resolution.py` continuera de gérer les dimensions et les paramètres d'affichage.

La résolution et le mode plein écran restent des paramètres de configuration générale et ne doivent pas être intégrés au thème.

## 9. Gestion du cycle de vie des ressources

Le gestionnaire de ressources devra respecter le cycle de vie des interfaces graphiques et assurer une libération propre des ressources lors de leur fermeture.

Chaque processus possède sa propre instance de `GestionnaireRessources`, avec ses propres caches et objets graphiques.

Le gestionnaire est responsable des ressources qu'il charge et conserve.

### 9.1. Principes généraux

La libération des ressources devra respecter les principes suivants :

- Une ressource ne doit pas être libérée tant qu'elle est utilisée par l'interface.
- Les ressources actives doivent être arrêtées avant la fermeture de leur contexte.
- Les caches doivent être vidés lors de la fermeture du gestionnaire.
- Les références détenues par le gestionnaire doivent être supprimées.
- La fermeture doit être idempotente : plusieurs appels à `fermer()` ne doivent pas provoquer d'erreur.
- Une erreur de nettoyage ne doit pas empêcher la libération des autres catégories de ressources.
- Aucune nouvelle ressource ne pourra être chargée après la fermeture du gestionnaire.

La libération logique consiste à arrêter les ressources actives et à supprimer les références conservées par le gestionnaire.

La libération mémoire effective intervient lorsque plus aucune référence ne conserve les objets concernés.

Le gestionnaire ne garantit pas le retour immédiat de toute la mémoire au système.

### 9.2. Libération des images

**Pygame**

Les objets `pygame.Surface` ne possèdent pas de méthode de fermeture spécifique.

Leur libération repose sur la suppression des références conservées par :

- Le cache des images.
- Les structures internes du gestionnaire.
- Les éventuelles structures applicatives qui les conservent.

Les surfaces encore utilisées par l'application ne doivent pas être considérées comme immédiatement libérées.

**Tkinter**

Les objets `PhotoImage` peuvent être référencés par les widgets.

Les widgets utilisant ces images devront être détruits avant leur libération.

Les références conservées par le gestionnaire seront ensuite supprimées.

La destruction des images Tcl devra respecter l'existence de l'interpréteur Tk.

### 9.3. Libération des polices

**Pygame**

Les objets `pygame.font.Font` ne disposent pas de méthode de fermeture spécifique.

Leur libération repose sur la suppression des références conservées par le gestionnaire et l'application.

**Tkinter**

Les polices créées explicitement pourront être supprimées avec leur méthode `delete()`.

Cette opération devra intervenir après la destruction des widgets qui les utilisent et avant la destruction de l'interpréteur Tcl.

Les polices système partagées ne devront pas être supprimées arbitrairement.

### 9.4. Libération des sons et musiques

La libération des ressources audio devra respecter leur état de lecture.

**Effets sonores**

- Arrêter les lectures encore actives lancées par le gestionnaire.
- Arrêter les canaux audio dont il possède la gestion.
- Supprimer les références aux objets `pygame.mixer.Sound`.
- Vider le cache des sons.

Les canaux appartenant à d'autres composants ne devront pas être arrêtés arbitrairement.

**Musique**

- Arrêter la lecture musicale.
- Décharger le fichier musical avec `pygame.mixer.music.unload()` lorsque cette API est disponible.
- Libérer les éventuelles références conservées par le gestionnaire.

La fermeture du gestionnaire ne doit pas provoquer la fermeture globale du mixer Pygame.

Cette dernière opération appartient au cycle de vie de l'application Pygame.

### 9.5. API de fermeture du gestionnaire

Le gestionnaire devra exposer :

```python
ressources.fermer()
```

Cette méthode devra :

1. Vérifier si le gestionnaire est déjà fermé.
2. Arrêter les ressources audio qu'il possède.
3. Décharger la musique.
4. Vider le cache des sons.
5. Vider le cache des polices.
6. Vider le cache des images.
7. Supprimer les autres références internes.
8. Marquer le gestionnaire comme fermé.

La fermeture devra être idempotente.

Une propriété `est_ferme` permettra de connaître l'état du gestionnaire.

Toute demande de chargement ou d'accès à une nouvelle ressource après fermeture devra provoquer une erreur explicite.

Une erreur de nettoyage devra être journalisée sans empêcher les opérations de libération restantes.

### 9.6. Cycle de vie du menu Tkinter

Le menu possède son propre gestionnaire de ressources.

Le lancement du jeu dans un processus séparé ne doit pas provoquer la fermeture du gestionnaire du menu.

Celui-ci reste actif pendant que le menu est temporairement masqué.

Lors de la fermeture définitive du menu :

1. Arrêt de la boucle `mainloop()`.
2. Destruction des widgets utilisant les ressources.
3. Fermeture du gestionnaire de ressources.
4. Libération des références aux images et polices personnalisées.
5. Destruction de la fenêtre principale et de l'interpréteur Tcl/Tk.

Les ressources du menu ne devront pas être partagées avec le processus Pygame.

### 9.7. Cycle de vie du jeu Pygame

Le jeu possède sa propre instance du gestionnaire.

L'ordre d'initialisation sera :

1. Lecture de la configuration.
2. Chargement du thème.
3. Initialisation de Pygame.
4. Initialisation de la fenêtre et des composants graphiques nécessaires.
5. Initialisation du gestionnaire de ressources.
6. Préchargement des ressources nécessaires au jeu.
7. Création de la session de partie.
8. Exécution de la boucle de jeu.

L'ordre de fermeture sera :

1. Arrêt de la boucle de jeu.
2. Destruction de la session de partie.
3. Fermeture du gestionnaire de ressources.
4. Libération des autres références graphiques détenues par l'application.
5. Fermeture du contexte d'affichage.
6. Fermeture globale de Pygame avec `pygame.quit()`.

Le nettoyage devra être protégé afin qu'une erreur lors de la destruction de la partie ou d'une ressource ne bloque pas les opérations suivantes.

### 9.8. Séparation des processus

Le menu et le jeu étant exécutés dans des processus distincts, chacun possède :

- Son propre gestionnaire.
- Ses propres caches.
- Ses propres objets graphiques.
- Son propre cycle de fermeture.

Aucun objet Tkinter ou Pygame ne devra être partagé entre les processus.

### 9.9. Critères de validation

Les tests devront vérifier :

- La fermeture normale du gestionnaire.
- Plusieurs appels successifs à `fermer()`.
- Le vidage effectif des trois caches.
- L'arrêt des sons en cours.
- Le déchargement de la musique.
- La fermeture malgré une erreur de nettoyage d'une catégorie.
- Le refus de nouvelles demandes après fermeture.
- L'indépendance des gestionnaires de deux processus.
- La fermeture du menu après un lancement du jeu.
- La fermeture du jeu après une partie normale.
- La fermeture du jeu après une exception pendant son exécution.

La libération des objets encore référencés par le code appelant ne devra pas être considérée comme une défaillance du gestionnaire.

---
## Gestionnaire central des ressources — Contrat architectural

### GestionnaireRessources

Le module `gestionnaire.py` constitue le point d'accès public unique aux ressources d'un thème.

Il est responsable :
- du chargement du thème ;
- de l'injection des adaptateurs graphiques et audio ;
- de la mise en cache des images, polices et sons ;
- du chargement différé des ressources ;
- du préchargement explicite ;
- de la gestion des ressources facultatives et de leurs remplacements ;
- du cycle de vie et de la fermeture des ressources.

Son API publique comprend :
- `image(nom)` ;
- `police(nom, taille)` ;
- `son(nom)` ;
- `precharger(categorie, noms)` ;
- `fermer()`.

Les caches sont privés et propres à chaque instance.

Les clés de cache sont :
- images : nom logique ;
- polices : nom logique et taille ;
- sons : nom logique.

### ChargeurRessources

Le module `chargeur.py` assure la résolution et le chargement physique des ressources.

Il reçoit :
- le dossier racine des ressources ;
- le modèle `Theme` déjà validé ;
- l'adaptateur graphique ;
- l'adaptateur audio.

Il est responsable :
- de la recherche des références logiques dans le thème ;
- de la résolution sécurisée des chemins ;
- de la vérification physique des fichiers ;
- du chargement et du décodage des ressources ;
- de la détection des fichiers illisibles ;
- de l'application des règles de remplacement.

Il utilise obligatoirement `verifier_chemin_ressource()` de `chargeur_theme.py`.

Il ne gère aucun cache et ne recharge jamais le thème.

### Adaptateurs

Les adaptateurs sont injectés dans le gestionnaire.

Deux contrats indépendants sont définis :
- `AdaptateurGraphique` : chargement des images, polices et ressources de remplacement ;
- `AdaptateurAudio` : chargement, arrêt et fermeture des sons.

L'adaptateur graphique est spécifique au moteur utilisé (Tkinter ou Pygame).

L'audio du client Tkinter repose sur un moteur indépendant de Tkinter.

Les adaptateurs fournissent les objets de remplacement compatibles avec leur environnement.

### Ressources facultatives

Les règles sont les suivantes :
- image obligatoire absente ou illisible : erreur bloquante ;
- image facultative absente ou illisible : avertissement et image de remplacement ;
- police absente ou illisible : avertissement et police système ;
- son absent ou illisible : avertissement et absence de lecture ;
- ressource facultative non déclarée : aucun avertissement.

### Cycle de vie

Le gestionnaire possède les adaptateurs qu'il reçoit.

La fermeture :
- arrête les sons ;
- ferme l'adaptateur audio ;
- ferme l'adaptateur graphique ;
- vide les caches ;
- interdit toute nouvelle demande.

La fermeture est idempotente et chaque opération de nettoyage est indépendante.

### Préchargement

La méthode publique `precharger(categorie, noms)` permet de charger explicitement des ressources dans les caches.

Les catégories autorisées sont `images`, `polices` et `sons`.

Les ressources déjà chargées ne sont pas rechargées.
---


# 10. Tests de conformité et de sécurité des thèmes

Les tests des chapitres 5 et 6 doivent garantir deux propriétés :

- Un thème accepté respecte intégralement le modèle de données défini.
- Le chargement d'un thème ne permet pas d'accéder à des fichiers situés en dehors du répertoire de ressources autorisé.

Les tests seront réalisés avec `pytest`. Ils devront utiliser des répertoires temporaires (`tmp_path`) afin d'être indépendants des ressources réellement installées dans le projet.

## 10.1. Organisation des tests

Les tests seront répartis dans trois fichiers :

```text
tests/
└── resources/
    ├── test_theme.py
    ├── test_chemins_ressources.py
    └── test_chargeur_theme.py
```

| Fichier | Responsabilité |
|---|---|
| `test_theme.py` | Validation des modèles Pydantic et des données TOML |
| `test_chemins_ressources.py` | Sécurité et résolution des chemins |
| `test_chargeur_theme.py` | Comportement global du chargement d'un thème |

Les tests devront privilégier des jeux de données minimaux et explicites. Une fixture pourra fournir un thème TOML valide, modifiable individuellement pour chaque scénario.

## 10.2. Tests de conformité des données

### 10.2.1. Validation d'un thème valide

Vérifier qu'un thème complet et conforme est accepté.

Cas à couvrir :

- Toutes les sections obligatoires sont présentes.
- Tous les champs obligatoires sont renseignés.
- Les couleurs respectent le format `#RRGGBB`.
- Les valeurs alpha sont comprises entre 0 et 255.
- Les références de ressources ont des chemins relatifs valides.
- Les six images de personnages obligatoires sont déclarées.
- Les sections facultatives peuvent être absentes.

Résultat attendu : le thème est chargé et un objet `Theme` valide est retourné.

### 10.2.2. Validation des sections obligatoires

Tester séparément l'absence de chacune des sections suivantes :

- `[nom]`
- `[general]`
- `[menu]`
- `[game]`
- `[game.terrain]`
- `[game.hud]`
- `[game.resultats]`
- `[game.effets]`

Pour chaque cas, partir d'un thème valide et supprimer une seule section.

Résultat attendu : la validation échoue et identifie clairement la section manquante.

### 10.2.3. Validation des champs obligatoires

Pour chaque section obligatoire, supprimer individuellement chacun de ses champs obligatoires.

Résultat attendu : Pydantic refuse le thème et fournit une erreur permettant d'identifier le champ absent.

### 10.2.4. Validation des couleurs

Tester les valeurs suivantes :

| Valeur | Résultat attendu |
|---|---|
| `#FFFFFF` | Acceptée |
| `#000000` | Acceptée |
| `#5AA050` | Acceptée |
| `#FFF` | Refusée |
| `FFFFFF` | Refusée |
| `#GGGGGG` | Refusée |
| `#12345` | Refusée |
| `#1234567` | Refusée |
| `123456` | Refusée |
| Valeur numérique | Refusée |

La validation doit être stricte : aucune conversion implicite ne doit rendre acceptable une valeur incorrecte.

Tester également la conversion d'une couleur valide en tuple RGB.

Par exemple :

```python
assert couleur.rgb == (255, 255, 255)
```

### 10.2.5. Validation des effets

Pour chaque paramètre alpha, tester :

| Valeur | Résultat attendu |
|---|---|
| `0` | Acceptée |
| `1` | Acceptée |
| `128` | Acceptée |
| `255` | Acceptée |
| `-1` | Refusée |
| `256` | Refusée |
| `1.5` | Refusée |
| `"128"` | Refusée |
| `true` / `false` | Refusées |

Les valeurs doivent être des entiers compris entre 0 et 255 inclus.

### 10.2.6. Validation des ressources obligatoires

Les six images de personnages sont obligatoires :

- `golem`
- `ninja`
- `archer`
- `dragon`
- `pirate`
- `mage`

Pour chaque personnage, supprimer sa déclaration du TOML.

Résultat attendu : le thème est refusé et le message d'erreur identifie la ressource manquante.

Tester également les cas suivants :

- Une référence vide.
- Une référence contenant uniquement des espaces.
- Une référence dont la valeur n'est pas une chaîne de caractères.
- Une clé de ressource dupliquée dans un même document TOML : le parseur doit provoquer une erreur de lecture TOML. Les dictionnaires Python déjà construits ne peuvent pas représenter deux fois la même clé ; ce cas se teste donc au niveau du parseur TOML.

### 10.2.7. Validation des ressources facultatives

Les sections `[polices]` et `[sons]` sont facultatives et peuvent être absentes ou vides.

La section `[images]` est obligatoire : elle doit déclarer les six images de personnages. Elle peut également contenir des images décoratives ou d'interface facultatives.

Tester les situations suivantes :

| Situation | Résultat attendu |
|---|---|
| `[polices]` ou `[sons]` absent | Acceptée |
| `[polices]` ou `[sons]` présent mais vide | Acceptée |
| Six images de personnages déclarées | Obligatoire |
| Image décorative déclarée et présente | Acceptée |
| Image décorative déclarée mais absente | Avertissement et remplacement prévu |
| Ressource facultative non déclarée | Aucun avertissement |

Toutes les polices et tous les sons sont facultatifs. Les images décoratives et d'interface sont également facultatives. Cette règle ne s'applique pas aux six images de personnages obligatoires.

Les tests de présence des fichiers et ceux de leur lisibilité doivent être distingués : le chargeur de thème vérifie les références et leur existence, tandis que le chargement physique vérifiera ultérieurement que les fichiers peuvent réellement être décodés.

### 10.2.8. Refus des champs inconnus

Ajouter un champ inconnu dans chacune des sections du thème.

Exemple :

```toml
[general]
fond = "#FFFFFF"
texte = "#141414"
couleur_inconnue = "#123456"
```

Résultat attendu : la validation échoue.

Ce comportement doit être vérifié pour toutes les sections structurées (`nom`, couleurs et `effets`) afin de garantir l'application de `extra="forbid"` sur les modèles concernés. Les entrées de `[polices]`, `[images]` et `[sons]` sont des références nommées : leurs clés sont extensibles par conception et ne constituent pas des champs de modèle inconnus.

### 10.2.9. Immutabilité des modèles

Vérifier que les objets créés ne peuvent pas être modifiés après leur validation.

Exemple :

```python
with pytest.raises(ValidationError):
    theme.general.fond = "#000000"
```

Résultat attendu : toute modification interdite d'un modèle immuable provoque une erreur. Les tests doivent aussi vérifier que les mappings `polices`, `images` et `sons` ne peuvent pas être modifiés, que la mutation des données d'entrée après validation n'affecte pas le thème et que la copie profonde conserve l'immutabilité.

## 10.3. Tests de sécurité des noms et des chemins

### 10.3.1. Validation du nom du thème

Le nom du thème est utilisé pour localiser un fichier TOML. Il ne doit donc jamais permettre de construire un chemin arbitraire.

La règle retenue est :

```python
r"[a-zA-Z0-9_-]+"
```

Tester les noms suivants :

| Nom | Résultat attendu |
|---|---|
| `classic` | Accepté |
| `theme_1` | Accepté |
| `theme-dark` | Accepté |
| `CLASSIC` | Accepté |
| Chaîne vide | Refusée |
| `../classic` | Refusé |
| `../../config` | Refusé |
| `/etc/passwd` | Refusé |
| `C:\Windows` | Refusé |
| `classic.toml` | Refusé |
| `theme dark` | Refusé |
| `thème` | Refusé |
| `theme/subtheme` | Refusé |
| `theme\\subtheme` | Refusé |

Le contrôle doit être effectué avant toute tentative de lecture du fichier.

### 10.3.2. Refus des chemins absolus

Les références de ressources doivent être relatives au répertoire `resources/`.

Tester des références telles que :

```text
/etc/passwd
C:\Windows\system.ini
/home/user/file.png
```

Résultat attendu : toutes ces références sont refusées.

### 10.3.3. Refus des traversées de répertoire

Tester les références suivantes :

```text
../secret.txt
../../config/config_app.yaml
images/../../secret.txt
images/personnages/../../../secret.txt
```

Résultat attendu : aucune référence ne permet de sortir du répertoire `resources/`.

La vérification doit porter sur le chemin résolu, et pas uniquement sur la présence de `..` dans la chaîne d'origine.

### 10.3.4. Gestion des chemins relatifs valides

Vérifier que les chemins relatifs autorisés sont correctement résolus.

Exemples :

```text
images/personnages/golem.png
images/interface/bouton.png
polices/normale.ttf
sounds/effects/clic.wav
```

Résultat attendu : chaque chemin résolu reste à l'intérieur du répertoire `resources/`.

### 10.3.5. Protection contre les liens symboliques

Un chemin peut sembler appartenir au répertoire autorisé tout en pointant vers un fichier extérieur par l'intermédiaire d'un lien symbolique.

Créer, lorsque le système le permet, des liens symboliques à l'intérieur de `resources/` pointant vers un fichier extérieur et vers un fichier ou répertoire interne.

Exemple :

```text
resources/
└── images/
    └── fichier_externe.png -> /tmp/fichier_externe.png
```

Tester le chargement de cette référence.

Résultats attendus :
- Un lien dont la cible est extérieure à `resources/` est refusé, qu'il cible un fichier ou un répertoire.
- Un lien dont la cible reste dans `resources/` est accepté.
- Les chemins intermédiaires sont également résolus avant de vérifier leur appartenance à la racine.

Le test doit être ignoré sur les systèmes ou environnements ne permettant pas de créer des liens symboliques sans privilèges particuliers.

### 10.3.6. Protection du fichier TOML lui-même

La sécurité ne concerne pas uniquement les ressources référencées dans le thème.

Tester également le chemin du fichier TOML :

- Fichier TOML situé directement dans `resources/themes/`.
- Fichier TOML absent.
- Fichier TOML remplacé par un lien symbolique vers un fichier extérieur.
- Fichier TOML lié vers un fichier interne à `resources/`, mais situé hors de `resources/themes/`.
- Répertoire `resources/themes` remplacé par un lien symbolique vers un autre répertoire.
- Nom de thème contenant une tentative de traversée de répertoire.

Résultat attendu : seul un fichier TOML dont la cible résolue reste dans le répertoire `resources/themes/` peut être chargé. Le répertoire `resources/themes` lui-même ne peut pas être un lien symbolique.

## 10.4. Tests du chargement global

### 10.4.1. Chargement nominal

Créer un répertoire temporaire contenant :

```text
resources/
└── themes/
    └── classic.toml
```

Le fichier TOML contient un thème valide.

Résultat attendu :

- Le fichier est localisé.
- Le TOML est correctement décodé.
- Les données sont validées.
- Les chemins des ressources sont résolus.
- Un objet `Theme` est retourné.

### 10.4.2. Gestion des erreurs TOML

Tester les situations suivantes :

- Fichier TOML absent.
- Fichier vide.
- Syntaxe TOML incorrecte.
- Section déclarée deux fois.
- Clé déclarée deux fois dans une même table.
- Valeur syntaxiquement incorrecte.

Résultat attendu : une erreur explicite est remontée. Une erreur de syntaxe TOML doit rester identifiable comme telle via `tomllib.TOMLDecodeError` (y compris les clés ou tables dupliquées et les valeurs mal formées).

### 10.4.3. Distinction des erreurs de validation

Tester séparément :

- Une erreur de syntaxe TOML.
- Une erreur de structure ou de type Pydantic.
- Une référence de ressource invalide.
- Une ressource obligatoire absente.
- Une ressource facultative absente.

Résultat attendu : chaque catégorie produit un résultat ou une erreur adaptée, sans masquer la cause initiale.

### 10.4.4. Absence de chargement partiel invalide

Créer un thème contenant une erreur dans une seule section.

Résultat attendu : aucun objet `Theme` partiellement valide ne doit être retourné.

Le chargement doit être considéré comme réussi uniquement lorsque toutes les validations obligatoires sont terminées.

## 10.5. Isolation et fiabilité des tests

Les tests devront respecter les règles suivantes :

- Utiliser `tmp_path` pour créer les répertoires et fichiers temporaires.
- Ne jamais modifier les ressources réelles du projet.
- Ne pas dépendre du thème installé sur la machine.
- Nettoyer automatiquement les fichiers temporaires.
- Tester un cas de validation à la fois lorsque cela facilite l'identification d'une régression.
- Utiliser `pytest.mark.parametrize` pour les séries de valeurs similaires.
- Ne pas dépendre de l'ordre d'exécution des tests.

Les tests de liens symboliques devront tenir compte des limitations du système d'exploitation.

## 10.6. Priorités de mise en œuvre

| Priorité | Tests |
|---|---|
| P1 — Critique | Sections obligatoires, couleurs, effets, six personnages, noms de thèmes, chemins absolus et traversées de répertoire |
| P2 — Élevée | Champs inconnus, chemins symboliques, fichier TOML détourné, erreurs de syntaxe et de validation |
| P3 — Complémentaire | Immutabilité, sections facultatives, cas limites et qualité des messages d'erreur |

Les tests du chapitre 5 doivent être réalisés en premier afin de stabiliser les modèles Pydantic.

Les tests du chapitre 6 doivent ensuite garantir que le chargement ne contourne pas ces validations et qu'aucune référence ne permet d'accéder à un fichier extérieur au répertoire autorisé.

La réussite de ces deux groupes de tests constitue le prérequis à l'intégration du chargeur de ressources physiques.


## 11. Stratégie de tests

Les tests seront organisés autour de plusieurs niveaux.

### Tests unitaires

- Chargement d'un thème valide.
- Rejet d'un thème invalide.
- Rejet d'une couleur incorrecte.
- Rejet d'un chemin interdit.
- Gestion d'un fichier TOML absent.
- Gestion d'une ressource manquante.

### Tests d'intégration

- Initialisation du gestionnaire.
- Chargement des images.
- Chargement des polices.
- Chargement des sons.
- Vérification du cache.
- Initialisation du menu avec le thème.
- Initialisation du jeu avec le thème.

### Tests de non-régression

- Démarrage normal de l'application.
- Affichage du menu.
- Lancement d'une partie.
- Affichage des personnages.
- Affichage des effets graphiques.
- Lecture des sons.
- Fin de partie et retour au menu.

## 12. Points de vigilance

### 12.1. Séparation client / serveur

Les ressources graphiques et sonores restent exclusivement côté client.
Le serveur ne doit pas dépendre de Pygame, de Tkinter ou des fichiers de thèmes.

### 12.2. Gestion des chemins

Tous les chemins déclarés dans les thèmes doivent être relatifs au répertoire des ressources.

Il faudra éviter :
- Les chemins absolus.
- Les chemins sortant du répertoire autorisé.
- Les dépendances au répertoire courant.
- Les chemins différents entre développement et distribution.

### 12.3. Compatibilité Tkinter / Pygame

Les deux bibliothèques n'utilisent pas les mêmes objets graphiques.
Le thème doit donc contenir des données indépendantes des bibliothèques.
Chaque interface convertira ces données dans son propre format.

### 12.4. Performance

Les ressources lourdes ne doivent pas être rechargées dans les boucles de rendu.
Le cache sera centralisé dans le gestionnaire.

### 12.5. Évolution des thèmes

Les thèmes doivent pouvoir évoluer sans imposer une modification systématique de la logique métier.
Les changements de structure devront être accompagnés d'une adaptation des modèles et de tests.

## 13. Architecture cible

À terme, le fonctionnement sera le suivant :

```text
             config_app.yaml
                    |
                    v
             AppConfig
                    |
                    v
          GestionnaireRessources
                    |
          +---------+---------+
          |         |         |
          v         v         v
        Thème     Images    Polices
          |
          +---------------- Sons
                    |
          +---------+---------+
          |                   |
          v                   v
      Menu Tkinter        Jeu Pygame
          |                   |
          v                   v
       Interface           Affichage
```

Le gestionnaire constitue le point d'entrée commun, tandis que chaque interface conserve ses propres mécanismes de rendu.

## 14. Résultat attendu

À la fin de cette évolution, AieMaTour devra disposer :

- D'une gestion centralisée des ressources.
- D'un système de thèmes complet.
- D'une validation stricte des configurations.
- D'un accès uniforme aux images, polices et sons.
- D'un cache pour les ressources graphiques et sonores.
- D'une séparation claire entre configuration, ressources et logique métier.
- D'une compatibilité avec Tkinter et Pygame.
- D'une architecture compatible avec la distribution PyInstaller.

Le changement de thème devra être possible sans modification du code métier ou des fonctions de rendu.

---

## 15. Autres points

### Principes à respecter
1. Le gestionnaire ne doit pas contenir de logique graphique.
Il orchestre le chargement et donne accès aux ressources. Les conversions propres à chaque interface doivent rester dans des composants adaptés.

2. Le cache doit être local à chaque processus.
Pas de partage d'objets graphiques entre Tkinter et Pygame.

3. Prévoir le chargement à la demande.
L'accès déclenche le chargement si nécessaire, puis réutilise l'objet chargé.

4. Prévoir une gestion explicite du cycle de vie.
Par exemple resources.fermer() devra libérer proprement les ressources audio et vider les caches concernés.

5. Attention à l'initialisation Pygame.
Le chargement des images converties doit intervenir après l'initialisation du contexte graphique approprié. Le chargement audio doit également tenir compte de l'initialisation du mixer.


### Taille écran: Physique vs Logique
Revoir le nom des constantes.
client/resolution.py: résolution logique du terrain

### Découpage de l'implémentation

| Élément	| Responsabilité |
| --- | --- |
| Theme	 | Données visuelles validées |
| chargeur_theme.py	| Lecture et validation TOML |
| chargeur.py	| Chargement physique |
| gestionnaire.py	| Accès, cache et cycle de vie |
| affichage.py	| Utilisation des ressources pour dessiner |
| menu.py	| Application du thème à Tkinter |