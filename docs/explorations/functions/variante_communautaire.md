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

La configuration ludique officielle permet au serveur de personnaliser
certains paramètres, sans lui donner la possibilité de redéfinir
librement le jeu.

#### Paramètres personnalisables

Le principal domaine de personnalisation initial est le combat solo et
le comportement de l'IA :

-   niveaux de difficulté proposés ;
-   paramètres de décision et d'anticipation ;
-   agressivité ou prudence ;
-   comportement défensif, opportuniste ou équilibré ;
-   autres paramètres explicitement exposés par le moteur.

Chaque serveur peut définir ses propres profils, par exemple Facile,
Normal et Difficile, avec des paramètres différents. Il peut aussi
choisir le nombre et les noms de niveaux proposés.

Le moteur définit toutefois les paramètres autorisés, leur
signification, leurs bornes et leurs valeurs par défaut. Une
configuration ne peut pas inventer un nouveau comportement en ajoutant
des propriétés arbitraires.

#### Éléments qui restent fixes

Les caractéristiques fondamentales du jeu restent définies par le moteur
:

-   caractéristiques des cartes ;
-   règles et effets des cartes ;
-   structure fondamentale des personnages ;
-   capacités et mécanismes de base ;
-   règles de combat et de résolution.

En particulier, les caractéristiques des cartes ne sont pas modifiables
par une configuration de serveur.

Le code définit la signification des caractéristiques et les règles qui
les utilisent ; la configuration peut seulement fournir des valeurs pour
les paramètres explicitement prévus à cet effet.

### 2.3 Configuration de l'instance

Elle décrit le serveur de jeu et les possibilités qu'il expose :

-   identité et présentation du serveur ;
-   options de partie proposées ;
-   modes de jeu disponibles ;
-   publications graphiques et ludiques activées ;
-   variantes autorisées sur cette instance ;
-   politiques locales, par exemple l'autorisation du mode triche dans
    certains contextes.

L'administrateur du serveur de jeu choisit les publications qu'il
souhaite activer parmi celles que Players a validées et rendues
accessibles.

## 3. Variantes communautaires : un futur système de mods encadrés

Une variante communautaire est une publication non officielle qui
modifie certains paramètres du jeu dans les limites explicitement
prévues par le moteur.

Exemple : une variante « Archer avantagé » pourrait modifier les
caractéristiques autorisées de l'Archer, tout en conservant les
caractéristiques des cartes et les règles fondamentales.

Une variante n'est donc pas une configuration ludique officielle
ordinaire. Elle doit être identifiée comme non officielle et faire
l'objet d'un cycle de validation et de publication spécifique.

### 3.1 Qui peut créer et publier une variante ?

Le choix retenu est le suivant :

-   seul l'administrateur d'un serveur de jeu peut créer et soumettre
    une variante ;
-   la variante est soumise à Players ;
-   Players valide ou refuse la publication ;
-   Players peut accepter une variante sans pour autant la diffuser ;
-   une variante acceptée et diffusée peut ensuite être activée par les
    administrateurs des instances autorisées.

Il n'est pas prévu, à court terme, de permettre aux joueurs de publier
directement leurs propres variantes.

L'architecture pourra toutefois évoluer ultérieurement vers un système
où des membres de la communauté soumettent des variantes à
l'administrateur d'un serveur.

### 3.2 Validation et diffusion

Le cycle envisagé est :

1.  L'administrateur crée une variante à partir des paramètres
    autorisés.
2.  Il la soumet à Players.
3.  Players contrôle le format, les valeurs, les compatibilités et les
    capacités demandées.
4.  Players accepte, refuse ou demande des modifications.
5.  Une variante acceptée peut rester non diffusée.
6.  Si elle est diffusée, les instances autorisées peuvent la récupérer
    et l'activer.

La validation de Players ne remplace pas celle du serveur Python. Le
serveur de jeu doit vérifier que la variante est compatible avec sa
version du moteur et qu'elle respecte les contraintes locales.

Les variantes sont des données déclaratives. Elles ne contiennent jamais
de code Python, GDScript ou autre code exécutable téléchargé.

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

Outils d'annulation ou de répétition d'un tour, informations
supplémentaires, explications des décisions de l'IA et outils
d'expérimentation.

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
-   **Variante** : modifie certains paramètres d'un jeu existant (par
    exemple, Archer avantagé).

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
  `game_variant`   Variantes encadrées des caractéristiques autorisées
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

-   gère les publications, leurs versions et leurs manifestes ;
-   contrôle les autorisations de publication et de diffusion ;
-   valide les variantes soumises ;
-   décide si une variante validée est diffusée ;
-   expose les publications accessibles à chaque instance.

### Serveur de jeu Python

-   s'identifie auprès de Players et récupère les configurations
    autorisées ;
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

1.  **Le moteur possède les règles fondamentales.** Les caractéristiques
    des cartes et les mécanismes de base ne sont pas modifiables par
    configuration.
2.  **Les configurations officielles ont des limites explicites.** Les
    serveurs peuvent personnaliser les profils d'IA, notamment pour le
    solo, dans les paramètres prévus par le moteur.
3.  **Players contrôle la publication et la diffusion.** Les
    administrateurs créent et soumettent les variantes ; Players décide
    de leur validation et de leur diffusion.
4.  **Le salon possède les règles de la partie.** Les choix ludiques
    sont figés à sa création ; les choix graphiques restent individuels.
5.  **Le serveur Python fait autorité.** Il valide et applique la
    configuration effective.
6.  **Les variantes sont déclaratives.** Elles utilisent des capacités
    explicitement exposées par le moteur et ne contiennent pas de code
    exécutable.
7.  **Les publications sont immuables et versionnées.** Une partie
    conserve les références exactes des configurations qu'elle utilise.

## 12. Périmètre recommandé pour la roadmap

À court terme, il faut préparer l'architecture sans développer le
système complet de mods communautaires.

Les travaux prioritaires peuvent être organisés ainsi :

1.  Mettre en place le socle commun de publication, versionnement,
    manifeste, validation et distribution.
2.  Externaliser les ressources graphiques et mettre en place leur
    téléchargement et leur cache côté Godot.
3.  Externaliser les paramètres de l'IA et les profils de difficulté
    propres à chaque instance.
4.  Créer l'instantané immuable de configuration ludique à la création
    d'un salon.
5.  Conserver les identifiants et versions des configurations utilisées
    pour chaque partie.

La création, la soumission, la modération, la diffusion et le catalogue
des variantes communautaires restent hors du périmètre immédiat. Les
contrats et les points d'extension doivent toutefois être conçus pour
les accueillir ultérieurement, sans imposer dès maintenant un système
générique de plugins.

Le principe directeur est de construire une distribution générique de
données configurables et validées, tout en gardant le moteur maître de
ses règles et de ses capacités.
