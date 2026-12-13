# AieMaTour — Architecture de gestion des ressources côté client

**Document de conception technique**

> Le suivi de l'avancement est dans `development/status.md` §4.

- **Statut :** Référence de conception (gestionnaire central et thèmes implémentés ; intégration complète du menu et du jeu en cours)
- **Domaine :** Client / ressources
- **Dernière vérification :** 2026-12-13
- **Documents associés :** `development/status.md` §4, `client/display.md`, `archive/resources_step2.md` (spécification de l'étape 2), `archive/ui_notes.md`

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

### 3.2. Organisation du code

```text
src/aiematour/
├── resources/
│   ├── theme.py
│   ├── chargeur_theme.py
│   ├── chargeur.py
│   ├── gestionnaire.py
│   ├── exceptions.py
│   └── adaptateurs/        # protocole.py, pygame.py, tkinter.py, audio_*.py
├── config/                 # app_config.py, config_models.py
├── client/                 # affichage.py, controles.py, jeu.py, resolution.py, menu/
├── commun/
└── server/
```

| Module | Responsabilité |
|---|---|
| `theme.py` | Modèles de données et validation des thèmes |
| `chargeur_theme.py` | Lecture TOML, validation et résolution sécurisée des chemins (`verifier_chemin_ressource()`) |
| `chargeur.py` | Chargement physique des images, polices et sons, replis ; ne gère aucun cache |
| `gestionnaire.py` | Point d'accès unique, caches, préchargement, fermeture |
| `adaptateurs/` | `AdaptateurGraphique` et `AdaptateurAudio` (contrats), implémentations Pygame et Tkinter, injectées dans le gestionnaire |
| `client/affichage.py` | Utilisation des ressources pour dessiner (aucune logique de chargement) |

Le gestionnaire ne contient aucune logique graphique : les conversions propres à chaque interface restent dans les adaptateurs et les composants d'interface.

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

### 6.2. Noms de thèmes et localisation

Les noms de thèmes respectent une convention stricte : caractères ASCII alphanumériques, tirets et underscores, sans espace, sans séparateur de chemin, sans extension.

Le fichier TOML du thème est situé physiquement dans `resources/themes`, sans possibilité de sortir de cette racine par un lien symbolique ; `resources/themes` n'est pas lui-même un lien symbolique.

Pour les ressources, les liens symboliques internes à `resources/` sont autorisés si leur cible résolue reste dans cette racine ; tout lien dont la cible sort de `resources/` est refusé. Les chemins sont contrôlés avant normalisation : segments vides, `.` et `..`, chemins absolus, séparateurs Windows, deux-points et caractères NUL sont interdits.

Les tests de ces règles sont décrits au §10.

## 7. Gestionnaire central des ressources

Le module `gestionnaire.py` constituera le point d'accès principal aux ressources du client.

Il devra exposer une interface simple et homogène, tout en masquant les mécanismes internes de chargement physique et de mise en cache.

Le principe retenu est celui du **chargement différé (lazy loading)** : une ressource physique n'est chargée que lorsqu'elle est effectivement demandée.

### 7.1. Interface

L'interface publique est celle du §2.2 : `image(nom)`, `police(nom, taille)`, `son(nom)`, `precharger(categorie, noms)` et `fermer()`. Les données du thème (couleurs, effets) s'obtiennent par `ressources.theme`, par exemple `ressources.theme.game.terrain.terrain`. L'appelant ne gère ni chemins physiques ni caches.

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
ressources.precharger("images", ["golem", "archer", "dragon"])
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

- `fermer()` : fermeture du gestionnaire et libération de l'ensemble des caches (seul mécanisme implémenté) ;
- `vider_cache(categorie)` : libération du contenu d'un cache donné (envisagé, non implémenté).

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

## 10. Tests

Deux propriétés doivent être garanties : un thème accepté respecte intégralement le modèle de données, et le chargement ne permet jamais d'accéder à un fichier hors du répertoire de ressources autorisé. Les tests utilisent `pytest` et des répertoires temporaires (`tmp_path`), avec des jeux de données minimaux et une fixture de thème TOML valide modifiable par scénario.

| Fichier (`tests/resources/`) | Responsabilité |
|---|---|
| `test_theme.py` | Modèles Pydantic : sections et champs obligatoires, couleurs `#RRGGBB`, effets, six images de personnages, ressources facultatives, champs inconnus refusés, immutabilité |
| `test_chemins_ressources.py` | Sécurité des chemins : noms de thèmes, chemins absolus, traversées, chemins relatifs valides, liens symboliques, TOML détourné |
| `test_chargeur_theme.py` | Chargement global : nominal, erreurs TOML, distinction des erreurs de validation, aucun chargement partiel |
| `test_chargeur_ressources.py` | Chargeur physique, replis, ressources facultatives |
| `test_adaptateur_pygame.py`, `test_adaptateur_audio_tkinter.py` | Adaptateurs |

**Écart constaté (2026-12-13) :** aucun test du dépôt ne cible `GestionnaireRessources` (caches, préchargement, fermeture). Les critères du §9.9 (fermeture normale et répétée, vidage des caches, arrêt des sons, erreur de nettoyage isolée, refus des demandes après fermeture) restent à couvrir par `tests/resources/test_gestionnaire.py` avec des adaptateurs simulés.

## 11. Stratégie de tests

### Niveaux

- **Unitaires** : thème valide ou invalide, couleur incorrecte, chemin interdit, TOML absent, ressource manquante.
- **Intégration** : gestionnaire, caches, chargement des images, polices et sons, initialisation du menu et du jeu avec le thème.
- **Non-régression (manuelle pour l'instant)** : démarrage, menu, lancement d'une partie, affichage des personnages et effets, sons, fin de partie et retour au menu.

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

## 15. Principes complémentaires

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


### Taille écran : physique ou logique

`client/resolution.py` porte la résolution logique du terrain. Le nom de ses constantes est à revoir pour ne pas la confondre avec la taille de la fenêtre (suivi : `development/status.md` §4).

Le découpage des modules est décrit au §3.2.
