# Refonte de la gestion du display

Le jeu est conçu autour d'une largeur logique fixe (`LARGEUR_LOGIQUE`, 432 pixels, celle du terrain) et d'une hauteur logique totale qui est la somme des zones (`GameLayout.hauteur`, 832 pixels sans la zone de debug).
Il garde ses proportions et s'adapte à la fenêtre réelle, avec éventuellement des bandes noires.

## Principes

- `client/layout.py` est la **seule source** des dimensions et des rectangles de l'interface.
- `client/resolution.py` ne connaît que l'écran logique complet : mise à l'échelle et conversion de la souris.
- `common/terrain.py` décrit exclusivement le monde du jeu (positions des tours, zones de pose), jamais l'interface.
- `client/display.py` orchestre les rendus sans calculer lui-même la géométrie des zones.
- Chaque fonction de rendu reçoit une **surface locale** et travaille dans son propre repère (0, 0).
- Les clics suivent le chemin inverse : fenêtre réelle, écran logique, zone, repère local, avec une seule fonction de conversion.
- **Toute chose dessinée appartient à une seule zone.** Il n'y a pas de surcouche sur l'écran complet.

## Responsabilités

| Fichier | Responsabilité |
| --- | --- |
| `common/terrain.py` | Géométrie du terrain logique, positions des tours, zones de pose |
| `client/layout.py` | Dimensions et rectangles des zones, `position_locale` |
| `client/resolution.py` | Mise à l'échelle et conversion souris vers écran logique |
| `client/display.py` | Coordination du rendu (les zones, dont la zone de debug si activée) |
| `client/rendering/champ.py` | Dessin du terrain, rotation du camp B et son inverse, effets, fin de partie, confirmation de sortie |
| `client/rendering/panel.py` | Barre d'énergie (`dessiner_energie`), cartes et caractéristiques du personnage choisi (`dessiner_cartes`) |
| `client/rendering/identity.py` | Identités des deux joueurs, cases de réaction du joueur |
| `client/rendering/emoji.py` | Rendu des emoji avec la police du thème, repli ASCII et cache |
| `client/rendering/debug.py` | Zone de debug optionnelle (dernières lignes de messages techniques) |
| `client/effets.py` | Effets courts du terrain (emoji qui monte), état et âge, sans dessin |
| `client/ecran_session.py` | Crée les effets (réaction envoyée ou reçue) et charge la police d'emoji du thème |
| `client/game.py` | Initialisation de la fenêtre et ressources graphiques |

Le module du terrain s'appelle `champ.py` et non `terrain.py`, pour ne pas le confondre avec `common/terrain.py`.

```
aiematour/
├── common/
│   └── terrain.py
└── client/
    ├── layout.py
    ├── resolution.py
    ├── game.py
    ├── display.py
    ├── effets.py
    └── rendering/
        ├── champ.py
        ├── panel.py
        ├── identity.py
        ├── emoji.py
        └── debug.py
```

## Layout

Le layout connaît les zones. Les zones se suivent verticalement, sans trou ni chevauchement :

| Zone | Hauteur | Contenu |
| --- | --- | --- |
| `identite_haute` | 48 | Identité de l'adversaire (`HAUTEUR_ZONE_IDENTITE`) |
| `terrain` | 576 | Jeu, effets d'emoji, fin de partie, confirmation de sortie (`HAUTEUR_TERRAIN`) |
| `energie` | 32 | Barre d'énergie (`HAUTEUR_ENERGIE`) |
| `cartes` | 128 | Cartes des personnages et caractéristiques de la carte choisie (`HAUTEUR_CARTES`) |
| `identite_basse` | 48 | Identité du joueur à gauche, deux cases de réaction à droite |
| `debug` | 48 | Optionnelle : deux lignes de messages techniques (`HAUTEUR_ZONE_DEBUG`) |

L'énergie et les cartes sont deux zones distinctes, chacune avec son repère local : `HAUTEUR_PANNEAU` (160) n'est plus que leur somme et `GameLayout.panneau_bas` leur réunion, sans être une zone de dessin.

`GameLayout.creer(debug=False)` expose les rectangles ainsi que `LARGEUR_LOGIQUE` et la hauteur de l'écran logique (`hauteur`, zone de debug comprise si elle est activée).

**Invariants testés**, dans les deux modes (avec et sans debug) : l'union des rectangles couvre exactement `(0, 0, LARGEUR_LOGIQUE, HAUTEUR_LOGIQUE)`, sans chevauchement. Ils garantissent aussi que chaque `subsurface` est incluse dans la surface parente.

### Zone de debug

- Elle est choisie **au lancement seulement**, par une clé fixe de `config_app.yaml` (par exemple `debug: zone_messages: true`). Il n'y a pas d'activation à chaud : la hauteur logique ne change donc jamais pendant l'exécution, et `Resolution` n'a rien à recalculer.
- Elle est destinée à disparaître : tout le code qui la concerne tient dans `rendering/debug.py`, un tampon des dernières lignes et le paramètre `debug` du layout.
- Elle ne reçoit que les messages techniques de placement et d'autorisation. Les refus que le joueur doit voir (« hors zone de pose ») restent un retour visible sur le terrain.

## Séparation layout / resolution

La résolution ne connaît pas les hauteurs du terrain, du panneau ou des identités individuellement.
Elle redimensionne l'écran logique complet et convertit les coordonnées de la souris.

`Resolution` :
- ne reçoit pas les dimensions une à une dans son constructeur : elles proviennent de `layout.py` (`LARGEUR_LOGIQUE`, `HAUTEUR_LOGIQUE`) ;
- reçoit un layout déjà construit (avec ou sans debug), donc une seule hauteur logique pour toute la durée du programme ;
- remplace l'usage actuel de `LARGEUR_TERRAIN` comme largeur d'écran, qui est un couplage fortuit ;
- arrondit vers le bas et vérifie les limites, pour ne jamais renvoyer une coordonnée située juste en dehors de l'écran logique.

## Systèmes de coordonnées

| Espace | Origine | Utilisation |
| --- | --- | --- |
| Fenêtre réelle | Coin supérieur gauche physique | Pygame et affichage |
| Écran logique | (0, 0) | Ensemble de l'interface |
| Terrain | (0, 0) | Unités, tours, projectiles |
| Énergie | (0, 0) | Barre d'énergie |
| Cartes | (0, 0) | Cartes et caractéristiques |
| Identité | (0, 0) | Informations du joueur et cases de réaction |
| Debug | (0, 0) | Messages techniques (si activée) |

Noms de coordonnées :
- `x`, `y` : coordonnées logiques du jeu ;
- `screen_x`, `screen_y` : coordonnées dans la fenêtre réelle ;
- `terrain_x`, `terrain_y` : coordonnées locales au terrain ;
- `energie_x`, `energie_y` : coordonnées locales à la barre d'énergie ;
- `cartes_x`, `cartes_y` : coordonnées locales à la zone des cartes ;
- `identite_x`, `identite_y` : coordonnées locales à une zone d'identité.

## Coordonnées des clics

`Resolution.souris()` renvoie une position dans l'écran logique complet. Il faut ensuite déterminer dans quelle zone se trouve le clic.

```python
def position_locale(
    rectangle: pygame.Rect,
    position: tuple[int, int],
) -> tuple[int, int] | None:
    if not rectangle.collidepoint(position):
        return None
    return (position[0] - rectangle.x, position[1] - rectangle.y)


layout = GameLayout.creer()
position = resolution.souris(pygame.mouse.get_pos())
if position is not None:
    position_terrain = position_locale(layout.terrain, position)
    position_cartes = position_locale(layout.cartes, position)
    position_identite = position_locale(layout.identite_basse, position)
```

`position_locale` est définie dans `layout.py` et **tous** les clics passent par elle : terrain, cartes et cases de réaction. La barre d'énergie n'est pas cliquable. Plus aucun module de traitement des événements ne calcule une zone à la main.

### Rotation du camp B

Pour le camp B, `rendering/champ.py` tourne de 180° les **positions** (tours, soldats, tirs), pas l'image dessinée : sprites et barres de vie restent à l'endroit. Le clic doit donc subir la rotation inverse. La fonction de rotation et son inverse sont définies côte à côte dans ce module, et un test d'aller-retour vérifie, pour les deux camps, qu'un point converti dans un sens puis dans l'autre revient au point d'origine.

## Rendering

Chaque fonction reçoit une surface locale et ne connaît pas la position de cette surface dans l'écran complet.

### `rendering/champ.py`

- le fond du terrain ;
- la rivière (bande définie dans `common/terrain.py`, publiée dans `contracts/constantes.json`) ;
- les tours ;
- les soldats ;
- les projectiles ;
- les portées ;
- les barres de vie ;
- les effets d'emoji (voir plus bas) ;
- l'écran de fin de partie, en surimpression **sur le terrain uniquement** ;
- la confirmation de sortie, en surimpression sur le terrain uniquement.

La surface reçue fait exactement `LARGEUR_TERRAIN` × `HAUTEUR_TERRAIN` (432 × 576) et ne contient jamais le panneau ni les identités.
La rotation du terrain pour le camp B est réalisée dans ce module.

Quand une surimpression est affichée, ses boutons sont testés par `position_locale(layout.terrain, …)`. Après la fin de partie, le panneau est grisé et ses clics sont ignorés.

### `rendering/panel.py`

Deux fonctions, une par zone, qui reçoivent chacune la surface locale de leur zone.

`dessiner_energie` (zone `energie`) :

- le fond ;
- la barre d'énergie et son texte.

`dessiner_cartes` (zone `cartes`) :

- le fond ;
- les cartes et la carte sélectionnée ;
- les coûts ;
- les indications de touches ;
- les caractéristiques du personnage sélectionné.

Les coordonnées verticales sont relatives à la zone : `rectangle_energie()` et `rectangle_carte(index)` sont dans le repère de leur zone (`rectangle_carte(i).y == 0`), il n'y a plus de `HAUTEUR_TERRAIN + 32`.

### `rendering/identity.py`

Ce module affiche les deux joueurs. L'identité du joueur (zone basse) affiche en plus, sur le côté droit, **deux cases de réaction**.

Il n'y a plus de palette ni de bouton d'ouverture : la liste des réactions passe de 12 à 2 emoji, définis une seule fois dans `aiematour.common.reactions` (`REACTIONS`). La géométrie des deux cases (`GeometrieReactions`) se calcule dans le repère local de `identite_basse` à partir de `LARGEUR_LOGIQUE`. Les libellés de repli ASCII restent côté client.

### `client/effets.py` et effets d'emoji

L'état d'une réaction n'est plus un champ unique par camp (`_reaction_locale`, `_reaction_adverse`) mais une liste d'**effets** courts : emoji, camp d'origine (moi ou adversaire), âge, durée. Plusieurs peuvent coexister (une réaction par seconde, 2,5 s de durée).

- `effets.py` ne dessine rien : il crée les effets (`Effets.ajouter`), les fait vieillir (`mettre_a_jour`) et supprime ceux qui ont expiré. Une `colonne` (0 à 2) décale les effets créés à la suite pour qu'ils ne se superposent pas.
- `rendering/champ.py` dessine chaque effet comme une fonction pure de son âge (`position_effet`, `opacite_effet`) : l'emoji s'éloigne de son bord en ralentissant, reste opaque pendant 60 % de sa durée, puis s'estompe.
- Les effets sont dessinés **après la rotation** du camp B, en coordonnées locales du terrain : mon emoji part toujours du bas et monte, celui de l'adversaire part du haut et descend, sans rotation inverse.
- L'emoji est rendu une fois puis mis en cache (`RenduEmoji`, dans `rendering/emoji.py`), à la hauteur demandée : 40 px sur le terrain, 22 px dans les cases de réaction. En cas de police sans emoji, le libellé ASCII le remplace.
- Chaque emoji vient du thème, dans cet ordre : son image (`emoji_rire`, `emoji_grr` de `[images]`), puis le glyphe de la police `emoji` de `[polices]`, puis son libellé ASCII. La police n'est chargée (`GestionnaireRessources.police("emoji", …)`) que s'il manque une image, au premier effet ou à la première case dessinée. Aucune police n'est cherchée sur le système. Voir `resources/themes.md`.
- Détection d'un glyphe absent : `Font.metrics` répond aussi pour un glyphe manquant (le carré du caractère inconnu). `RenduEmoji` compare donc le rendu de l'emoji à celui d'un point de code qu'aucune police ne possède.
- En solo, la réaction est animée localement et rien n'est envoyé.

### `rendering/debug.py`

Dessine, quand la zone de debug existe, les deux dernières lignes du tampon de messages techniques. Il n'est appelé que si `layout.debug` n'est pas `None`.

## Simplification de `display.py`

La fonction `dessiner()` n'a pas à connaître la position des tours, la taille des cartes ou la hauteur de la rivière. Sa signature publique **ne change pas** pendant toute la refonte, pour que ses appelants (`ecran_session`, les tests) ne bougent pas. `debug_actif()` lit la clé de `config_app.yaml` une seule fois au lancement.

```python
"""Orchestration du rendu de la partie."""

import pygame

from aiematour.client.layout import GameLayout
from aiematour.client.rendering.champ import dessiner_champ
from aiematour.client.rendering.debug import dessiner_debug
from aiematour.client.rendering.identity import dessiner_identite
from aiematour.client.rendering.panel import dessiner_cartes, dessiner_energie


def dessiner(
    surface_jeu: pygame.Surface,
    polices,
    vue,
    choisi,
    images,
    resultat_action=None,
    theme=None,
    afficher_portee=True,
    aide_sortie="Échap : retour au menu",
    nom_joueur="Joueur",
    nom_adversaire="Adversaire",
    messages_debug=(),
):
    """Coordonne le dessin des zones de l'écran."""
    layout = GameLayout.creer(debug=debug_actif())

    # Chaque zone possède son propre repère local.
    identite_haute = surface_jeu.subsurface(layout.identite_haute)
    champ = surface_jeu.subsurface(layout.terrain)
    energie = surface_jeu.subsurface(layout.energie)
    cartes = surface_jeu.subsurface(layout.cartes)
    identite_basse = surface_jeu.subsurface(layout.identite_basse)
    zone_debug = (
        surface_jeu.subsurface(layout.debug) if layout.debug is not None else None
    )

    dessiner_identite(identite_haute, nom_adversaire, "Adversaire", theme)
    dessiner_champ(
        champ,
        vue,
        polices,
        images,
        theme,
        afficher_portee,
        resultat_action,
        aide_sortie,
    )
    dessiner_energie(energie, vue, polices[0], theme)
    dessiner_cartes(cartes, vue, choisi, images, polices[0], theme)
    dessiner_identite(identite_basse, nom_joueur, "Joueur", theme)
    if zone_debug is not None:
        dessiner_debug(zone_debug, polices, messages_debug)
```

`dessiner()` reçoit pour cela un paramètre facultatif `messages_debug=()` : la signature reste compatible avec les appelants actuels. Il en va de même de `effets=()` et `rendu_emoji=None`, ajoutés avec les effets d'emoji.

Les `subsurface` partagent les pixels de la surface parente et coûtent presque rien à créer à chaque image.

Évolution possible, hors périmètre de cette refonte : regrouper `polices`, `images` et `theme` dans un petit objet de contexte de rendu pour alléger des signatures de huit paramètres.

## Plan

Chaque étape est livrée en patch séparé, applicable sur la version courante de l'utilisateur, et laisse la suite de tests au vert.

0. **Filet de sécurité avant de toucher au code.**
   - Test d'invariants du layout (couverture exacte de l'écran logique, sans chevauchement).
   - Tests de clic actuels pour les deux camps (terrain, panneau, réactions).
   - Pas de comparaison de pixels : trop fragile. Les invariants et les clics suffisent.
1. **Centraliser les dimensions et les clics.**
   - 1a (livrée) : `layout.py` (rectangles, `LARGEUR_LOGIQUE`, `GameLayout.creer(debug=…)`, `position_locale`) ; `Resolution.depuis_layout` et souris arrondie vers le bas et bornée ; `game.py`, `display.py` et `ecran_session.py` lisent le layout.
   - 1b : déplacer `HAUTEUR_PANNEAU` hors de `common/terrain.py` (nécessite `ecrans_duel.py` et les tests qui l'importent) ; faire passer tous les clics par `position_locale` (nécessite `controls.py`, `ecrans_duel.py` et `application.py`).
2. **Réduire les réactions à 2 emoji et supprimer la palette.**
   - `REACTIONS` passe à deux valeurs, 😂 (RIRE) et 😡 (GRR) ; le `Literal` de `messages.py`, la liste `autorisees` de `session_duel.py` et `LIBELLES_REACTIONS` suivent. Le test de cohérence garde les trois copies synchronisées.
   - `GeometrieReactions` devient deux cases dans le repère de `identite_basse`. Le bouton, la palette et l'état `_palette_reactions` disparaissent.
   - Mise à jour de `protocol.md` (liste de deux emoji).
3. **Clarifier les surfaces.**
   - Introduire les sous-surfaces dans `dessiner()`, sans encore changer les rendus.
   - Les coordonnées sont converties zone par zone dans les étapes suivantes.
4. **Séparer les rendus, une zone par patch**, dans l'ordre :
   1. `rendering/identity.py`, avec les deux cases de réaction (le plus simple) ;
   2. `rendering/panel.py` ;
   3. `rendering/champ.py` (le plus risqué, à cause de la rotation du camp B et de son inverse).
5. **Effets, surimpressions et debug.**
   - `effets.py` et animation de l'emoji sur le terrain (livré : voir « Effets d'emoji »). L'énergie et les cartes sont deux zones du layout (livré).
   - Fin de partie et confirmation de sortie en surimpression du terrain.
   - Clé `debug: zone_messages: true` de `config_app.yaml`, lue au lancement, qui construit le layout avec la zone ; `rendering/debug.py` et zone de debug optionnelle ; séparation entre les refus visibles du joueur et les messages techniques.
6. **Vérification finale.**
   - Clics, touches, rotation, deux camps, redimensionnement de la fenêtre (bandes noires comprises), avec et sans debug.
   - Essai manuel sous Windows.

## Critères de fin

- Aucune constante de hauteur ou de position de zone en dehors de `layout.py`.
- Aucun élément dessiné en dehors de sa zone : plus de surcouche sur l'écran complet.
- Aucune conversion de clic en dehors de `Resolution.souris()` et `position_locale`.
- `dessiner()` ne contient plus aucun calcul de géométrie.
- La signature publique de `dessiner()` est inchangée.
- Tests d'invariants du layout (avec et sans debug), de clic par zone et d'aller-retour de rotation pour les deux camps. Tous les tests de clic et de rendu raisonnent en **coordonnées logiques** : la position envoyée aux contrôles est celle de l'écran logique, jamais un point local d'une zone, et aucun test ne neutralise `position_locale`.
- Une seule liste d'emoji, gardée cohérente par le test de cohérence entre `reactions.py`, `messages.py`, `session_duel.py` et `ecran_session.py`.