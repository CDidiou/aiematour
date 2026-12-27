# Thèmes et ressources

Les ressources visuelles et sonores appartiennent au client : le serveur n'en lit ni n'en distribue aucune. Un thème décrit l'identité visuelle et référence les fichiers qu'il utilise ; il ne définit aucune caractéristique de gameplay.

## Identifiants logiques

Le protocole ne transmet jamais de nom de fichier. Les images sont désignées par des identifiants logiques : nom du personnage en minuscules (`golem`), `tour`, `emoji_rire`, `emoji_grr`. Leur liste est publiée dans `contracts/ressources.json`. Chaque client associe ces identifiants à ses propres fichiers, embarqués avec lui.

## Thèmes du client Godot

Un thème est un fichier `resources/themes/<nom>.json` du dépôt du client. Les chemins qu'il contient sont relatifs à `resources/` et ne peuvent pas en sortir.

- Les sections `nom`, `game` et `images` sont obligatoires.
- Les images des six personnages (golem, ninja, archer, dragon, pirate, mage) sont obligatoires.
- Les polices, les sons et les autres images sont facultatifs : en leur absence, le client utilise un repli dessiné ou reste silencieux.

Le thème se choisit dans les réglages. Un thème refusé est signalé et le thème en place est conservé.

Les valeurs de gameplay (coûts, dégâts, portées, vitesses) ne doivent jamais être placées dans un thème.
