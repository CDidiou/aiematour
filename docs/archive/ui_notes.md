> **Document historique (D6, 2026-12-13).** Notes de conception de la structure de `classic.toml` et de la dérivation des couleurs du menu. Leur contenu est appliqué : structure du thème dans `resources/architecture.md` §4, dérivation dans `client/menu/menu.py` (`_ajuster_luminosite`, `_palette_menu`). Conservé pour les exemples de palettes (médiéval, néon), utiles pour un futur deuxième thème (`development/status.md` §4).

## 1. Structure recommandée pour `classic.toml`

On peut séparer:

- section générale (partagée):  general, police, image, sons
- section dédiée: menu, game, game.terrain, game.hud, game.effets, game.resultats

### Sections globales (partagées)

Regroupent l'identité du thème et les ressources physiques communes :

* `[nom]` : `valeur`, `description`
* `[general]` : couleurs générales de repli (`fond`, `texte`, `texte_secondaire`)
* `[polices]`, `[images]`, `[sons]` : chemins relatifs vers les ressources sous `resources/`

### Section `[menu]` (courte et expressive)

Conçue autour de quelques rôles clés complétés par les réglages d'affichage propres au menu :

* **Rôles couleurs :** `fond`, `surface`, `accent`, `primaire`, `secondaire`, `texte`
* **Options d'affichage :** `afficher_image`, `taille_titre` (et éventuellement l'identifiant d'image si activé)

### Sections dédiées au jeu (`[game]`, `[game.terrain]`, `[game.hud]`, `[game.resultats]`, `[game.effets]`)

Le jeu combine une ambiance thématique avec des **repères fonctionnels** indispensables à la lecture de l'action :

* `[game]` : éléments transverses de la vue de jeu (ex. `selection`)
* `[game.terrain]` : espace de jeu et camps (`terrain`, `riviere`, `camp_a`, `camp_b`, `neutre`)
* `[game.hud]` : bandeau d'interface et informations (`surface`, `energie`, `texte`, `taille_police`)
* `[game.resultats]` et `[game.effets]` : couleurs de fin de partie et opacités de portée

---

## 2. Menu : peu de clés, fort impact visuel

Plutôt que de multiplier les paramètres widget par widget ou écran par écran, l'approche retenue repose sur **une palette courte d'intentions visuelles** :

* **Un « effet thème » immédiat :** changer quelques couleurs structurantes transforme l'ambiance globale d'un seul bloc, au lieu d'ajuster des micro-détails isolés.
* **Moins de configuration répétitive :** éviter les sous-sections éparpillées quand les mêmes rôles (`fond`, `surface`, `accent`, `texte`) peuvent être réutilisés à travers les vues.
* **Dérivation côté code :** les variantes d'état (survol, bordures, surfaces assombries/éclaircies) sont calculées automatiquement à partir des couleurs de base via un ajustement de luminosité (`_ajuster_luminosite`), centralisé dans une palette construite à un seul endroit.
* **Séparation des responsabilités :**
* `chargeur_theme.py` vérifie la sécurité des chemins et l'existence des fichiers ressources sur le disque, tandis que les adaptateurs/gestionnaires chargent les médias.
* `theme.py` porte la structure des sections et la validation des données (avec des valeurs par défaut sûres pour garder la compatibilité).
* Les règles métier restent indépendantes de l'UI ; l'agencement et le rendu s'appuient sur les couleurs/styles résolus.


### Dériver une couleur (éclaircir ou assombrir en Python pur)

En Python standard, convertir `#RRGGBB` en RGB puis multiplier ou déplacer chaque canal vers `255` (éclaircir) ou `0` (assombrir) suffit pour générer :

* une couleur de **survol** (légèrement plus claire ou plus sombre que le bouton),
* une **bordure** subtilement contrastée,
* une variante assombrie pour un panneau ou un champ.

```python
def _ajuster_luminosite(hex_couleur: str, delta: int) -> str:
    """Décale chaque composante RGB de `delta` (-255 à +255) en bornant sur [0, 255]."""
    hex_propre = hex_couleur.lstrip("#")
    if len(hex_propre) != 6:
        return hex_couleur
    r = max(0, min(255, int(hex_propre[0:2], 16) + delta))
    g = max(0, min(255, int(hex_propre[2:4], 16) + delta))
    b = max(0, min(255, int(hex_propre[4:6], 16) + delta))
    return f"#{r:02X}{g:02X}{b:02X}"
```


* **Survol d'un bouton :** `_ajuster_luminosite(couleur_base, +24)` (ou `-24` si la couleur est déjà très claire).
* **Bordure de panneau ou de carte :** `_ajuster_luminosite(surface, +35)` ou la couleur `accent` elle-même pour un rendu très typé.
* **Fond de champ / zone secondaire :** `_ajuster_luminosite(surface, -12)` pour créer du relief sans ajouter de clé dans le `.toml`.

### Un menu avec 13 propriétés dérivées

```python
def _palette_menu(theme) -> dict:
    menu_cfg = theme.menu  # ex. fond, surface, accent, primaire, secondaire, texte
    surface = str(menu_cfg.surface)
    primaire = str(menu_cfg.primaire)
    secondaire = str(menu_cfg.secondaire)
    accent = str(menu_cfg.accent)

    return {
        "fond": str(menu_cfg.fond),
        "surface": surface,
        "surface_foncee": _ajuster_luminosite(surface, -12),
        "bordure": _ajuster_luminosite(surface, 35),
        "accent": accent,
        "accent_survol": _ajuster_luminosite(accent, 24),
        "primaire": primaire,
        "primaire_survol": _ajuster_luminosite(primaire, 24),
        "secondaire": secondaire,
        "secondaire_survol": _ajuster_luminosite(secondaire, 24),
        "bouton": _ajuster_luminosite(surface, 18),
        "bouton_survol": _ajuster_luminosite(surface, 36),
        "texte": str(menu_cfg.texte),
    }
```

Les menus dérivés peuvent être:

-  Rendu classique arcade
fond = "#5AA050", surface = "#282837", accent = "#C846D2", primaire = "#DC3C3C", secondaire = "#326EE6", texte = "#FFFFFF"

-  Rendu medieval
fond = "#1E1A16", surface = "#2C241D", accent = "#D4A024", primaire = "#B83A2D", secondaire = "#3B5978", texte = "#F5EFE2"

-  Rendu neon moderne
fond = "#12131F", surface = "#1D1F33", accent = "#00E5C3", primaire = "#FF3B6B", secondaire = "#5C6BC0", texte = "#FFFFFF"

---

## 3. Section game avec peu de clefs

[game]
selection = "#FFE600"

[game.terrain]
terrain = "#5AA050"
riviere = "#4696D2"
camp_a = "#326EE6"
camp_b = "#DC3C3C"

[game.hud]
surface = "#282837"
energie = "#C846D2"
texte = "#FFFFFF" # pour le contraste !

[game.resultats]
victoire = "#64EB82"
defaite = "#FF7373"
egalite = "#DCDCDC"

[game.effets]
portee_alpha = 45
contour_portee_alpha = 120

---

## 4. Points de vigilance avant d'implémenter

* **Dérivation et contrastes extrêmes :** l'ajustement de luminosité (`+delta` / `-delta`) fonctionne très bien sur des teintes moyennes ou sombres, mais il faut penser à inverser le sens du décalage si une couleur de base est déjà très claire ou très sombre, et vérifier le contraste du texte sur les boutons.
* **Périmètre des clés :** il faut garder dans le `.toml` uniquement ce qui mérite d'être personnalisé d'un thème à l'autre, et laissez au code (ou aux valeurs par défaut de `theme.py`) ce qui relève de la mise en page ou d'une variante automatique.