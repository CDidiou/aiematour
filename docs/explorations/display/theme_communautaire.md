# Aie Ma Tour — Personnalisation graphique et portraits communautaires

## 1. Objectif et périmètre

Le projet Aie Ma Tour repose sur trois dépôts :

- Client Godot : https://github.com/CDidiou/AieMaTour-Godot.git
- Serveur de jeu Python : https://github.com/CDidiou/aiematour.git
- Serveur central des joueurs : https://github.com/CDidiou/AieMaTour-Players.git

La personnalisation doit rester proportionnée à un petit jeu 2D familial, avec une cible de référence d'environ dix personnes et deux serveurs de jeu distincts.

Chaque serveur de jeu possède sa propre configuration graphique. Les joueurs d'une même partie peuvent choisir des apparences différentes, sans modifier les règles ni l'état du jeu.

Principes directeurs :

- Le gameplay reste indépendant des choix graphiques.
- Le client Godot gère l'affichage, les ressources et leur cache.
- Players gère les droits, les configurations publiées, les manifestes et la distribution.
- Le serveur Python reste autoritaire pour le gameplay et ne gère pas les thèmes ou les portraits.
- La génération d'images est différée et manuelle, à l'aide d'un service IA externe. Le client ne communique jamais directement avec ce service.

## 2. Thèmes propres à chaque serveur

Chaque serveur de jeu possède une liste de thèmes qui lui est propre, avec **au moins un thème classique obligatoire**. Les thèmes proposés par un serveur peuvent être différents de ceux proposés par un autre serveur.

Un thème définit l'univers graphique général :

- décors et arrière-plans ;
- palette de couleurs ;
- éléments d'interface ;
- polices et éventuellement sons ;
- portraits standards des six personnages.

Le serveur peut publier plusieurs thèmes. Le joueur choisit individuellement celui qu'il souhaite utiliser pour la prochaine partie, parmi les thèmes proposés par le serveur auquel il est connecté.

Le thème choisi par un joueur ne modifie jamais celui des autres joueurs. Deux joueurs d'une même partie peuvent donc utiliser deux thèmes différents.

### 2.1 Transmission de la liste des thèmes

Players transmet au client une liste légère de métadonnées pour les thèmes disponibles. Par exemple :

- identifiant logique du thème ;
- nom affiché ;
- version publiée ;
- indication du thème par défaut ;
- référence au manifeste des ressources.

Cette liste ne contient pas les images elles-mêmes. Les ressources sont téléchargées uniquement lorsque le joueur valide son choix et seulement si elles ne sont pas déjà présentes dans le cache ou si leur version a changé.

Le nombre de thèmes et la taille de leurs métadonnées sont faibles à l'échelle du projet. Le coût principal réside dans les ressources graphiques, pas dans la transmission de la liste des thèmes.

## 3. Surcharge facultative des personnages : le Mode amusant

La personnalisation des personnages est **indépendante des thèmes**. Elle ne constitue pas un thème communautaire supplémentaire.

Un serveur peut proposer une surcharge des portraits standards du thème sélectionné, en utilisant des portraits personnalisés issus des selfies des joueurs de sa communauté.

La surcharge :

- remplace uniquement les portraits des personnages ;
- ne modifie ni les décors, ni les couleurs, ni l'interface, ni les sons ;
- laisse le thème choisi intact ;
- ne remplace que les portraits pour lesquels une image personnalisée est disponible et autorisée ;
- utilise automatiquement le portrait standard du thème lorsque le portrait communautaire correspondant est absent, refusé, retiré ou bloqué.

Le client présente cette option sous le libellé **« Mode amusant »**. « Mode communautaire » peut rester le terme technique dans le code ou la documentation.

Le joueur peut donc combiner librement, pour son affichage personnel :

- un thème du serveur avec les portraits standards ;
- le même thème avec les portraits communautaires autorisés ;
- n'importe quel autre thème proposé par le serveur, avec ou sans surcharge des portraits.

Le choix du Mode amusant est individuel. Il ne modifie pas l'affichage des autres joueurs.

### 3.1 Disponibilité de l'option

Dans le salon :

- si le serveur propose la surcharge et que le joueur dispose des autorisations nécessaires, la case est activable ;
- si le serveur ne propose pas la surcharge, la case est grisée ;
- si le joueur n'a pas autorisé l'utilisation de ses portraits sur ce serveur, la case est grisée ;
- si aucun portrait communautaire n'est disponible pour certains personnages, le portrait standard du thème est utilisé pour ces emplacements.

L'option ne doit pas devenir un second système de thèmes ou de ressources graphiques généralistes. Elle reste une substitution limitée aux portraits.

## 4. Personnages et portraits

Le jeu comporte six personnages :

- Golem ;
- Ninja ;
- Archer ;
- Dragon ;
- Pirate ;
- Mage.

Le joueur peut fournir un selfie afin de préparer une série de six portraits, un par personnage. Le visage doit rester reconnaissable et les attributs visuels propres à chaque personnage doivent être conservés.

Les portraits personnalisés sont utilisés dans les fiches, menus, cartes et interfaces. Ils ne remplacent pas les sprites animés du champ de bataille.

L'administrateur de chaque serveur choisit manuellement les six représentants de sa communauté, un par personnage. Un même joueur peut représenter plusieurs personnages et certains emplacements peuvent conserver leur personnage standard.

Il faut distinguer :
- l'acceptation par un joueur de ses portraits ;
- l'autorisation de les utiliser sur un serveur ;
- la sélection de ce joueur comme représentant par l'administrateur.

Ce sont trois décisions distinctes.

## 5. Génération externe et asynchrone des portraits

La génération d'images est effectuée manuellement par l'administrateur avec un service IA externe. Aucun modèle n'est hébergé ou développé dans le projet.

Déroulement :

1. Le joueur envoie son selfie à Players.
2. L'administrateur récupère le selfie.
3. Il utilise un service IA externe pour produire les propositions de portraits.
4. Il dépose les images proposées dans Players.
5. Le joueur consulte ultérieurement les propositions dans le client.
6. Il accepte ou refuse les portraits.
7. En cas de refus, il peut fournir un autre selfie et recommencer.

La même logique différée s'applique à la personnalisation spécifique à un serveur. Le client ne communique jamais directement avec le fournisseur IA et ne fait aucune génération en temps réel.

La personnalisation propre à un serveur peut repartir du selfie original et des caractéristiques du personnage, plutôt que d'appliquer simplement un filtre aux portraits génériques. Cela permet de préserver la ressemblance du joueur tout en adaptant les costumes, accessoires, emblèmes, palettes ou ambiances à l'univers du serveur. Cette génération spécifique nécessite toutefois un consentement distinct pour le serveur concerné.

La prévisualisation interactive en temps réel n'est pas nécessaire. Des propositions statiques consultables plus tard suffisent. Les images proposées ne sont pas considérées comme utilisables dans une composition tant qu'elles n'ont pas suivi les étapes d'acceptation et d'autorisation prévues.

## 6. Consentement, droits et modération

Le système de consentement doit rester simple :

- un accord du joueur pour générer les portraits génériques à partir de son selfie ;
- une autorisation distincte pour l'utilisation sur chaque serveur ;
- le joueur peut autoriser le serveur A et refuser le serveur B ;
- il peut retirer son autorisation pour un serveur sans affecter l'autre ;
- la suppression globale du selfie entraîne la suppression des images associées.

L'administrateur ne peut jamais passer outre un refus ou un retrait.

### 6.1 Conservation et suppression du selfie

Le selfie original est conservé dans Players jusqu'à ce que le joueur en demande explicitement la suppression. Il reste distinct des portraits générés et sert de source aux générations génériques et spécifiques que le joueur a autorisées.

La suppression du selfie est une action globale. Elle entraîne :
- la suppression du selfie original ;
- la suppression des six portraits génériques associés ;
- la suppression des portraits spécifiques générés pour les différents serveurs ;
- le retrait du joueur de toutes les communautés ;
- le remplacement de ses portraits dans les compositions effectives par les personnages standards correspondants ;
- l'interdiction de toute nouvelle génération à partir du selfie supprimé.

Les fichiers temporaires de génération et les copies de travail doivent également être supprimés. Les modalités et délais d'effacement des sauvegardes techniques restent à définir.

Le joueur peut aussi retirer sa participation à un seul serveur sans supprimer son selfie ni ses participations aux autres serveurs. Ce retrait local désactive sa participation à la communauté concernée, retire son éligibilité à la composition de ce serveur et empêche la diffusion future de ses portraits sur ce serveur. Il ne modifie pas ses participations aux autres communautés.

Le selfie a une conservation limitée, avec une finalité clairement définie et une suppression automatique à l'échéance, sauf nécessité documentée de prolongation.

### 6.2 États de modération

Pour chaque portrait et dans le périmètre approprié, Players doit pouvoir distinguer au minimum les états suivants :
- en attente de validation ;
- accepté par l'administrateur local ;
- refusé par l'administrateur local ;
- bloqué par l'administration centrale.

Un refus local ne concerne que le serveur correspondant. Un blocage central prévaut sur une décision locale et peut s'appliquer globalement selon sa portée. La modération ne permet jamais de réactiver une participation retirée par le joueur ni de générer une personnalisation spécifique sans son consentement.

Si une autorisation est retirée ou si un portrait est bloqué, Players vérifie si ce portrait fait partie de la composition utilisée. La composition distribuée doit alors utiliser le portrait standard correspondant.

Il faut distinguer la composition choisie/publiée par l'administrateur de la composition réellement distribuée après vérification des droits :

- **Composition publiée** : composition éditoriale choisie, validée et publiée par l'administrateur local.
- **Composition effective** : composition que Players est réellement autorisé à distribuer après application des consentements, retraits, refus et blocages.

Lorsqu'un joueur retire sa participation à un serveur ou qu'un portrait est bloqué centralement, Players vérifie si le portrait figure dans la composition publiée. Si c'est le cas, une surcharge de sécurité remplace ce portrait par le personnage standard correspondant dans la composition effective. Cette opération ne réécrit pas la composition éditoriale publiée.

La vérification des droits doit être effectuée lors de la préparation des manifestes et des réponses de ticket, et pas uniquement au moment du retrait. L'administrateur local peut ensuite publier une nouvelle composition cohérente ; les surcharges de sécurité devenues inutiles peuvent alors être levées si tous les portraits sont toujours autorisés.

Une partie déjà commencée peut se terminer avec les ressources déjà chargées. Les nouveaux tickets et les synchronisations suivantes doivent respecter les retraits. Une image déjà téléchargée localement ne peut pas être effacée à distance de façon garantie ; elle ne doit simplement plus être redistribuée et sa suppression peut être demandée lors d'une synchronisation ultérieure.

## 7. Salon, choix individuels et passage à Prêt

Le salon est le lieu où chaque joueur choisit l'apparence qu'il utilisera pour la prochaine partie.

Chaque joueur dispose de deux choix indépendants :

1. **Thème graphique** : choix parmi les thèmes proposés par le serveur, avec au moins un thème classique.
2. **Mode amusant** : activation ou non de la surcharge des portraits communautaires, si elle est proposée et autorisée.

Les choix sont individuels. Deux joueurs d'une même partie peuvent utiliser des thèmes différents et activer ou non la surcharge indépendamment.

### 7.1 Le salon est obligatoire lorsque le Mode amusant est proposé

Si le serveur propose le Mode amusant, le passage par le salon est systématique, y compris en mode solo. Le client ne doit pas traverser furtivement le salon pour basculer automatiquement à l'état Prêt.

Le joueur doit pouvoir voir les options, choisir son thème et décider s'il active la surcharge, puis cliquer explicitement sur Prêt.

Si le serveur ne propose pas le Mode amusant, le comportement actuel du mode solo peut être conservé, sous réserve de la logique déjà en place.

En multijoueur, les joueurs passent par le salon et valident explicitement leur préparation.

### 7.2 Le clic sur Prêt déclenche la synchronisation

Le téléchargement des ressources n'est pas déclenché à chaque changement de sélection dans le salon. Il commence lorsque le joueur clique sur **Prêt**.

Cycle de préparation :

1. **Non prêt** : le joueur choisit son thème et active ou non le Mode amusant. Les choix sont modifiables.
2. **Clic sur Prêt** : le client verrouille les choix et demande à Players la configuration graphique à utiliser.
3. **En cours** : Godot récupère la configuration et le manifeste, compare les empreintes avec son cache, télécharge les fichiers manquants ou modifiés, puis vérifie leur intégrité.
4. **Prêt** : toutes les ressources nécessaires à la configuration sélectionnée sont disponibles localement et vérifiées.
5. **Attente des autres joueurs** : la partie démarre lorsque tous les joueurs requis sont prêts.

Le statut « Prêt » signifie donc que le joueur a validé ses choix et que toutes les ressources correspondant à une configuration précise sont disponibles localement.


Cas du repli sur le thème classique

Si le téléchargement du thème choisi échoue, on ne bascule pas silencieusement sur le thème classique.
On présente une erreur et on propose explicitement au joueur de revenir au thème classique.

Cela évite les mauvaises surprises et garantit que le choix affiché correspond au choix réellement utilisé.


### 7.3 Verrouillage des choix

- Avant le clic sur Prêt, le thème et le Mode amusant sont modifiables.
- Dès le clic sur Prêt, les choix sont verrouillés.
- Ils restent verrouillés pendant le téléchargement et une fois l'état Prêt atteint.
- En cas d'échec de téléchargement ou de vérification, le client présente un état d'erreur explicite et permet de réessayer ou de revenir aux choix.
- Après la partie, le retour au salon rend les choix de nouveau modifiables.

Le joueur peut ainsi choisir un autre thème pour une revanche ou une nouvelle partie. Aucun changement de thème ou de portraits n'est effectué en cours de partie.

### 7.4 Configuration figée pour la partie

Au clic sur Prêt, le client doit obtenir une configuration graphique cohérente et identifiable, comprenant notamment :

- l'identifiant et la version du thème ;
- la version de la surcharge communautaire, si elle est activée ;
- les portraits communautaires effectivement autorisés et retenus pour ce joueur ;
- le manifeste des fichiers nécessaires et leurs empreintes SHA-256.

Cette configuration est figée pour la partie. Une modification ultérieure par l'administrateur ne doit pas changer silencieusement les ressources d'un joueur déjà en cours de préparation ou déjà prêt.

Si l'administrateur modifie le thème ou la surcharge pendant cette période, la nouvelle configuration sera prise en compte lors d'une préparation ultérieure. Le mécanisme de publication doit conserver les versions nécessaires à la cohérence de la configuration déjà validée.

## 8. Synchronisation, manifestes et cache

Le client Godot gère son propre cache local. Players ne lit pas le disque du client.

Au clic sur Prêt :

1. Godot demande à Players la configuration autorisée pour le joueur et le serveur.
2. Godot transmet l'inventaire des ressources déjà présentes dans son cache.
3. Players fournit la configuration figée et le manifeste correspondant.
4. Godot compare les empreintes et télécharge uniquement les fichiers manquants.
5. Godot vérifie la taille et l'empreinte SHA-256 de chaque fichier avant de l'utiliser.
6. Godot prépare l'affichage puis passe le joueur à l'état Prêt.

Chaque entrée de manifeste décrit au minimum l'identifiant logique de la ressource, son format, sa taille et son empreinte SHA-256. Le manifeste est associé à une publication précise ; il ne change pas après publication.

Le cache est adressé par empreinte de contenu : deux publications qui utilisent exactement le même fichier peuvent réutiliser le même contenu local. Les métadonnées permettent néanmoins de retrouver le contexte (serveur, thème et publication) dans lequel la ressource est utilisée. Les ressources de portraits, lorsqu'elles seront développées, resteront identifiées séparément de celles du thème.

Un téléchargement se fait dans un fichier temporaire. Godot vérifie sa taille et son empreinte avant de le déplacer dans le cache définitif. Un fichier incomplet ou invalide n'est jamais présenté comme disponible.

Le cache peut conserver les anciennes versions utiles ; il n'est pas nécessaire de télécharger à nouveau les fichiers inchangés. Une publication déjà sélectionnée doit rester cohérente pendant la préparation et la partie, même si une publication plus récente est ensuite disponible.

Le fonctionnement hors ligne doit être explicite : les ressources déjà présentes et vérifiées peuvent être réutilisées ; une ressource absente ne peut pas être considérée comme disponible. En cas d'échec de téléchargement ou de validation, le client signale l'erreur et peut proposer le thème classique intégré au client.

Le client contacte Players en HTTPS pour les tickets et les ressources, puis le serveur Python en WebSocket pour la partie.

## 9. Tickets et autorisations

Players centralise les comptes, les serveurs, les sessions et les tickets.

Le contrat existant utilise des JWT compacts signés Ed25519, d'une durée de 120 secondes, destinés à une instance précise.

Players vérifie les droits du joueur pour le serveur et fournit le ticket ainsi que les références de configuration et les ressources autorisées.

Le serveur Python valide la signature, l'expiration et l'audience du ticket. Il ne gère ni les images, ni les manifestes, ni les choix graphiques.

Les droits doivent être revérifiés lors des nouvelles connexions et synchronisations. Les modifications de droits ne nécessitent pas de synchronisation graphique en temps réel pendant une partie déjà commencée.

## 10. Publication et administration des thèmes

L'administrateur publie les thèmes et leurs ressources dans l'espace d'administration de Players. Une publication validée est immuable : toute correction ou évolution produit une nouvelle publication, avec son propre identifiant et son propre manifeste. Une publication déjà référencée par une configuration de partie reste disponible le temps nécessaire à cette partie.

Players :
- stocke les fichiers ;
- vérifie les formats, les dimensions, les tailles et les limites ;
- crée et conserve les publications immuables ;
- génère les manifestes et leurs empreintes ;
- distribue les ressources autorisées.

Godot :
- récupère la liste des thèmes du serveur ;
- télécharge le thème choisi au moment de la préparation ;
- vérifie les ressources avant de les utiliser ;
- applique le thème ;
- gère le cache local.

Il faut distinguer le thème (identité logique), sa version publiée (contenu immuable) et la configuration figée utilisée pour une partie. Une nouvelle publication ne modifie pas une configuration déjà préparée.

La publication d'un thème et la publication de la surcharge des portraits sont deux opérations distinctes. La surcharge des portraits reste hors du premier socle de distribution des thèmes.

Le versionnage doit rester simple : une publication courante et, si nécessaire, la publication précédente pour permettre un retour arrière. Pas de branches ni d'historique complexe.

Les formats chargés par Godot doivent être limités à des ressources graphiques et données de thème contrôlées. Éviter le chargement de scènes `.tscn`, de ressources `.tres` ou de scripts arbitraires publiés par un serveur.

## 11. Administration et traçabilité

L'administration repose sur deux niveaux complémentaires.

### 11.1 Administration centrale de Players

L'administrateur central :
- crée et enregistre les serveurs de jeu ;
- associe un ou plusieurs administrateurs à chaque serveur ;
- accorde ou retire le droit d'utiliser le Mode amusant ;
- définit les règles et limites communes ;
- supervise les communautés ;
- peut bloquer un portrait ou un joueur malgré une décision locale ;
- peut suspendre un serveur ou une communauté.

### 11.2 Administration locale d'un serveur

Chaque administrateur local dispose d'un espace d'administration limité au ou aux serveurs qui lui sont attribués. Il peut :
- téléverser les ressources graphiques de son serveur et gérer ses packs ;
- demander des personnalisations spécifiques uniquement pour les joueurs qui y ont consenti ;
- consulter et modérer les portraits de sa communauté ;
- sélectionner manuellement les six représentants, ou conserver un personnage standard pour certains emplacements ;
- prévisualiser la composition et publier une nouvelle version ;
- consulter les versions et l'historique de ses publications.

L'administrateur local ne peut ni accorder à son serveur un droit que Players ne lui a pas donné, ni annuler un retrait de consentement, ni contourner un blocage central.

### 11.3 Contrôle du joueur

Le joueur doit pouvoir :
- transmettre ou remplacer son selfie ;
- consulter les propositions de ses six portraits et les accepter ou les refuser ;
- choisir les communautés auxquelles il participe ;
- donner ou retirer son autorisation de personnalisation spécifique pour chaque serveur ;
- retirer sa participation à une communauté ;
- demander la suppression globale de son selfie et des personnalisations associées.

### 11.4 Traçabilité

Players conserve un historique des opérations importantes, avec au minimum l'auteur, la date, le serveur concerné lorsqu'il y en a un, et le résultat de l'action.

Les événements à tracer comprennent notamment :
- dépôt, remplacement ou suppression d'un selfie ;
- dépôt de propositions de portraits ;
- consentement ou retrait de consentement ;
- demande de personnalisation spécifique ;
- acceptation ou refus d'un portrait ;
- retrait d'une communauté ;
- blocage central ;
- modification de la composition ;
- publication d'un thème, d'un pack ou d'une surcharge de portraits.

Cet historique doit permettre de comprendre pourquoi un portrait est disponible, refusé, remplacé ou absent d'une composition. Il ne doit pas conserver inutilement les images supprimées.

### 11.5 Sécurité des espaces d'administration et des fichiers

Les espaces d'administration doivent isoler strictement les droits de chaque serveur : un administrateur local ne doit pouvoir consulter ou modifier que les données et ressources de ses serveurs autorisés. Les actions réservées à l'administration centrale restent inaccessibles aux administrateurs locaux.

Players contrôle les fichiers téléversés avant leur stockage ou leur distribution : formats réellement détectés, dimensions, poids maximal, intégrité, fichiers corrompus ou dangereux et limites adaptées aux petites images du jeu. Les formats, tailles, quotas et contrôles exacts restent à fixer dans la spécification technique.

## 12. Répartition des responsabilités par dépôt

### AieMaTour-Players

- comptes et serveurs ;
- selfies et portraits ;
- consentements et autorisations par serveur ;
- propositions, acceptations et refus ;
- conservation et suppression des selfies et portraits associés ;
- modération locale et blocage central ;
- administration des serveurs et journalisation des opérations importantes ;
- sélection des représentants ;
- thèmes publiés par serveur ;
- surcharge des portraits communautaires ;
- configurations figées, manifestes, versions et distribution ;
- tickets et droits d'accès.

### AieMaTour-Godot

- sélection du serveur ;
- affichage du salon et des choix de thème ;
- option Mode amusant ;
- consultation des propositions de portraits ;
- acceptation et refus ;
- états Non prêt / En cours / Prêt ;
- récupération des configurations et manifestes ;
- téléchargement, vérification et cache ;
- composition de l'affichage : thème choisi puis surcharge éventuelle des portraits.

### aiematour (serveur de jeu Python)

- gameplay et règles ;
- salons et gestion des joueurs prêts ;
- simulation autoritaire ;
- validation des tickets signés.

Le serveur Python ne gère pas les thèmes, les portraits, les téléchargements ou le cache.

## 13. Fondations existantes et état de la V7

Les fondations existantes sont favorables :

- Players centralise déjà comptes, serveurs et sessions/tickets.
- Le contrat Players utilise déjà des JWT compacts Ed25519, avec une durée de 120 secondes et une audience destinée à une instance.
- Le client Godot possède déjà un mécanisme de thèmes via `resources/themes/<nom>.json`, qui charge des images référencées logiquement via `ressources.json`, des couleurs, polices et sons, avec repli si des ressources manquent.
- Le client possède un catalogue de six personnages.
- Le serveur Python est indépendant de l'affichage et valide les tickets signés.
- La séparation des responsabilités entre client, serveur de jeu et Players existe déjà.

La V7 est engagée, mais plusieurs validations manuelles restent à effectuer selon `docs/development/status.md` (état consulté au 28 décembre 2026). Il ne faut donc pas considérer toutes les validations de la V7 comme terminées.

Le mécanisme de thèmes Godot est un point de départ à réutiliser. Le travail principal se situe dans Players et Godot. Le serveur Python devrait nécessiter très peu de changements, voire aucun pour la gestion des ressources graphiques.

## 14. Complexité et stratégie de réalisation

Le projet est de complexité moyenne et reste raisonnable si le périmètre demeure limité à environ dix personnes et deux serveurs.

Évaluation indicative :

- affichage des six portraits : faible ;
- choix individuel parmi les thèmes du serveur : faible ;
- surcharge facultative des portraits : faible à moyenne ;
- liste des thèmes et métadonnées : faible ;
- cache et téléchargement : faible à moyenne ;
- stockage et gestion des portraits dans Players : moyenne ;
- consentement par serveur : faible ;
- sélection des représentants : faible ;
- modération et blocage central : faible à moyenne ;
- retrait et remplacement par les portraits standards : moyenne ;
- génération IA externe manuelle : faible à moyenne côté intégration, coût externe variable ;
- adaptation du serveur Python : très faible, potentiellement nulle.

Le coût principal se situe dans Players, puis dans l'intégration Godot.

Éviter la génération temps réel, l'hébergement d'un modèle IA, l'automatisation complète de la chaîne de génération, les rôles sophistiqués, la distribution complexe et la synchronisation en temps réel des droits.

### Étapes de réalisation proposées

1. **Socle de ressources graphiques** : formats contrôlés, publications immuables, manifestes vérifiables, téléchargement temporaire, cache adressé par empreinte, repli intégré et validation sur PC et Android.
2. **Thèmes téléchargeables par serveur** : publication des thèmes dans Players, liste et choix individuel dans le salon, téléchargement au clic sur Prêt, application et cache dans Godot.
3. **Étapes 7 à 9 de la feuille de route** : résultats et statistiques, versions et compatibilité, puis inscription et gestion du compte. Le socle graphique doit être stabilisé avant leur engagement afin de ne pas mélanger ces chantiers.
4. **Surcharge communautaire sans IA** : selfies, portraits préparés manuellement, acceptation/refus, droits par serveur, représentants, substitution par les portraits standards et choix individuel du Mode amusant.
5. **Génération IA externe** : production manuelle avec un service externe, dépôt des propositions dans Players, consultation et décision ultérieures du joueur.

## 15. Points restant à préciser avant le développement

Les choix fonctionnels principaux sont établis, mais les sujets suivants nécessitent encore une spécification technique ou des décisions complémentaires :

1. **Service de génération d'images** : fournisseur externe, coût, temps de traitement, gestion des erreurs et qualité attendue.
2. **Contrôle de la ressemblance** : critères permettant de juger un portrait, gestion des selfies non exploitables et procédure de nouvelle proposition.
3. **Consentements dans l'interface** : formulation, étapes de confirmation et consultation de l'historique des autorisations.
4. **Cycle de vie des générations** : conservation des anciennes propositions, remplacement, suppression et éventuelle reprise à partir du selfie original.
5. **Modération** : motifs de refus, éventuel recours, portée et durée des blocages centraux.
6. **Formats et limites** : formats, dimensions, poids, quotas et contrôles de fichiers.
7. **Publication** : brouillon, prévisualisation, validation, publication immuable et retour à une version précédente.
8. **Sécurité des espaces administrateurs** : authentification, droits, séparation stricte des serveurs et journalisation.
9. **API et stockage Players** : routes exactes, schéma de données, stockage des fichiers, autorisations de téléchargement et politique de sauvegarde.
10. **Cache Godot** : structure locale adressée par empreinte de contenu, validation avant activation, conservation et nettoyage des anciennes versions, comportement hors ligne et en cas d'échec réseau.
11. **Révocation et ressources déjà téléchargées** : limites de la révocation à distance, moment de prise en compte des retraits et comportement des parties déjà préparées ou commencées.

Ces points ne remettent pas en cause les décisions fonctionnelles déjà retenues. Ils devront être précisés au moment de la conception technique, sans introduire de génération automatique ou de complexité disproportionnée.

## 16. Règles de conception à retenir

1. Chaque serveur de jeu possède ses propres thèmes, avec au moins un thème classique intégré au client comme repli.
2. Le joueur choisit individuellement son thème parmi ceux proposés par le serveur.
3. Une publication validée est immuable ; une évolution produit une nouvelle publication.
4. Chaque manifeste décrit les identifiants logiques, formats, tailles et empreintes SHA-256 des ressources.
5. Le cache Godot est adressé par empreinte de contenu et ne rend disponibles que les fichiers vérifiés.
6. Un téléchargement est temporaire jusqu'à validation ; un fichier incomplet ou invalide n'est jamais activé.
7. La configuration préparée pour une partie référence des publications précises et reste figée pendant cette partie.
8. Le fonctionnement hors ligne réutilise les ressources vérifiées présentes ; il ne masque pas l'absence d'une ressource nécessaire.
9. Les formats chargés dynamiquement restent simples et contrôlés ; pas de scènes, ressources ou scripts arbitraires fournis par un serveur.
10. La surcharge des personnages est indépendante du thème et ne remplace que les portraits.
11. Le Mode amusant est facultatif, individuel et soumis aux autorisations du joueur.
12. Le thème et le Mode amusant sont choisis dans le salon avant le lancement.
13. Si le Mode amusant est proposé, le salon est obligatoire même en solo : pas de passage automatique à Prêt.
14. Le clic sur Prêt verrouille les choix et déclenche la synchronisation ainsi que le téléchargement éventuel.
15. Le joueur ne devient Prêt qu'après vérification de toutes les ressources requises.
16. Les choix restent verrouillés pendant toute la partie et redeviennent modifiables au retour au salon.
17. Une modification administrative publiée après la préparation d'un joueur ne change pas sa configuration en cours ; elle sera prise en compte à la préparation suivante.
18. Les joueurs d'une même partie peuvent avoir des thèmes et des portraits différents.
19. Le serveur Python ne connaît pas les choix graphiques et ne gère aucune ressource visuelle.
20. Players ne distribue que les ressources autorisées.
21. Toute complexité ajoutée doit répondre à un besoin réel de cette petite cible, et non anticiper une plateforme à grande échelle.


# Annexes

## Godot et le chargement des ressources

Godot utilise un système de ressources importées. Il ne faut pas supposer que télécharger un fichier .png, .ttf ou .ogg dans user:// permettra de l'utiliser exactement comme une ressource présente dans res://.

- res:// contient les ressources du projet, que Godot traite lors de l'importation et de l'export.
- user:// est un espace de stockage accessible à l'exécution, dans lequel tu peux télécharger et conserver des fichiers.
- Un fichier brut dans user:// ne bénéficie pas automatiquement de la chaîne d'importation de l'éditeur Godot.

Le système de téléchargement ne devrait jamais avoir à connaître les classes Godot ni les détails de leur instanciation.
Il ne faut pas distribuer des scènes .tscn ou des ressources .tres arbitraires avec leurs dépendances.

Il faut privilégier :
- Des images PNG ou WebP chargées explicitement (a priori WebP plus approprié dans le cadre du jeu, son outillage de développement, et la possibilité de compression des sprites).
- Des polices dans des formats compatibles avec le chargement dynamique.
- Des fichiers audio dans des formats compatibles avec les lecteurs Godot.
- Des données de thème décrites dans un format simple et contrôlé (JSON, par exemple).
Le client disposerait d'un chargeur de ressources qui transforme ces fichiers en objets Godot utilisables.

| Type	| Format	| Chargement depuis user://	| Objet Godot obtenu |
| --- | --- | --- | --- |
| Image	| WebP	| Oui, via Image.load_from_file()	| Image, puis ImageTexture |
| Police	| TTF	| Oui, via FontFile.load_dynamic_font()	| FontFile |
| Audio	| WAV	| Oui, via les méthodes de chargement audio	| AudioStreamWAV |
| Audio	| OGG Vorbis	| Oui, via AudioStreamOggVorbis.load_from_file()	| AudioStreamOggVorbis |
| Thème	| JSON	| Oui, via FileAccess et JSON	| Dictionnaire de données à valider |

Les points importants :
- Images : Image.load_from_file() sait lire les fichiers externes, puis ImageTexture.create_from_image() fabrique une texture utilisable par les nœuds Godot. Le WebP est donc envisageable. 
- Polices : Godot dispose d'un chargement dynamique des polices TTF. Elles n'ont pas besoin d'être importées dans res://. 
- Audio : WAV et OGG Vorbis sont pris en charge à l'exécution. Attention, une extension .ogg ne garantit pas que le contenu soit du Vorbis : Opus et Theora dans un conteneur Ogg ne sont pas interchangeables. 
- JSON : ce n'est pas une ressource Godot à importer. C'est un fichier de données ordinaire, lu avec FileAccess, puis analysé et validé par le code du jeu.
La nuance importante : il ne faut pas utiliser load() ou ResourceLoader.load() comme mécanisme universel pour ces fichiers téléchargés. Ces fonctions sont conçues autour du système de ressources importées. 

Le téléchargement et le chargement sont deux opérations différentes. Un téléchargement réussi ne signifie pas qu'une ressource est valide ou utilisable.

Il faut donc conserver donc les contrôles suivants :
1. Vérification SHA-256 du fichier téléchargé.
2. Vérification que le fichier peut effectivement être décodé.
3. Vérification des dimensions, tailles et paramètres autorisés.
4. Construction de l'objet Godot.
5. Activation du thème uniquement si toutes les ressources obligatoires sont chargées.
En cas d'erreur, on garde le thème précédemment actif ou on revient au thème classique.

Un point particulièrement important : les textures décodées occupent beaucoup plus de mémoire que leur fichier WebP sur disque. Une image de 2048 × 2048 pixels en RGBA représente environ 16 Mio en mémoire, indépendamment de la taille de son fichier compressé.

Il faudra donc prévoir des limites dans le manifeste : dimensions maximales, taille maximale du fichier, nombre de ressources et éventuellement budget mémoire par thème.

Autre point : il faut gérer le cycle de vie des ressources. Quand on change de thème, on ne doit pas libérer une texture encore utilisée par un sprite visible. Il faut remplacer les références, puis laisser les anciennes ressources être libérées lorsqu'elles ne sont plus utilisées.

Le JSON ne devrait pas contenir des chemins de fichiers arbitraires à charger directement.

Il faut une structure dans laquelle le JSON référence des identifiants logiques définis dans le manifeste.

Le chargeur fait ensuite la correspondance entre ces identifiants et les fichiers présents dans le cache.

Cela évite qu'un thème puisse tenter de charger une ressource extérieure à son périmètre, ou qu'un chemin arbitraire soit interprété comme une ressource Godot.


## Génération des images pour le mode amusant

### Estimation des résolutions des images

Les six fichiers sont tous en 256 × 256 pixels.
| Image	| Poids PNG |
| --- | --- |
| Archer	| 55,0 Ko |
| Dragon	| 76,7 Ko |
| Pirate	| 48,0 Ko |
| Mage	| 24,7 Ko |
| Golem	| 73,2 Ko |
| Ninja	| 59,5 Ko |
| Total	| 337,2 Ko |

Prototype généré
Mesures sur les douze images extraites, dimensions légèrement différentes selon les cases de la planche.
| Format	| Poids par image |
| --- | --- |
| PNG	| 102 à 112 Ko |
| WebP qualité 88	| 15 à 19 Ko |

Sur ce prototype, le WebP réduit le poids d'environ 83 à 85 % par rapport au PNG. 

Pourquoi le WebP est-il aussi efficace ?
Le PNG est particulièrement bon pour conserver exactement les pixels : il compresse sans perte. C'est excellent pour les images avec des aplats, des contours nets et des motifs répétitifs, mais il n'est pas toujours très efficace sur des illustrations riches en dégradés, textures et détails.

Le WebP propose deux avantages :
- Avec perte : il élimine intelligemment des détails peu perceptibles par l'œil. C'est ce qui lui permet de réduire considérablement le poids.
- Sans perte : il conserve exactement les pixels, mais reste souvent plus compact que le PNG.

Pour les portraits, on choisit donc le WebP avec perte.
WebP, 256 × 256, qualité 85, fond intégré, maximum 30 Ko par portrait.


Pour info, on part d'un selfie:
- 1 254 × 1 254 pixels.
- PNG RGB.
- 2 478 502 octets, soit environ 2,36 Mio.

Mais le client Godot n'a pas besoin d'envoyer une photo de 1 254 × 1 254 pixels. Il peut préparer une image beaucoup plus légère avant de l'envoyer au serveur de génération.

Il faut toutefois distinguer deux choses :
- La résolution de l'image envoyée par le client.
- La qualité des informations visuelles nécessaires pour que le serveur puisse générer six portraits ressemblants.
Pour des portraits finaux de 256 × 256 pixels, une photo d'entrée de 512 × 512 pixels devrait constituer un très bon point de départ.

Le modèle doit cependant reconnaître les traits du visage, pas simplement reproduire une petite vignette.

Le client Godot peut faire toute la préparation
Godot sait redimensionner une Image, puis encoder directement le résultat en WebP ou JPEG dans un tableau d'octets. Il n'est même pas nécessaire de créer un fichier temporaire sur le téléphone.
Il faut ajouter le recadrage centré sur le visage, les contrôles de dimensions et la gestion de l'orientation de la photo. Une simple déformation d'une photo rectangulaire en carré serait à éviter.

Le client Godot effectue un contrôle qualité du selfie avant tout envoi au serveur.
Il gère des critères de netteté, de cadrage et de luminosité, mais ne s'embarque pas dans des détections trop complexes à vérifier si c'est bien un visage humain (pas de reconnaissance faciale)!

| Contrôle	| Faisable dans Godot ?	| Méthode |
| --- | --- | ---  |
| Fichier lisible	| Oui	| Décodage Image |
| Dimensions minimales	| Oui	| get_width() / get_height() |
| Photo trop volumineuse	| Oui	| Taille du fichier |
| Orientation	| Oui	| Métadonnées EXIF / correction |
| Recadrage carré	| Oui	| Image et Rect2i |
| Netteté / flou	| Oui	| Analyse de contraste local |
| Luminosité excessive ou insuffisante	| Oui	| Analyse des pixels |
| Visage présent	| Avec bibliothèque adaptée	| Non on ne le met pas en place |
| Photo d'une chaise	| Détection spécialisée	| Non on ne le met pas en place |



### Processus de génération

1. Réception du selfie
   Contrôle du format, de la taille, de l'orientation et de la qualité. Recadrage du visage.

2. Préparation
   Redimensionnement raisonnable, correction éventuelle de l'éclairage et suppression des informations EXIF inutiles.

3. Génération des six personnages
   Une même identité visuelle, six costumes et accessoires correspondant aux rôles Classic.

4. Normalisation
   Recadrage identique, dimensions carrées, centrage du visage, fond transparent si possible.

5. Optimisation et publication
   Conversion WebP, contrôle du poids, vérification visuelle et constitution du pack.

Il faut générer les six portraits à partir d'une même référence de visage et de vérifier leur cohérence. C'est un point important : le personnage doit rester reconnaissable d'un rôle à l'autre.

### Composants logiques

Côté client Godot:
- ResourceManager : coordination générale.
- ResourceDownloader : téléchargement et vérification.
- ResourceCache : stockage local et index.
- ThemeStore : chargement et application des thèmes.

Côté serveur de joueurs, séparer:
- Le stockage physique des fichiers.
- La gestion des publications.
- La génération des manifestes.
- Les règles d'autorisation.
- La distribution HTTP.
Pas besoin d'une architecture complexe avec des microservices ou un stockage externe spécialisé.
SQLite et un stockage de fichiers local sont largement suffisants.


### Difficulté et risques

| Sujet	| Évaluation |
| --- | --- |
| Réception et préparation du selfie	| Facile |
| Génération des six variantes	| Moyenne |
| Conservation de la ressemblance	| Moyenne à difficile |
| Recadrage et normalisation	| Facile |
| Conversion WebP et publication	| Facile |
| Automatisation complète	| Moyenne |

Le principal problème n'est pas le traitement des fichiers. C'est la qualité et la cohérence de la génération.

Autre point important pour un jeu familial : le selfie doit être traité comme une donnée personnelle. Il faut prévoir le consentement, et une durée de conservation limitée.
Attention un serveur de jeu peut demander après un temps long une personnalisation dans son thème des selfies. S'ils ont été effacés, il faut redemander le selfie au client à la prochaine connexion.

1. Conserver les six rôles actuels. Ils fournissent déjà une bonne structure pour les variantes personnalisées.
2. Adopter le portrait carré comme format cible. Je viserais 256 × 256 pixels au départ, avec un poids WebP inférieur à 50 Ko par image, quitte à ajuster après les tests visuels.
3. Faire la génération côté serveur, pas dans Godot. Le client ne devrait recevoir que six images finalisées, accompagnées de leur manifeste et de leurs empreintes SHA-256.

Un pack de six portraits de moins de 300 Ko est un objectif réaliste à tester.
Le Mode amusant mérite d'être développé. Le principe est techniquement accessible, le poids des ressources ne semble pas constituer un obstacle, et l'intégration dans ton architecture Players/Godot est possible.

La prochaine étape est un vrai prototype de production : six portraits carrés, sans étiquette ni cadre, avec fond transparent, générés séparément à partir d'un même selfie, puis testés dans le chargeur Godot existant.


## Les métadonnées

Il faut séparer le stockage physique et les métadonnées

On stocke les fichiers localement sous une forme de ce type :
user://resources/
├── cache/
│   ├── ab/
│   │   └── abcdef... 
│   └── cd/
│       └── cdef12...
└── index.json


Le nom du fichier est son empreinte SHA-256.
Le fichier index.json conserve les associations entre publications et ressources.
Cela permet de reconstruire les associations sans avoir à télécharger les fichiers.

### Prévoir un nettoyage du cache

Il ne faut pas conserver indéfiniment toutes les ressources.

Il faut prévoir :
- Les ressources de la publication courante.
- Les ressources de la publication précédente.
- Les ressources utilisées par une partie en cours.
- Un nettoyage des autres ressources lorsque nécessaire.
Il faut toutefois éviter de supprimer une ressource encore référencée par une texture chargée en mémoire.

### Vérification du décodage

Une empreinte valide ne garantit pas qu'une image soit exploitable.

Il faut donc contrôler :
- L'intégrité du fichier.
- Le format réel.
- Les dimensions.
- La possibilité de décodage.
- Les limites de mémoire.

Il faut renforcer le contrôle du manifeste : identifiants uniques, chemins logiques autorisés, tailles maximales et absence de doublons incohérents.

Pour info (mais pas d'action):
SHA-256 vérifie l'intégrité, mais ne prouve pas à lui seul l'origine du contenu.

HTTPS avec authentification correcte du serveur Players constitue une bonne base. Il faut cependant que le client ne puisse pas accepter un manifeste provenant d'une source non fiable.

### Le chargeur de ressources

Il faut faire évoluer le système en séparant deux choses :
- La définition du thème.
- Le chargeur de ressources.

Une définition de thème déclarative
Par exemple :
{
  "schema_version": 1,
  "id": "medieval",
  "nom": "Médiéval",
  "game": {
    "background": "game.background",
    "primary_color": "#34251F"
  },
  "images": {
    "golem": "characters.golem",
    "ninja": "characters.ninja",
    "archer": "characters.archer",
    "dragon": "characters.dragon",
    "pirate": "characters.pirate",
    "mage": "characters.mage"
  }
}

Les identifiants font référence au manifeste.
Ils ne contiennent jamais de chemins de fichiers arbitraires.

Le chargeur Godot fait la correspondance entre ces identifiants et les fichiers réellement disponibles dans son cache.

Cela permet de conserver exactement le même système de chargement, qu'une ressource provienne :
- Du client installé.
- Du cache local.
- D'un téléchargement effectué auprès de Players.
Le code d'affichage n'a donc pas à connaître l'origine des ressources.

Il faut conserver le thème classique embarqué dans Godot comme solution de secours.
Et surtout : ne jamais télécharger ni charger des fichiers .tscn, .tres ou des scripts GDScript depuis Players.

Les contenus distribués doivent rester des données et des ressources graphiques dans des formats explicitement autorisés.

## Les tickets

Deux contrats indépendants:
1. Le contrat d'accès au serveur
Il reste responsable de l'identification et de l'autorisation de rejoindre une instance.

2. Le contrat de configuration graphique
Il permet au client de récupérer les thèmes disponibles, les publications et les ressources autorisées.

Par exemple :
Players
│
├── /v1/tickets
│
├── /v1/serveurs
│
└── /v1/instances/{instance_id}/themes
    │
    ├── /classic
    │   └── manifeste.json
    │
    └── /medieval
        ├── publication 1
        │   └── manifeste.json
        └── publication 2
            └── manifeste.json


Ce sont des exemples d'organisation, pas des routes définitives.
Le point important est de ne pas rendre le client dépendant du fonctionnement interne de Players.

Il demande une configuration graphique autorisée pour une instance, puis récupère les ressources nécessaires.

### Configuration fixée

Players doit retourner un identifiant unique de configuration préparée.

Cet identifiant permet de retrouver exactement :
- Le thème et sa publication.
- La surcharge de portraits éventuelle.
- La composition effective.
- Le manifeste associé.
Cette configuration doit être immuable.

C'est particulièrement important lorsque l'administrateur publie une nouvelle version pendant qu'un joueur prépare sa partie.
