En passant du PC au mobile, la logique d'affichage change complètement.

### 1. La différence entre `px` (pixels) et `dp` (density-independent pixels)
* **Sur PC (px) :** Un pixel est un point lumineux physique sur l'écran. Un bouton de `48 px` sera gros sur un vieil écran et minuscule sur un écran 4K.
* **Sur Mobile (dp) :** Les téléphones ont des densités d'écran très différentes (certains ont 3 fois plus de pixels au centimètre que d'autres). Le **`dp`** (utilisé sur Android, l'équivalent du **`pt`** sur iOS) est une unité de mesure **virtuelle liée à la taille physique**. 1 dp = 1/160 inch.
  * L'objectif : **160 dp correspondent toujours à environ 1 pouce (2,54 cm)** dans le monde réel, peu importe le téléphone.
  * **La règle des 48 dp :** C'est la recommandation de Google (et 44 pt chez Apple). Elle correspond à environ **9 mm**, soit la taille de la pulpe d'un doigt humain. Cela garantit que le joueur ne ratera pas ses clics, même sur un petit téléphone.

*(Pour info, sur un téléphone moderne "moyen", 1 dp équivaut souvent à 2 ou 3 pixels réels).*

### 2. Quel est le rapport largeur/hauteur (ratio) standard ?
Aujourd'hui, les écrans de smartphones sont très allongés. Il n'y a plus un seul standard unique, mais une fourchette :
* **Le standard historique (16:9) :** Ex: `1080 × 1920` (ratio ~1.77). Encore très utilisé sur les tablettes et vieux téléphones, ou en tant que "zone de sécurité" (safe area).
* **Le standard moderne (19.5:9 ou 20:9) :** La majorité des téléphones récents (iPhone, Samsung Galaxy, etc.) ont un ratio autour de **20:9** (soit environ `1080 × 2400`).

### 3. Choix pour le duel

On part d'une simple résolution 16:9. On cherche des multiples de 16 !
Full HD: 1920 x 1080
HD 720p: 1280 x 720
XGA (en 4/3): 1024×768
qHD (quarter HP): 960 x 540
800 x 450 (on prefère 448 ou 432 divisible par 16!)
432p: 768 x 432

On part sur un terrain de largeur 432 px (16x27).
On prend un terrain de jeu au 4:3, soit une hauteur: 576 px.
On a pour du 16:9 de la marge en hauteur: 768 - 576 = 192 px.
On peut monter en 19.5:9 minimum donc en gardant 432 de large, on a une hauteur totale de 936.

Soit 936-576 = 360 px pour les infos.
  panneau: 160 px
  identité: 48 px (2fois)
  => il reste 104 px (2x52px)
    debug: 48 px (out en prod)
    bande noire: 2x28 px

LARGEUR_TERRAIN = 432
HAUTEUR_TERRAIN = 576

LARGEUR_LOGIQUE = LARGEUR_TERRAIN

HAUTEUR_ZONE_IDENTITE = 48
HAUTEUR_PANNEAU = 160
HAUTEUR_ZONE_DEBUG = 48

HAUTEUR_CONTENU_PARTIE = (
    HAUTEUR_TERRAIN
    + HAUTEUR_PANNEAU
)

LARGEUR_MIN = 432
HAUTEUR_MIN = 936

### Ratio du terrain

Le terrain ne doit pas être déformé.

Il faut conserver le ratio 4:3 partout, notamment dans :
- le dessin du terrain ;
- les positions des personnages ;
- les collisions et zones de placement ;
- la conversion des coordonnées tactiles ;
- les échanges réseau.
Les dimensions physiques du téléphone ne devront jamais modifier les coordonnées logiques du jeu.

### Questions

- Est-ce important d'avoir le terrain en 4:3 strict ?
Si on a besoin de plus de hauteur pour les zones identités, on peut envisager d'avoir un ratio de terrain plus faible !

On a à peu près 48 px pour la zone identité, on ne monte pas la résolution.