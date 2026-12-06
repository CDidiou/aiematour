# Affichage du jeu – La Bataille des Tours

## 1. Présentation

L'affichage du jeu est réalisé avec la bibliothèque **Pygame**.

Il est séparé de la logique du jeu afin de faciliter la maintenance et l'évolution du projet.

Le module d'affichage est principalement chargé de :
- créer et gérer la fenêtre du jeu ;
- dessiner le terrain et les personnages ;
- afficher les points de vie et l'énergie ;
- afficher les cartes des personnages ;
- gérer les interactions avec la souris et le clavier ;
- adapter l'affichage lorsque la fenêtre est redimensionnée.

Les modules concernés sont notamment :
- `affichage.py` : dessin du terrain, des unités, du panneau et des écrans de fin de partie ;
- `controles.py` : traduction des événements Pygame en actions de jeu ;
- `jeu.py` : orchestration de la boucle principale ;
- `resolution.py` : adaptation de l'espace logique à la taille réelle de la fenêtre.

## 2. Organisation de l'affichage

Le jeu utilise une résolution logique fixe de **480 × 730 pixels**.

Cette résolution est définie dans le module `regles.py` :

- Largeur : 480 pixels.
- Hauteur du terrain : 600 pixels.
- Hauteur du panneau inférieur : 130 pixels.
- Hauteur totale : 730 pixels.

L'utilisation d'une résolution logique fixe permet de conserver une organisation identique des éléments, quelle que soit la taille réelle de la fenêtre.

## 3. Organisation de l'écran

L'écran est divisé en deux grandes parties.

### 3.1. Le terrain

Le terrain occupe les 600 premiers pixels de hauteur.

Il contient :
- le fond vert représentant le terrain ;
- une ligne bleue horizontale séparant les deux camps ;
- les tours du joueur et de l'ennemi ;
- les soldats présents sur le terrain ;
- les barres de vie des unités ;
- les tirs représentés par des lignes.

Les tours sont dessinées sous forme de rectangles avec des créneaux.

Les soldats sont représentés par des cercles. Lorsqu'une image PNG est disponible, elle est affichée au centre du cercle. Sinon, le personnage est représenté par un cercle de sa couleur et la première lettre de son nom.

Les couleurs permettent de distinguer les deux camps :
- bleu pour le joueur ;
- rouge pour l'ennemi.

Les unités détruites sont représentées en gris pour les tours.

### 3.2. Le panneau inférieur

Le panneau inférieur occupe les 130 derniers pixels de l'écran.

Il contient les informations nécessaires au joueur pour gérer ses unités.

On y trouve :

- la barre d'énergie ;
- la quantité d'énergie disponible ;
- les six cartes des personnages ;
- le nom de chaque personnage ;
- son image lorsqu'elle est disponible ;
- son coût en énergie ;
- la mise en évidence du personnage sélectionné ;
- les informations sur ses forces et ses faiblesses.

La carte sélectionnée est encadrée en jaune.

Le joueur peut sélectionner un personnage en cliquant sur sa carte ou en utilisant les touches numériques de 1 à 6.

## 4. Gestion des images

Les images des personnages sont chargées au démarrage du jeu par la fonction `charger_images()`.

Les fichiers PNG sont recherchés dans le répertoire des ressources défini par la configuration de l'application.

Si une image est absente, un avertissement est enregistré dans les journaux.

Si une image est illisible, une erreur est également enregistrée.

Le jeu continue néanmoins de fonctionner grâce à une représentation graphique de remplacement.

La fonction `afficher_image()` adapte les dimensions des images afin de conserver leurs proportions et d'éviter toute déformation.

## 5. Affichage des points de vie

Chaque soldat et chaque tour vivant possède une barre de vie.

La fonction `barre_vie()` calcule le rapport entre les points de vie actuels et les points de vie maximum.

La largeur de la barre évolue en fonction de ce rapport.

Les couleurs utilisées sont :
- bleu pour les unités du joueur ;
- rouge pour les unités ennemies.

Les barres permettent de visualiser rapidement l'état de santé des unités pendant les combats.

## 6. Gestion de la résolution

Le module `resolution.py` permet d'adapter le jeu aux différentes tailles de fenêtre.

La surface logique conserve toujours les dimensions de référence de 480 × 730 pixels.

La méthode `actualiser()` calcule le facteur d'échelle en fonction de la largeur et de la hauteur disponibles.

Le facteur retenu est le plus petit des deux rapports afin de conserver les proportions du jeu.

La zone de jeu est ensuite centrée dans la fenêtre.

Lorsque les proportions de la fenêtre sont différentes de celles du jeu, des bandes noires apparaissent sur les côtés ou en haut et en bas.

La méthode `afficher()` redimensionne la surface logique et la dessine dans la fenêtre réelle.

Cette méthode permet de conserver une présentation cohérente sans modifier les coordonnées internes du jeu.

## 7. Gestion des clics

La méthode `souris()` de la classe `Resolution` convertit les coordonnées de la souris exprimées dans la fenêtre réelle en coordonnées de l'espace logique.

Elle vérifie d'abord si le clic se trouve dans la zone de jeu.

Si le clic se trouve dans une bande noire, il est ignoré.

Sinon, les coordonnées sont corrigées en tenant compte du décalage et du facteur d'échelle.

Cela permet de conserver une correspondance correcte entre les clics et les éléments affichés, même lorsque la fenêtre est redimensionnée.

Dans `controles.py`, les clics permettent :
- de sélectionner une carte de personnage ;
- de placer un soldat sur le terrain, dans la zone du joueur.

## 8. Gestion du clavier

Le clavier permet plusieurs interactions :

| Touche | Action |
|---|---|
| 1 à 6 | Sélectionner un personnage |
| Espace | Recommencer après une victoire ou une défaite |
| Échap | Quitter le jeu |

La sélection du personnage détermine quelle unité sera placée lors du prochain clic sur le terrain.

## 9. Boucle principale du jeu

La fonction `main()` initialise Pygame, charge la configuration, prépare les polices et les images, puis crée une nouvelle partie.

Une boucle principale assure ensuite le fonctionnement continu du jeu.

À chaque itération :

1. Le temps écoulé depuis la dernière image est calculé.
2. Les événements du clavier, de la souris et de la fenêtre sont traités.
3. La logique de la partie est mise à jour avec `partie.avancer(dt)`.
4. Les éléments graphiques sont dessinés sur la surface logique.
5. La résolution est actualisée.
6. La surface logique est adaptée à la fenêtre réelle.
7. L'affichage est rafraîchi.

La fréquence d'affichage est limitée à 60 images par seconde.

Le temps `dt` est également limité à 0,05 seconde afin d'éviter des mises à jour trop importantes après un ralentissement.

## 10. Écrans de fin de partie

La partie peut se terminer de deux manières :

- **Victoire** : toutes les tours ennemies sont détruites (`partie.etat == "victoire"`).
- **Défaite** : toutes les tours du joueur sont détruites (`partie.etat == "defaite"`).

Dans les deux cas, la simulation s'arrête et un panneau noir est affiché au centre du terrain.

| État | Fonction | Message | Couleur du titre |
|---|---|---|---|
| Victoire | `dessiner_victoire()` | « VICTOIRE ! » | Jaune |
| Défaite | `dessiner_defaite()` | « DÉFAITE ! » | Rouge |

Les deux panneaux partagent la même mise en page (fonction interne `_dessiner_fin_partie`) et indiquent les commandes suivantes :

- **Espace** : recommencer une nouvelle partie ;
- **Échap** : quitter le jeu.

Les tours du joueur comme celles de l'ennemi peuvent atteindre zéro point de vie : il n'existe plus de plancher de protection à 15 %.

## 11. Gestion des erreurs et fermeture

La fonction principale utilise un bloc `try / except / finally`.

En cas d'erreur pendant l'exécution, celle-ci est enregistrée dans les journaux avec `log.exception()` puis transmise à nouveau.

La fonction `pygame.quit()` est appelée dans tous les cas lors de la fermeture du jeu.

Cela permet de libérer correctement les ressources utilisées par Pygame.

## 12. Conclusion

L'affichage de La Bataille des Tours repose sur une séparation entre la représentation graphique et la logique du jeu.

`affichage.py` se charge du dessin, `controles.py` des interactions et `jeu.py` de la boucle principale.

Le module `resolution.py` assure l'adaptation de l'affichage aux dimensions réelles de la fenêtre et la conversion des coordonnées de la souris.

Cette organisation facilite la maintenance du projet, garantit une présentation proportionnelle et permet de faire évoluer l'interface sans modifier directement les règles du jeu.