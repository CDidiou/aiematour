# Thèmes et ressources

Les ressources visuelles et sonores sont séparées des règles du jeu. Un thème décrit l'identité visuelle de l'application et référence les fichiers qu'il utilise ; il ne définit aucune caractéristique de gameplay.

## Configuration

La configuration générale de l'application désigne le répertoire racine des ressources. Les préférences utilisateur sélectionnent le thème actif et les paramètres de fenêtre. Le thème est un fichier TOML placé dans `resources/themes/`.

Le thème regroupe :

- les couleurs générales et celles du menu ;
- les couleurs du terrain, des camps et de l'interface de jeu ;
- les couleurs des écrans de résultat et les effets visuels ;
- les références aux images, polices et sons.

Les chemins des ressources sont relatifs au répertoire `resources/`. Ils ne peuvent pas sortir de cette racine, y compris au moyen d'un lien symbolique.

## Ressources obligatoires et facultatives

Les six images de personnages — golem, ninja, archer, dragon, pirate et mage — sont obligatoires pour un thème valide. Leur déclaration et leur présence physique sont requises.

Les polices, les sons et les images décoratives ou d'interface sont facultatifs. Leur absence doit permettre à l'application de continuer avec une solution de remplacement ou sans la ressource concernée.

## Images d'emoji de réaction

Les clés de la section `[images]` sont les identifiants logiques du jeu : nom du personnage en minuscules (`golem`), `tour`, `emoji_rire`, `emoji_grr`. Le protocole ne transmet jamais de nom de fichier ; la correspondance est publiée dans `contracts/ressources.json`. Les images sont embarquées avec le client.

Les deux emoji de réaction se déclarent comme des images dans la section `[images]` du thème. C'est la solution à préférer : elle ne dépend d'aucune police ni de la FreeType de Pygame-ce (certaines versions ne décodent pas les polices à bitmaps PNG comme Noto Color Emoji : « Couldn't find glyph »).

| Nom | Emoji | Fichier conseillé |
| --- | --- | --- |
| `emoji_rire` | 😂 | `images/interface/emoji_rire.png` |
| `emoji_grr` | 😡 | `images/interface/emoji_grr.png` |

```toml
[images]
emoji_rire = "images/interface/emoji_rire.png"
emoji_grr = "images/interface/emoji_grr.png"
```

Images PNG transparentes, carrées, de 128 × 128 pixels ; le client les réduit à 22 px dans les cases de réaction et à 40 px sur le terrain. Pour chaque emoji, l'ordre est : image du thème, puis glyphe de la police `emoji`, puis libellé ASCII. La police n'est chargée que s'il manque une image.

## Polices

Les polices sont déclarées dans la section `[polices]` du thème, par un nom logique et un chemin relatif à `resources/`. Le client n'en cherche aucune sur le système : toute police vient du thème.

| Nom | Usage | Repli si absente |
| --- | --- | --- |
| `normale` | Textes de l'interface de jeu | Police système de Pygame |
| `titre` | Titres | Police système de Pygame, en gras |
| `emoji` | Emoji de réaction sans image dans `[images]` | Libellé ASCII (RIRE, GRR) à la place de l'emoji |

```toml
[polices]
emoji = "polices/NotoColorEmoji.ttf"
```

Une police qui ne contient pas l'emoji (c'est le cas de la police par défaut de Pygame) est détectée : le libellé ASCII s'affiche à la place, jamais le carré du caractère manquant. Les polices d'emoji en couleur à bitmaps (Noto Color Emoji) s'affichent en couleur avec le client Pygame-ce ; elles ont une taille propre, indépendante de celle demandée : le client réduit l'emoji à la taille voulue.

Les sections qui définissent l'identité visuelle du thème sont obligatoires : nom, couleurs générales, menu et paramètres visuels du jeu. Les sections de polices et de sons peuvent être absentes.

## Chargement et cycle de vie

Le thème TOML est lu et validé au démarrage du contexte client. Les ressources physiques sont chargées à la demande et mises en cache pour éviter les chargements répétés. Le client peut également précharger les ressources nécessaires à un écran.

Le client utilise les adaptateurs graphique et audio Pygame. Le gestionnaire de ressources possède ses adaptateurs et libère ses ressources à la fermeture. La section `[menu]` d'un thème n'est plus lue par le client Pygame, dont les écrans de menu ont une palette fixe.

Une erreur de structure du thème, un chemin interdit ou l'absence d'une image obligatoire empêche le chargement du thème. Une ressource facultative indisponible produit un avertissement et un comportement de remplacement.

## Principes de personnalisation

Un thème peut modifier l'apparence sans modifier les règles du jeu ni le protocole réseau. Les valeurs de gameplay — coûts, dégâts, portées, vitesses et autres paramètres de combat — ne doivent jamais être placées dans un thème.

Les fichiers graphiques et sonores sont des données de distribution : ils doivent accompagner l'application dans toute installation ou paquet distribué. La présence d'un chemin dans le thème ne garantit pas, à elle seule, que le fichier est inclus dans un paquet.
