# Architecture des configurations et des variantes communautaires

## 1. Objectifs

AieMaTour doit permettre à chaque serveur de jeu de proposer une
expérience qui lui est propre, sans fragmenter les règles fondamentales
du jeu ni autoriser l'exécution de code arbitraire sur les clients.

L'architecture distingue trois domaines de configuration :

1.  **Configuration graphique** : personnalisation de l'affichage.
2.  **Configuration ludique** : paramètres de l'IA et, à terme,
    variantes encadrées des règles.
3.  **Configuration de l'instance** : identité du serveur, options
    disponibles et politiques d'exploitation.

Ces domaines peuvent partager une infrastructure technique de
publication, de versionnement, de validation et de distribution, mais
leurs contrats et leurs règles de validation restent distincts.

L'objectif à court terme est de préparer l'architecture à ces
possibilités sans développer immédiatement un système complet de mods
communautaires.

## 2. Les trois domaines de configuration

### 2.1 Configuration graphique

Elle regroupe les éléments qui influencent la présentation du jeu, sans
modifier son fonctionnement :

-   thèmes et palettes ;
-   images et portraits des personnages ;
-   sons, animations et effets visuels ;
-   polices et éléments d'interface.

Chaque joueur choisit sa configuration graphique parmi les options
compatibles proposées par le serveur. Ce choix est individuel et ne
change pas les règles de la partie.

Les ressources distribuées doivent rester dans des formats de données
explicitement autorisés. Il ne faut pas télécharger ni exécuter de
scènes, scripts ou autres éléments de code arbitraire.

### 2.2 Configuration ludique officielle

Chaque serveur de jeu règle ses profils d'IA dans sa propre configuration, sans redéfinir le jeu.

Pour le solo, un profil peut porter sur :

-   la décision et l'anticipation de l'IA, son agressivité ou sa prudence ;
-   les multiplicateurs des camps (points de vie, attaque, vitesse, coût), comme les difficultés actuelles.

Le serveur choisit le nombre et les noms des niveaux. Le moteur définit les paramètres autorisés, leurs bornes et leurs valeurs par défaut ; une configuration ne peut pas inventer un comportement.

Restent fixes : les valeurs de base des personnages, leurs relations de force et les règles du duel officiel.

### 2.3 Configuration de l'instance

Elle décrit le serveur de jeu et les possibilités qu'il expose :

-   identité et présentation du serveur ;
-   options de partie proposées ;
-   modes de jeu disponibles ;
-   publications graphiques activées ;
-   variantes autorisées sur cette instance ;
-   politiques locales, par exemple l'autorisation du mode triche dans
    certains contextes.

Les publications graphiques sont distribuées par Players ; les réglages
ludiques restent dans la configuration du serveur de jeu.

## 3. Variantes de partie (évolution du moteur, non planifiée)

Une variante change les **conditions d'une partie**, jamais les valeurs de base des personnages. Le moteur propose une liste fermée d'options ; le serveur de jeu choisit dans cette liste, avec les bornes du moteur.

| Exemple | État du moteur |
|---|---|
| Plus ou moins d'énergie au départ | Paramètre existant (`energie_initiale`), à exposer dans la configuration du serveur |
| Victoire en détruisant la tour centrale, au lieu des trois tours | Option à ajouter au moteur |

La pose libre des cartes relève d'un mode entraînement, en solo (§6.4). Elle demande une option du moteur, que le client doit connaître car il contrôle aussi la zone de pose.

### 3.1 Qui choisit ?

L'administrateur du serveur de jeu, dans sa configuration. Les options étant bornées par le moteur, aucune validation par Players n'est prévue. La soumission et la diffusion de variantes par Players pourront être étudiées avec les premiers fournisseurs tiers.

### 3.2 Duel et statistiques

Le duel officiel reste fixe et seul compté dans les statistiques. Un duel en variante est annoncé dans le salon avant d'être rejoint et n'est pas compté.

Les variantes sont des données déclaratives, sans code Python ni GDScript.

## 4. Salon et configuration d'une partie

### 4.1 Les choix ludiques sont faits à la création du salon

Lors de la création d'un salon, le créateur choisit les paramètres
ludiques disponibles sur l'instance :

-   mode de jeu ;
-   variante éventuelle ;
-   profil d'IA, lorsque la partie est en solo ;
-   activation éventuelle des capacités spéciales ou du mode triche ;
-   autres options de partie autorisées.

Ces choix sont figés pour toute la durée de vie du salon et des parties
qui en découlent.

Une modification ou une nouvelle publication côté administrateur ne doit
pas changer les règles d'un salon déjà créé.

### 4.2 Instantané immuable de configuration

Le serveur Python crée un instantané de la configuration ludique de la
partie. Cet instantané contient notamment :

-   l'identifiant de la publication ludique ;
-   l'identifiant et la version de la variante éventuelle ;
-   le mode de jeu ;
-   le profil d'IA, le cas échéant ;
-   les options spéciales activées ;
-   les versions du moteur et du protocole nécessaires à la
    compatibilité.

Cet instantané est conservé avec les données de la partie. Il permet de
savoir précisément quelles règles étaient actives, de reproduire les
conditions de jeu et d'interpréter correctement les statistiques.

Le serveur Python est l'autorité qui valide et applique cette
configuration. Le client Godot ne décide jamais des caractéristiques
réellement utilisées par le moteur.

### 4.3 Les choix graphiques restent individuels

Dans le salon, chaque joueur choisit son thème et ses ressources
graphiques parmi les configurations compatibles proposées par
l'instance.

Ces choix ne modifient pas la configuration ludique commune. Un joueur
peut donc utiliser le thème classique tandis qu'un autre utilise un
thème communautaire, sans changer les règles de la partie.

Si certaines ressources graphiques ne sont pas compatibles avec une
variante ou un mode, cette compatibilité doit être déclarée et vérifiée
avant le lancement de la partie.

## 5. Mode triche et capacités spéciales du moteur

Le mode triche est une possibilité distincte des variantes
d'équilibrage. Il pourrait permettre d'accéder à des actions spéciales
déjà prévues par le moteur, par exemple :

-   forcer le déplacement d'un personnage ;
-   ajouter ou retirer des ressources ;
-   modifier certains états de jeu ;
-   déclencher une action spéciale ;
-   provoquer un événement particulier.

Le principe architectural est le suivant :

**Le moteur définit les capacités disponibles ; la configuration déclare
lesquelles sont autorisées.**

Une variante ne peut pas créer une action arbitraire. Elle peut
uniquement demander l'activation d'une capacité explicitement exposée
par le moteur. Le serveur Python vérifie les autorisations et exécute
lui-même l'action.

Les contextes d'utilisation envisagés sont :

  -----------------------------------------------------------------------
  Contexte                            Politique envisagée
  ----------------------------------- -----------------------------------
  Partie solo                         Autorisable si l'instance et le
                                      salon l'activent

  Partie privée entre amis            Éventuellement autorisable, avec
                                      information claire des participants

  Partie publique compétitive         Désactivé

  Partie classée                      Toujours désactivé
  -----------------------------------------------------------------------

Ces capacités pourraient aussi servir au développement, aux tests et à
l'expérimentation.

## 6. Autres catégories d'extensions envisageables

Ces possibilités ne sont pas à développer immédiatement. Elles servent à
identifier les points d'extension que l'architecture pourrait
accueillir.

### 6.1 Comportements d'IA

Profils agressifs, prudents, opportunistes, défensifs ou imprévisibles.
Dans un premier temps, ces paramètres restent réservés au solo.

### 6.2 Scénarios

Scénarios prédéfinis avec des conditions de victoire particulières, des
objectifs secondaires ou des contraintes de départ. Le moteur pourrait
exposer un ensemble limité de paramètres configurables.

### 6.3 Événements spéciaux

Événements déclenchés selon des conditions définies par le moteur :
bonus temporaires, événements aléatoires ou défis particuliers.

### 6.4 Mode entraînement

Mode solo : pose des cartes n'importe où, annulation ou répétition d'un tour, informations supplémentaires, explications des décisions de l'IA.

### 6.5 Présentation et ambiance

Sons, animations, effets visuels, annonces et interfaces alternatives.
Ces éléments relèvent principalement de la configuration graphique, même
s'ils peuvent accompagner une variante.

Toutes ces extensions doivent rester déclaratives et s'appuyer sur des
capacités explicitement exposées par le moteur. Elles ne doivent pas
contourner les règles fondamentales ni exécuter de code arbitraire.

## 7. Ne pas confondre variante et mode de jeu

Deux notions doivent être distinguées :

-   **Mode de jeu** : définit le cadre dans lequel une partie se déroule
    (solo, multijoueur, entraînement, etc.).
-   **Variante** : modifie les conditions d’une partie (par
    exemple, départ avec plus d’énergie).

Un mode de jeu peut autoriser plusieurs variantes. Une variante peut
être compatible avec plusieurs modes.

De même, un profil d'IA n'est pas une variante qui modifie les règles
des personnages : c'est une configuration du mode solo.

Cette distinction évite de mélanger les paramètres de l'IA, les
variantes d'équilibrage et les règles générales de la partie.

## 8. Catégories de publication envisagées

Les catégories suivantes pourraient être identifiées dans le modèle de
publication, même si certaines ne sont pas implémentées à court terme :

  Catégorie        Contenu envisagé
  ---------------- -----------------------------------------------------
  `graphics`       Thèmes, portraits, sons, animations
  `ai`             Difficultés et comportements de l'IA
  `game_variant`   Variantes encadrées des conditions de partie
  `cheats`         Capacités spéciales exposées par le moteur
  `scenario`       Scénarios et conditions particulières
  `training`       Outils d'entraînement et d'expérimentation

Ces catégories peuvent partager des mécanismes génériques de
versionnement et de distribution, mais doivent conserver des schémas,
validateurs et règles de compatibilité propres à leur domaine.

Les publications sont immuables : une modification produit une nouvelle
version. Les parties existantes conservent la référence aux versions
utilisées lors de leur création.

## 9. Répartition des responsabilités

### Players

-   gère les publications graphiques, leurs versions et leurs manifestes ;
-   n'intervient pas dans les profils d'IA ni dans les variantes.

### Serveur de jeu Python

-   lit ses profils d'IA et variantes dans sa configuration ;
-   valide les données et leur compatibilité avec le moteur ;
-   fait autorité sur les règles et les actions de jeu ;
-   crée et conserve l'instantané ludique de chaque salon ;
-   applique les profils d'IA et les variantes autorisées ;
-   vérifie les autorisations relatives aux capacités spéciales.

### Client Godot

-   présente les options disponibles dans le salon ;
-   permet le choix individuel des configurations graphiques ;
-   télécharge et met en cache les ressources ;
-   affiche clairement les modes et variantes actifs ;
-   ne décide pas des règles effectives de la partie.

## 10. Identification et transparence pour les joueurs

Les joueurs doivent être informés des conditions de la partie avant de
la rejoindre.

À terme, une fiche descriptive pourrait indiquer notamment :

-   Jeu officiel ;
-   Variante communautaire ;
-   IA personnalisée ;
-   Mode entraînement ;
-   Mode triche activé.

Cette information permet de comprendre les différences entre les parties
et facilite l'analyse des statistiques. Les données de partie devraient
conserver les identifiants des publications et des variantes réellement
utilisées.

## 11. Principes d'architecture à retenir

1.  **Le moteur possède les règles.** Il propose une liste fermée d'options ; les valeurs de base des personnages ne sont pas configurables.
2.  **Le serveur de jeu choisit** ses profils d'IA et, à terme, ses variantes.
3.  **Le duel officiel est fixe.** Un duel en variante est annoncé et non compté.
4.  **Le salon possède les règles de la partie.** Les choix ludiques sont figés à sa création ; les choix graphiques restent individuels.
5.  **Le serveur Python fait autorité.** Il valide et applique la configuration.
6.  **Aucun code téléchargé.** Les variantes sont des données déclaratives.

## 12. Périmètre

Rien n'est planifié. Ordre envisageable le moment venu : profils d'IA dans la configuration du serveur, options de partie dans le moteur, puis leur annonce dans le salon.
