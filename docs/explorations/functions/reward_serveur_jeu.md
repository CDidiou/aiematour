# Récompenses locales accordées par un serveur de jeu

## Statut

Document de conception --- fonctionnalité à anticiper dès maintenant,
sans imposer son implémentation complète dans la première version.

## 1. Intention

Un serveur de jeu peut représenter un lieu, une communauté ou un
événement auquel l'accès est réservé. Le client peut découvrir le jeu
par un QR code, installer l'application, puis obtenir le droit de
rejoindre une instance particulière.

Exemple :

1.  Un passager découvre AieMaTour ou un autre jeu grâce à un QR code
    affiché sur un paquebot.
2.  Le QR code l'oriente vers l'application et contient une invitation
    ou un moyen d'obtenir un droit d'accès à l'instance du bateau.
3.  Le joueur rejoint le serveur du paquebot et participe à un tournoi.
4.  Le serveur détermine le gagnant et lui attribue une récompense : par
    exemple, un cocktail gratuit au pont numéro 4.
5.  Le client reçoit cette récompense et la conserve localement, dans
    son espace `user://` Godot, pour pouvoir l'afficher ultérieurement.

L'objectif est de permettre aux serveurs de jeu de proposer des
expériences contextualisées et des avantages liés à un lieu ou à un
événement, sans faire de Players un relais des parties.

## 2. Principe architectural essentiel

**Le serveur de jeu ne peut pas écrire directement dans le système de
fichiers du client.** Il ne possède ni accès réseau spécial ni droit
d'écriture sur l'appareil du joueur.

Le fonctionnement doit être le suivant :

1.  Le serveur de jeu envoie un message de récompense au client par le
    protocole de jeu déjà établi.
2.  Le client reçoit ce message, vérifie son origine, son format, sa
    signature et les règles de sécurité.
3.  Le client décide s'il accepte la récompense et l'enregistre lui-même
    dans son espace `user://`.
4.  L'application affiche la récompense dans une interface dédiée et
    peut permettre au joueur de présenter ou d'utiliser celle-ci.

Le serveur attribue la récompense ; **le client en assure la réception
et le stockage local**. Cette distinction doit être inscrite dans les
contrats d'architecture.

Players peut intervenir pour l'identité, les autorisations, la
découverte et éventuellement la vérification d'une récompense, mais il
n'a pas besoin de transporter les messages de jeu ni les récompenses
pendant une partie.

## 3. Nature et portée du privilège d'accès

L'accès à une instance particulière doit être traité comme une
autorisation explicite, et non comme une simple adresse de serveur
connue du client.

### 3.1 Invitation par QR code

Un QR code peut contenir un lien d'invitation comprenant, par exemple :

-   l'identifiant du jeu ;
-   l'identifiant de l'instance ou du serveur ;
-   l'identifiant de l'événement, le cas échéant ;
-   un code d'invitation ou un jeton d'activation ;
-   une date d'expiration ou une période de validité.

Le QR code ne devrait pas contenir un secret permanent donnant un accès
illimité. Il peut transporter un jeton à durée limitée, à usage unique
ou à nombre d'utilisations limité. Le serveur ou Players doit pouvoir
révoquer une invitation lorsque le contexte l'exige.

Le parcours d'installation dépendra des plateformes. Le lien doit
pouvoir ouvrir la page d'installation appropriée, puis reprendre
l'invitation après installation lorsque la plateforme le permet. Il faut
prévoir un parcours de secours si le lien différé n'est pas pris en
charge.

### 3.2 Attribution du droit

Players peut gérer ou référencer des autorisations d'accès à des
instances. Le serveur de jeu reste toutefois responsable de l'admission
effective dans sa partie.

Par exemple :

-   Players authentifie le joueur et peut lui délivrer un ticket d'accès
    limité à une instance ;
-   le client présente ce ticket au serveur de jeu ;
-   le serveur vérifie le ticket selon le contrat convenu, puis applique
    ses propres règles locales ;
-   le serveur décide d'admettre ou non le joueur.

Pour certains événements simples, le serveur peut aussi gérer
directement ses invitations. Il faudra définir clairement qui est
l'émetteur du droit, qui le vérifie et comment il peut être révoqué.

Le droit d'accéder à une instance ne doit pas être confondu avec le
droit de participer à un tournoi, de recevoir une récompense ou
d'utiliser une fonctionnalité particulière.

## 4. Contrat de récompense

Il est préférable de définir un objet de récompense structuré, versionné
et indépendant de l'interface Godot.

Une récompense pourrait contenir les champs conceptuels suivants :

  -----------------------------------------------------------------------
  Champ                               Rôle
  ----------------------------------- -----------------------------------
  `reward_id`                         Identifiant unique de la récompense
                                      attribuée

  `game_id`                           Jeu auquel elle appartient

  `issuer_id`                         Instance ou serveur qui l'a émise

  `recipient_id`                      Identité du joueur destinataire,
                                      selon le modèle d'identité retenu

  `event_id`                          Tournoi ou événement à l'origine de
                                      la récompense

  `type`                              Catégorie de récompense

  `payload`                           Données propres au type de
                                      récompense

  `issued_at`                         Date d'émission

  `expires_at`                        Date limite d'utilisation, si
                                      applicable

  `schema_version`                    Version du format de récompense

  `signature`                         Preuve cryptographique
                                      d'authenticité
  -----------------------------------------------------------------------

Ce tableau décrit un contrat logique, pas nécessairement la
représentation JSON définitive.

Les récompenses devraient être typées et déclaratives. Exemples de
catégories possibles :

-   `achievement` : succès ou distinction ;
-   `cosmetic_unlock` : élément graphique débloqué ;
-   `event_prize` : prix lié à un événement ;
-   `voucher` : bon ou avantage à présenter à un tiers ;
-   `entitlement` : droit d'accès à un contenu ou service.

Chaque jeu définit les types qu'il comprend et les données autorisées
pour chacun. Il ne faut pas permettre à un serveur d'envoyer un script,
une scène ou du code à exécuter dans le client.

## 5. Stockage dans Godot

Le client Godot peut enregistrer les récompenses dans son espace
persistant `user://`. Cet espace est géré par Godot et se trouve dans
l'emplacement de données de l'application prévu par la plateforme.

Une organisation possible serait :

``` text
user://
  rewards/
    <game_id>/
      inbox/
      claimed/
      archive/
```

Les noms exacts des dossiers et la séparation entre récompenses reçues,
utilisées et archivées restent à définir.

Principes à respecter :

-   le client choisit lui-même le chemin de stockage ;
-   le serveur ne fournit jamais un chemin de fichier à écrire ;
-   le client n'accepte qu'un format de données prévu par l'application
    ;
-   les tailles, champs, longueurs de texte et nombres d'éléments sont
    limités ;
-   les écritures sont atomiques autant que possible, afin d'éviter les
    fichiers partiels ;
-   une même récompense reçue plusieurs fois ne doit pas créer plusieurs
    avantages ;
-   les données doivent être migrables lorsque le format évolue ;
-   les données d'un jeu ne doivent pas être interprétées comme celles
    d'un autre jeu.

L'application peut conserver une copie locale pour l'affichage et
l'expérience utilisateur. Cette copie ne doit pas être considérée comme
une preuve incontestable qu'un avantage est encore valide.

## 6. Authenticité, intégrité et anti-fraude

Une récompense peut avoir une valeur réelle. Un simple fichier JSON
modifiable par le joueur ne suffit donc pas à garantir qu'elle a été
légitimement attribuée.

### 6.1 Signature

Le serveur émetteur devrait signer l'enveloppe de récompense. Le client
vérifie cette signature à l'aide d'une clé publique de confiance,
associée à l'émetteur ou à son autorité de publication.

La gestion des clés doit prévoir :

-   l'identification des émetteurs autorisés ;
-   la distribution et la rotation des clés publiques ;
-   la révocation d'une clé compromise ;
-   la version de l'algorithme et du format signé ;
-   la séparation entre clés de test et clés de production.

La signature prouve l'origine et l'intégrité des données ; elle ne
prouve pas à elle seule que la récompense n'a pas déjà été utilisée.

### 6.2 Réception idempotente

Le client doit mémoriser les `reward_id` déjà reçus. Si le serveur
retransmet un message après une déconnexion, le client ne doit pas créer
une seconde récompense.

Le serveur devrait également conserver un historique de ses attributions
et pouvoir retrouver l'état d'une récompense.

### 6.3 Récompense à valeur réelle

Pour un cocktail gratuit, un billet, une remise ou tout autre avantage
utilisable auprès d'un commerçant, le fichier local ne doit pas être
l'unique moyen de validation.

Le bon modèle est un bon ou une attestation portant un identifiant
unique, signé et vérifiable. Au moment de l'utilisation, le personnel ou
un système de caisse doit pouvoir vérifier que :

-   la récompense a bien été émise par une autorité reconnue ;
-   elle correspond au bon événement et au bon destinataire, si
    nécessaire ;
-   elle est dans sa période de validité ;
-   elle n'a pas déjà été utilisée ou révoquée.

Cette vérification peut passer par un service de validation, une
connexion au serveur émetteur ou un mécanisme de validation hors ligne
conçu spécifiquement. Une capture d'écran ou la modification du fichier
local ne doit pas suffire à obtenir un second avantage.

Le serveur de jeu peut donc attribuer le prix, mais la consommation de
ce prix peut relever d'un système distinct, appartenant à l'organisateur
ou au partenaire commercial.

## 7. Responsabilités des composants

### Application cliente du jeu

-   interprète les liens d'invitation propres au jeu ;
-   s'authentifie auprès de Players selon les besoins ;
-   obtient et présente les tickets d'accès ;
-   communique directement avec le serveur de jeu ;
-   reçoit les récompenses par le protocole du jeu ;
-   vérifie leur format et leur authenticité ;
-   les écrit dans `user://` ;
-   affiche leur état et permet leur présentation ou leur utilisation.

### Serveur de jeu

-   définit les conditions d'accès à son instance ;
-   valide les droits présentés lors de la connexion ;
-   gère les tournois et détermine les résultats ;
-   décide de l'attribution des récompenses ;
-   émet les récompenses via le protocole du jeu ;
-   conserve un historique d'émission et peut retransmettre les
    récompenses en attente ;
-   ne peut pas écrire directement sur le poste du joueur.

### Players

-   gère l'identité et l'authentification communes ;
-   peut référencer les jeux, instances et événements ;
-   peut gérer des invitations ou autorisations d'accès transversales ;
-   peut fournir les informations nécessaires à la confiance entre
    clients et serveurs ;
-   peut, à terme, proposer un registre ou un service de vérification
    des récompenses si plusieurs jeux ou partenaires en ont besoin.

Players ne devient pas un serveur de partie, ne relaie pas les messages
de jeu et n'a pas à connaître les règles du tournoi.

### Organisateur ou partenaire

-   définit les conditions commerciales ou événementielles du prix ;
-   indique où et comment le prix peut être utilisé ;
-   dispose du moyen de vérifier et de marquer le prix comme consommé ;
-   gère les éventuelles règles de remplacement, d'expiration ou de
    révocation.

## 8. Disponibilité et fonctionnement en cas de panne

Une fois le joueur admis sur le serveur de jeu, la partie doit pouvoir
continuer sans dépendre d'une disponibilité permanente de Players,
conformément à l'architecture générale de la plateforme.

Le serveur de jeu peut attribuer une récompense même si Players est
temporairement indisponible, à condition qu'il dispose des éléments de
confiance nécessaires et que le protocole le permette.

Le client peut conserver localement une récompense reçue et vérifiée. En
revanche, la vérification finale d'un bon ayant une valeur réelle peut
nécessiter un service en ligne. Il faut distinguer :

-   **réception et conservation** : possibles pendant la session de jeu
    ;
-   **affichage** : possible hors ligne à partir de la copie locale ;
-   **validation de l'utilisation** : dépend du niveau de garantie
    attendu par l'organisateur.

Le protocole devrait prévoir un accusé de réception et une possibilité
de retransmission. Une déconnexion au mauvais moment ne doit pas faire
perdre définitivement une récompense attribuée.

## 9. Impacts d'architecture à anticiper dès maintenant

Il n'est pas nécessaire de construire immédiatement une plateforme
complète de récompenses. En revanche, quelques décisions prises tôt
éviteront de bloquer cette évolution.

### 9.1 Identifiants et contrats communs

Prévoir des identifiants stables pour :

-   le jeu (`game_id`) ;
-   l'instance ou le serveur (`instance_id` / `issuer_id`) ;
-   le joueur (`player_id`) ;
-   l'événement (`event_id`) ;
-   la récompense (`reward_id`).

Ces identifiants ne doivent pas dépendre d'un nom affiché, d'une adresse
réseau ou d'un chemin local.

### 9.2 Protocole client--serveur de jeu

Réserver la possibilité d'ajouter des messages explicites, par exemple :

-   `reward_issued` : émission d'une récompense ;
-   `reward_acknowledged` : confirmation de réception par le client ;
-   `reward_sync` ou équivalent : récupération des récompenses émises
    mais non acquittées.

Les noms sont indicatifs. Le protocole propre à chaque jeu reste libre
de choisir sa représentation et son mécanisme de transport.

Il faut prévoir la compatibilité de version et le comportement d'un
client qui ne comprend pas un type de récompense : il doit pouvoir
ignorer ou mettre en attente un type inconnu sans compromettre la
session.

### 9.3 Module client isolé

Dans le client Godot, prévoir à terme un composant responsable des
récompenses, distinct de la logique de partie. Il pourra gérer :

-   la validation des enveloppes ;
-   la déduplication ;
-   le stockage local ;
-   les migrations de schéma ;
-   l'affichage des notifications ;
-   la liste des récompenses et leur état.

La logique du jeu décidera des types qu'elle sait présenter. Le module
de stockage ne doit pas devenir un interpréteur de contenu exécutable.

### 9.4 Confiance et clés

Ne pas concevoir le système comme si tout serveur découvert était
automatiquement digne de confiance. Il faudra pouvoir identifier les
émetteurs reconnus, distribuer leurs clés publiques et gérer leur
révocation.

Il est utile de distinguer dès maintenant :

-   un serveur simplement joignable ;
-   un serveur autorisé à admettre des joueurs ;
-   un serveur reconnu comme émetteur de récompenses ;
-   un émetteur habilité à délivrer des avantages ayant une valeur
    réelle.

Ces niveaux peuvent être représentés par des capacités ou autorisations
explicites plutôt que par une confiance implicite dans l'adresse du
serveur.

### 9.5 Versionnement

Versionner séparément :

-   le protocole du jeu ;
-   le schéma de récompense ;
-   les types de récompenses propres au jeu ;
-   les règles de validation et les clés de confiance.

Une ancienne version du client doit pouvoir gérer proprement une
récompense inconnue ou un schéma plus récent, sans interprétation
hasardeuse.

### 9.6 Séparation entre données locales et droits serveur

Le stockage `user://` est une copie persistante utile à l'interface. Il
ne doit pas devenir la base de vérité des droits de jeu, des classements
ou des avantages déjà consommés.

Les serveurs et systèmes responsables conservent leurs propres
enregistrements. Le client peut afficher un état local --- reçu,
présenté, utilisé selon les informations disponibles --- mais les
opérations sensibles doivent être vérifiées par l'autorité compétente.

## 10. Ce qu'il ne faut pas faire

-   Ne pas donner au serveur un accès direct au système de fichiers du
    client.
-   Ne pas accepter des chemins de fichiers fournis par le serveur.
-   Ne pas autoriser le téléchargement ou l'exécution de scripts, scènes
    ou extensions arbitraires.
-   Ne pas considérer un fichier local modifiable comme une preuve
    suffisante d'un prix non consommé.
-   Ne pas faire transiter les messages de récompense par Players par
    défaut.
-   Ne pas coupler la fonctionnalité à Godot dans les contrats centraux
    de Players : `user://` est un choix de stockage du client Godot, pas
    un concept universel de la plateforme.
-   Ne pas confondre droit d'accès à une instance, résultat d'une
    compétition et droit d'utiliser une récompense.

## 11. Proposition de mise en œuvre progressive

### Dès maintenant --- préserver les possibilités

1.  Définir les identifiants stables des jeux, instances, joueurs et
    événements.
2.  Prévoir dans le protocole de chaque jeu un mécanisme extensible de
    messages serveur vers client.
3.  Prévoir des messages pouvant être acquittés et retransmis après
    reconnexion.
4.  Définir la frontière de confiance entre Players, le client et les
    serveurs de jeu.
5.  Réserver un espace de données persistant côté client, sans figer
    encore toute l'interface de récompenses.
6.  Versionner les contrats et prévoir le traitement des champs ou types
    inconnus.

### Plus tard --- première version des récompenses

1.  Définir un schéma commun minimal d'enveloppe signée.
2.  Ajouter un gestionnaire de récompenses au client.
3.  Ajouter le stockage et la déduplication dans `user://`.
4.  Ajouter une interface d'inventaire et de notification.
5.  Permettre au serveur de jeu d'émettre des succès ou prix sans valeur
    commerciale.

### Évolution événementielle --- invitations et bons

1.  Ajouter le parcours QR code et les invitations limitées.
2.  Ajouter les autorisations d'accès aux instances, éventuellement
    pilotées par Players.
3.  Définir les émetteurs habilités à produire des bons.
4.  Ajouter la vérification de validité et la prévention de la double
    utilisation.
5.  Intégrer si nécessaire un système externe de l'organisateur ou du
    partenaire.

## 12. Décisions à retenir

-   Une instance de jeu peut être une destination à accès privilégié,
    par invitation ou autorisation.
-   Le QR code est un moyen de découverte et d'amorçage de l'accès, pas
    une preuve permanente à lui seul.
-   Le serveur de jeu est l'autorité sur les résultats de ses parties et
    peut attribuer des récompenses.
-   Le serveur envoie la récompense au client par le protocole du jeu ;
    le client la valide et l'enregistre lui-même.
-   `user://` est adapté à la conservation locale dans un client Godot,
    mais le contenu doit être traité comme une copie locale et
    potentiellement modifiable.
-   Les récompenses doivent être structurées, versionnées, dédupliquées
    et authentifiables.
-   Les récompenses ayant une valeur réelle nécessitent une vérification
    d'utilisation et une protection contre la réutilisation.
-   Players reste la plateforme d'identité, de découverte et
    d'autorisation ; il ne relaie pas les parties.
-   L'architecture doit anticiper ces contrats dès maintenant, sans
    construire prématurément un système complet de récompenses.

**Principe directeur : le serveur attribue, le client conserve et
présente, l'autorité désignée vérifie l'utilisation.**
