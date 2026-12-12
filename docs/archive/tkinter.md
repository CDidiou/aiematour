# Tkinter : différence entre `tk` et `ttk`

Tkinter propose deux familles de widgets : les widgets classiques `tk` et les widgets thématiques `ttk` (*Themed Tk*).

## 1. Différences

| Caractéristique | `tk` | `ttk` |
|---|---|---|
| Apparence | Classique | Adaptée aux thèmes |
| Intégration système | Limitée | Meilleure |
| Personnalisation des couleurs | Directe (`bg`, `fg`) | Via `ttk.Style` |
| Personnalisation du style | Simple | Plus structurée |
| États des widgets | Oui | Oui |

### Exemple avec `tk.Button`

```python
tk.Button(
    root,
    text="JOUER",
    bg="#2E8B57",
    fg="white",
    command=lancer_jeu,
)
```

### Exemple avec `ttk.Button`

```python
style = ttk.Style()

style.configure(
    "Game.TButton",
    font=("Arial", 16, "bold"),
    padding=10,
)

ttk.Button(
    root,
    text="JOUER",
    style="Game.TButton",
    command=lancer_jeu,
)
```

## 2. Recommandation pour AieMaTour

Privilégier **`ttk` pour les composants d'interface classiques**, afin de bénéficier d'une apparence plus homogène et d'une meilleure intégration avec les thèmes.

Widgets recommandés :

- `ttk.Frame`
- `ttk.Label`
- `ttk.Button`
- `ttk.Treeview`
- `ttk.Scrollbar`
- `ttk.Entry`

Conserver les widgets `tk` pour les composants nécessitant des fonctionnalités spécifiques, notamment :

- `tk.Canvas` pour le dessin et les animations.
- `tk.Text` pour les zones de texte personnalisées.

## 3. Convention de développement

Pour le projet AieMaTour :

**Règle générale : utiliser `ttk` par défaut et `tk` lorsque ses fonctionnalités spécifiques sont nécessaires.**

Cette convention permet de conserver une interface cohérente, tout en gardant la souplesse nécessaire au développement d'un jeu avec Tkinter.

Attention : la personnalisation visuelle de `ttk` dépend du thème actif et de la plateforme.