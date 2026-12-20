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

Les sections qui définissent l'identité visuelle du thème sont obligatoires : nom, couleurs générales, menu et paramètres visuels du jeu. Les sections de polices et de sons peuvent être absentes.

## Chargement et cycle de vie

Le thème TOML est lu et validé au démarrage du contexte client. Les ressources physiques sont chargées à la demande et mises en cache pour éviter les chargements répétés. Le client peut également précharger les ressources nécessaires à un écran.

Le client utilise les adaptateurs graphique et audio Pygame. Le gestionnaire de ressources possède ses adaptateurs et libère ses ressources à la fermeture. La section `[menu]` d'un thème n'est plus lue par le client Pygame, dont les écrans de menu ont une palette fixe.

Une erreur de structure du thème, un chemin interdit ou l'absence d'une image obligatoire empêche le chargement du thème. Une ressource facultative indisponible produit un avertissement et un comportement de remplacement.

## Principes de personnalisation

Un thème peut modifier l'apparence sans modifier les règles du jeu ni le protocole réseau. Les valeurs de gameplay — coûts, dégâts, portées, vitesses et autres paramètres de combat — ne doivent jamais être placées dans un thème.

Les fichiers graphiques et sonores sont des données de distribution : ils doivent accompagner l'application dans toute installation ou paquet distribué. La présence d'un chemin dans le thème ne garantit pas, à elle seule, que le fichier est inclus dans un paquet.
