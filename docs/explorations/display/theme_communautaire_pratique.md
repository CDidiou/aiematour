# Aie Ma Tour — Personnalisation graphique et portraits communautaires

## 1. Cible du projet et philosophie

La cible de référence est volontairement modeste :

- un déploiement familial d'environ **10 personnes** ;
- **deux serveurs de jeu**, chacun proposant son propre univers graphique ;
- le thème classique reste disponible ;
- les deux serveurs proposent donc deux thèmes supplémentaires ;
- six personnages dans le jeu : Golem, Ninja, Archer, Dragon, Pirate et Mage.

La ligne directrice est de **faire au plus simple**. Aie Ma Tour est un petit jeu 2D avec des sprites de petite taille. Il ne faut pas construire une plateforme industrielle de gestion de contenus ou de communautés pour répondre à ce besoin.

On privilégie :
- quelques images PNG et des fichiers de configuration simples ;
- Players comme point central de stockage et de distribution ;
- le système de thèmes déjà présent dans Godot ;
- un téléchargement des seules ressources manquantes ou modifiées ;
- une gestion des consentements compréhensible, limitée aux deux serveurs ;
- une génération d'images asynchrone, effectuée par l'administrateur avec un service d'IA externe.

La complexité recherchée est **faible à moyenne**. La sécurité et le respect du consentement restent indispensables, mais les mécanismes techniques doivent rester proportionnés à une dizaine de joueurs.

## 2. Personnages et portraits

Le jeu comporte six personnages :
- Golem
- Ninja
- Archer
- Dragon
- Pirate
- Mage

Le joueur peut fournir un selfie afin de créer une série de six portraits personnalisés, un par personnage.

Le visage doit rester reconnaissable et les attributs visuels propres à chaque personnage doivent être conservés. Les portraits servent principalement aux fiches, menus, cartes et interfaces. Il n'est pas nécessaire de remplacer les sprites animés utilisés sur le champ de bataille.

Les sprites animés classiques peuvent donc rester inchangés.

## 3. Génération des portraits : fonctionnement différé

La génération d'images utilise un **service d'IA externe**. Players conserve les données nécessaires et l'administrateur réalise les opérations de génération ; il n'est pas prévu de développer ou d'héberger un modèle d'IA.

Le processus est volontairement asynchrone :

1. Le joueur envoie son selfie à Players.
2. L'administrateur récupère le selfie et prépare, à l'aide du service externe, les six propositions génériques.
3. Il dépose les six images générées dans Players.
4. Quelques heures plus tard, le joueur retrouve les propositions dans son client.
5. Le joueur accepte la série ou la refuse.
6. En cas de refus, il peut envoyer un nouveau selfie et recommencer le processus.

Il n'y a **aucune génération d'image dans le protocole de jeu en temps réel**. Le client ne dialogue pas avec le service d'IA. Il consulte simplement Players pour savoir si des propositions sont disponibles et pour transmettre la décision du joueur.

La même logique différée s'applique à une éventuelle personnalisation pour un serveur particulier : l'administrateur prépare les images en dehors du jeu, les dépose dans Players, puis le joueur les accepte ou les refuse ultérieurement.

Cette organisation évite de gérer des tâches longues, des files de génération ou des échanges interactifs complexes dans le client.

## 4. Consentement : règle simple adaptée à deux serveurs

Le consentement est limité à ce qui est nécessaire.

Il existe deux décisions distinctes :

- **Portraits génériques** : le joueur accepte ou refuse l'utilisation de son selfie pour produire ses six portraits.
- **Utilisation sur un serveur** : le joueur accepte ou refuse l'utilisation de ses portraits dans chacun des deux serveurs.

Le joueur peut donc autoriser l'utilisation sur le serveur A et la refuser sur le serveur B.

Pour rester simple :
- une participation à une communauté est matérialisée par un état actif/inactif pour chaque serveur ;
- l'accord d'utilisation des portraits est enregistré séparément pour chacun des deux serveurs ;
- le joueur peut retirer son accord depuis son compte ;
- l'administrateur ne peut jamais passer outre un refus ou un retrait.

Il n'est pas nécessaire de créer un système général de consentements paramétrables, ni une gestion complexe de dizaines de communautés.

## 5. Conservation et suppression des selfies

Le selfie original est conservé dans Players tant que le joueur ne demande pas sa suppression.

Le selfie est distinct des portraits générés.

La suppression du selfie entraîne la suppression :
- du selfie original ;
- des six portraits génériques ;
- des portraits spécifiques éventuellement créés pour les deux serveurs.

Les portraits concernés cessent alors d'être distribués. Si un portrait est utilisé dans la composition d'un serveur, Players le remplace par le portrait standard correspondant lors de la prochaine synchronisation.

Le retrait d'un seul serveur est différent de la suppression globale : il ne modifie pas les droits et portraits du second serveur.

Pour cette petite installation, une procédure de suppression simple dans Players et un nettoyage des fichiers associés suffisent. Les sauvegardes doivent néanmoins être prises en compte dans la procédure de suppression.

## 6. Communautés et choix des représentants

Chaque serveur possède sa propre composition communautaire.

L'administrateur choisit manuellement les six représentants :
- un emplacement pour chacun des six personnages ;
- un même joueur peut représenter plusieurs personnages ;
- un personnage peut conserver son portrait standard ;
- la composition peut être modifiée puis publiée.

L'appartenance à une communauté ne signifie pas automatiquement que le joueur est sélectionné comme représentant.

La validation d'un portrait par le joueur et son choix comme représentant sont deux opérations distinctes.

## 7. Modération et droits

Pour une communauté familiale d'une dizaine de personnes, la modération peut rester élémentaire.

- L'administrateur du serveur accepte ou refuse un portrait pour son serveur.
- L'administrateur central de Players peut bloquer un portrait si nécessaire.
- Un refus local ne concerne que le serveur concerné.
- Un blocage central prévaut sur une acceptation locale.
- Aucun administrateur ne peut réactiver une autorisation retirée par le joueur.

Les états peuvent être réduits à :
- en attente de décision du joueur ;
- accepté par le joueur ;
- refusé par le joueur ;
- autorisé ou refusé pour un serveur ;
- bloqué par l'administrateur central.

Pas besoin, au départ, d'un système élaboré de recours, de motifs multiples ou de sanctions graduées.

## 8. Retrait et remplacement des portraits

La règle doit être fiable, mais sa mise en œuvre peut être simple.

Lorsqu'un joueur retire son autorisation sur un serveur, ou lorsqu'un portrait est bloqué :
- Players vérifie si le portrait figure dans la composition de ce serveur ;
- si oui, la composition distribuée utilise le portrait standard du personnage ;
- la composition choisie par l'administrateur reste enregistrée, mais la composition réellement distribuée respecte les autorisations.

La prochaine publication de l'administrateur peut ensuite remplacer proprement l'emplacement concerné.

Une partie déjà commencée peut se terminer avec les ressources déjà chargées. Les nouveaux tickets et les prochaines synchronisations appliquent les restrictions. Une image déjà téléchargée sur un appareil ne peut pas être effacée à distance de façon garantie ; elle ne doit simplement plus être redistribuée.

## 9. Thèmes graphiques et packs de ressources

Il existe trois univers graphiques :
- le thème classique ;
- le thème du serveur A ;
- le thème du serveur B.

Chaque thème est un ensemble simple de ressources :
- images et décors ;
- palettes de couleurs ;
- éléments d'interface ;
- portraits standards ;
- éventuellement polices et sons.

Le choix retenu est l'upload direct vers Players. L'administrateur dépose les fichiers de chaque serveur dans son espace d'administration Players.

Players stocke les ressources et les rend disponibles au client. Le serveur Python n'a pas à intervenir dans la publication des packs.

Le client Godot possède déjà un mécanisme de thèmes et des identifiants logiques de ressources. Il faut donc s'appuyer sur ce mécanisme plutôt que d'introduire un nouveau système graphique.

Les contraintes de fichiers doivent rester raisonnables : formats courants, dimensions adaptées au jeu, poids limités et vérification élémentaire des fichiers. Les portraits et sprites étant petits, il n'y a pas lieu de prévoir une chaîne de traitement graphique lourde.

## 10. Publication et versions : version simple

Chaque serveur dispose d'un pack graphique courant et d'une composition communautaire courante.

Une publication crée une nouvelle version. Il suffit de conserver :
- la version actuellement publiée ;
- éventuellement la version précédente pour permettre un retour arrière simple.

Il n'est pas nécessaire de construire un système complexe de branches, de versions historiques ou de validation à plusieurs étapes.

La publication du pack graphique et celle de la composition communautaire restent deux opérations distinctes, même si elles peuvent être réalisées dans la même session d'administration.

## 11. Tickets, manifestes, téléchargement et cache

Le client Godot choisit le serveur et demande un ticket à Players. Il peut aussi communiquer la liste des ressources déjà présentes dans son cache.

Players vérifie les droits du joueur pour le serveur demandé et renvoie :
- le ticket de jeu ;
- la référence du thème et de la composition autorisés ;
- un manifeste simple listant les fichiers nécessaires et leur empreinte.

Godot compare le manifeste avec son cache local et télécharge uniquement les fichiers manquants ou modifiés. Une empreinte SHA-256 suffit pour vérifier qu'un fichier correspond à la version annoncée.

Le cache distingue au minimum le thème et le serveur, afin de ne pas mélanger les deux univers.

Le client contacte Players en HTTPS pour le ticket et les ressources, puis le serveur Python pour jouer.

Players ne peut pas lire le disque du client : Godot connaît son cache et effectue la comparaison locale.

## 12. Répartition des responsabilités entre les trois dépôts

### AieMaTour-Players

Players gère :
- les comptes et les serveurs connus ;
- les selfies et portraits ;
- les décisions des joueurs ;
- les droits d'utilisation par serveur ;
- les compositions communautaires ;
- les packs graphiques ;
- les manifestes, tickets et téléchargements.

Players reste le point central de cette fonctionnalité.

### AieMaTour-Godot

Godot gère :
- le choix du serveur ;
- l'envoi du selfie et la consultation des propositions ;
- l'acceptation ou le refus des portraits ;
- la consultation des droits et du manifeste ;
- le téléchargement et le cache des ressources ;
- l'application du thème et l'affichage des portraits.

Le client ne contacte pas le service d'IA.

### aiematour — serveur Python

Le serveur Python conserve son rôle actuel :
- règles du jeu ;
- simulation ;
- salons et parties ;
- validation du ticket signé.

Il n'a pas à gérer les selfies, les portraits, les packs graphiques ou les manifestes. Il ne communique pas directement avec Players pour ces fonctionnalités.

## 13. Architecture générale simplifiée

```text
                    PLAYERS
    Comptes · serveurs · droits · portraits
      packs graphiques · manifestes · tickets
                      |
             HTTPS : ressources
                      |
                      v
                 CLIENT GODOT
       Cache · thèmes · portraits · interface
                      |
           WebSocket : partie en cours
                      |
                      v
               SERVEUR PYTHON
           Règles · salons · simulation


       ADMINISTRATEUR ----> SERVICE IA EXTERNE
          |                         |
          | selfie / images          |
          +------> PLAYERS <---------+
```

La génération d'images est une opération d'administration différée. Elle est totalement séparée du déroulement d'une partie.

## 14. Traçabilité minimale

Players conserve un journal simple des opérations utiles :
- dépôt ou remplacement d'un selfie ;
- dépôt des propositions de portraits ;
- acceptation ou refus par le joueur ;
- autorisation ou retrait pour un serveur ;
- acceptation ou blocage d'un portrait ;
- modification et publication d'une composition ;
- publication d'un pack graphique.

Pour une petite installation familiale, un journal daté indiquant l'auteur, le joueur concerné, le serveur éventuel et l'opération suffit. Il ne faut pas conserver inutilement les images supprimées.

## 15. Évaluation de la complexité et prix technique

La cible de dix personnes et deux serveurs permet de limiter fortement l'ambition technique.

| Élément | Complexité visée |
|---|---|
| Deux packs graphiques supplémentaires | Faible |
| Chargement et cache des ressources Godot | Faible à moyenne |
| Six portraits génériques par joueur | Moyenne |
| Génération par service d'IA externe, effectuée manuellement | Faible à moyenne côté intégration ; coût externe variable |
| Consentement par serveur | Faible |
| Sélection des six représentants | Faible |
| Modération locale et blocage central | Faible à moyenne |
| Retrait et remplacement par le portrait standard | Moyenne |
| Adaptation du serveur Python | Très faible, voire nulle pour les portraits et thèmes |

Le principal travail se situe dans Players, puis dans l'intégration du téléchargement et de l'application des ressources dans Godot.

Le projet devient inutilement coûteux si l'on ajoute :
- génération d'images en temps réel ;
- hébergement d'un modèle d'IA ;
- automatisation complète de la chaîne de génération ;
- gestion sophistiquée de multiples rôles administratifs ;
- distribution complexe de ressources ;
- synchronisation en temps réel des droits pendant les parties ;
- historique exhaustif de toutes les versions.

Ces fonctions ne sont pas nécessaires pour la cible retenue.

## 16. Découpage de réalisation recommandé

### Étape 1 — Thèmes graphiques par serveur

- préparer les deux packs graphiques ;
- les déposer dans Players ;
- permettre à Godot de récupérer et d'appliquer le thème choisi ;
- mettre en place un cache simple.

Cette étape valide le mécanisme de ressources sans dépendre de l'IA.

### Étape 2 — Portraits communautaires

- ajouter l'envoi et le stockage des selfies ;
- permettre à l'administrateur de déposer six portraits préparés manuellement ;
- permettre au joueur de les accepter ou de les refuser ;
- ajouter les autorisations par serveur ;
- permettre de choisir les six représentants ;
- remplacer les portraits non autorisés par les portraits standards.

Cette étape valide toute la mécanique communautaire sans automatiser la génération d'images.

### Étape 3 — Génération avec le service d'IA externe

- définir les consignes de génération ;
- utiliser le service externe manuellement ;
- déposer les résultats dans Players ;
- laisser le joueur les accepter ou les refuser ultérieurement ;
- recommencer si nécessaire.

La génération reste différée et indépendante du protocole de jeu.

## 17. Principes directeurs

Le système repose sur trois règles simples :

- **Le joueur décide si son visage peut être utilisé et sur quels serveurs.**
- **L'administrateur choisit les thèmes et les représentants, dans le respect des autorisations des joueurs.**
- **Players distribue uniquement les ressources autorisées.**

La cible de référence reste une installation familiale de dix personnes et deux serveurs. Toute évolution future devra justifier sa complexité par un besoin réel, et non par l'anticipation d'une plateforme beaucoup plus grande.

**La priorité est d'obtenir une fonctionnalité utile, fiable et facile à maintenir, pas de construire une infrastructure surdimensionnée.**
