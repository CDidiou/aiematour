# Thèmes et ressources

Un thème décrit l'identité visuelle et référence les fichiers qu'il utilise ; il ne définit aucune caractéristique de gameplay. Le serveur de jeu n'en lit ni n'en distribue aucun : le thème `classic` est embarqué dans le client, les autres sont publiés par le **serveur de joueurs** et téléchargés par le client.

## Identifiants logiques

Le protocole ne transmet jamais de nom de fichier. Les images sont désignées par des identifiants logiques : nom du personnage en minuscules (`golem`), `tour`, `emoji_rire`, `emoji_grr`. Leur liste est publiée dans `contracts/ressources.json`. Chaque client associe ces identifiants à ses propres fichiers.

## Définition d'un thème

Un thème est un dossier avec un fichier `theme.json` et les fichiers qu'il désigne, par des chemins relatifs qui ne sortent pas du dossier. Celui du thème classique est `resources/themes/classic.json` du dépôt du client.

- `nom` est obligatoire ; les sections `general`, `menu` et `game` portent les couleurs et la mise en page.
- Les images des six personnages (golem, ninja, archer, dragon, pirate, mage) sont obligatoires.
- Les autres images, les polices et les sons sont facultatifs : un thème publié qui n'en fournit pas reprend ceux du thème classique.

Les valeurs de gameplay (coûts, dégâts, portées, vitesses) ne doivent jamais être placées dans un thème.

## Publication

L'administrateur publie un dossier pour un serveur de jeu, avec les commandes `theme` du serveur de joueurs (voir son `README.md`). La publication est contrôlée, numérotée et **immuable** : modifier un thème en crée une nouvelle. `classic` ne se publie pas. Le thème `medieval` est fourni dans le dépôt du serveur de joueurs (`themes/medieval/`).

| Ressource | Formats | Poids | Plus grand côté |
|---|---|---|---|
| Personnages, `tour`, réactions | PNG, WebP | 100 Kio | 256 px |
| Images `menu` et `terrain` | PNG, WebP | 512 Kio | 1536 px |
| Polices | TTF | 1 Mio | |
| Sons | WAV, OGG (Vorbis) | 4 Mio | |
| Thème entier | | 8 Mio | |

Le format est lu dans le fichier, pas dans son nom. Le manifeste d'une publication donne, pour chaque ressource, son identifiant (`images.golem`), son format, sa taille et son empreinte SHA-256 ; il est décrit par `contrat/api.yaml` du serveur de joueurs.

## Retour en arrière et thème par défaut

`theme historique` liste les publications. `theme revenir` crée une **nouvelle** publication avec le contenu d'une ancienne (par défaut, la dernière différente de l'actuelle) : les publications restent immuables et les fichiers déjà en cache sont réutilisés. `theme defaut` choisit le thème des joueurs qui n'ont rien choisi, sans redémarrage ; il prend le pas sur `theme_defaut` de la configuration.

## Choix et téléchargement

- Le thème se choisit sur l'écran **Solo / Duel** et dans le **salon** d'un duel, avec un aperçu des six personnages sur le terrain ; le choix est mémorisé **par serveur de jeu**. Sans choix, le client prend le thème par défaut du serveur (`theme_defaut`), sinon le classique.
- Le thème est téléchargé dès le choix du serveur. Solo, Duel et « Prêt » attendent la fin.
- Chaque fichier est rangé dans le cache sous son empreinte, après contrôle de sa taille et de son contenu. Un thème n'est appliqué que complet.
- Un thème déjà téléchargé est réutilisé, même si le téléchargement est impossible.
- Un échec est affiché : le joueur réessaie ou choisit le thème classique. Il n'y a pas de repli silencieux.
- Le thème ne change ni pendant une partie, ni dans le salon une fois « Prêt » : la partie peut commencer à tout moment. Les spectateurs n'ont pas de sélecteur au salon.
