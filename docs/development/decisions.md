# Décisions structurantes

Ce document conserve les arbitrages qui engagent durablement le produit ou son architecture. Il ne remplace ni les contrats détaillés du jeu et du réseau, ni la description de l'architecture.

## Principes d'architecture

- Le serveur est l'unique autorité sur l'état d'une partie réseau et sur les autorisations.
- Les identités de joueur, les connexions, les salons et les parties sont des notions distinctes. La fermeture d'une connexion ne détruit pas immédiatement l'identité du joueur ni la partie.
- Le salon organise les participants avant le jeu ; la partie porte la simulation.
- Le client utilise un contrat de partie indépendant de l'exécution locale ou réseau.
- Le mode solo V1 reste local et ne dépend pas du serveur.
- Les données transmises au client sont des vues nécessaires à son rôle ; les secrets et données d'autorisation ne sont pas diffusés.

## Décisions de la V2

| Sujet | Décision actée |
|---|---|
| Participants | Deux joueurs humains au maximum par salon ; pas de spectateur ni de troisième joueur en V2. |
| Comptes | Les joueurs invités sont pris en charge ; aucun compte n'est requis. |
| Transport | WebSocket, messages JSON et validation stricte ; version de protocole VP1.0 pour la V2. |
| Autorité | La simulation réseau et les autorisations sont contrôlées par le serveur. |
| Exécution | Le serveur héberge plusieurs parties indépendantes en mémoire du processus ; pas de base de données, broker ou service externe en V2. |
| Temps | La simulation progresse par ticks ; le séquencement des messages est distinct du temps logique du jeu. |
| Actions | Les commandes sont identifiables et dédupliquées ; leur résultat métier est communiqué après traitement effectif. |
| Synchronisation | Le client reçoit des snapshots et peut demander une resynchronisation. |
| Reconnexion | La partie est suspendue à la déconnexion ; une reprise est possible pendant une fenêtre de 60 secondes ; le jeton est renouvelé après reprise réussie. |
| Jetons | Les jetons de reprise sont opaques, distincts des identifiants publics et jamais exposés dans les données de partie. |
| Erreurs | Les erreurs de protocole, refus métier et erreurs serveur sont distingués ; un refus métier ne ferme pas systématiquement la connexion. |
| Triche | Le serveur seul autorise le mode triche ; son activation est fixée pour la partie et rend celle-ci non classée. |
| Statistiques | Le solo conserve des statistiques locales ; les duels invités ne produisent pas de résultats officiels classés en V2. |
| Client | Le menu actuel est conservé pour la V2 ; aucune migration graphique n'est requise pour livrer le duel. |

## Distinctions : serveur, salon, partie, connexion

Ces quatre notions ne se confondent pas.

| Notion | Rôle |
|---|---|
| **Serveur** | Processus qui écoute les connexions, détient l'autorité de simulation et conserve les salons et parties en mémoire. |
| **Salon** | Organisation des participants et des conditions de démarrage, avant et entre les parties. |
| **Partie** | Instance de simulation (ticks, état, camps, résultat). |
| **Connexion** | Canal WebSocket éphémère entre un client et le serveur. |

Une connexion peut disparaître sans détruire immédiatement le joueur, le salon ou la partie. La disparition du **processus serveur** met fin à tout ce qu'il héberge.


## Identités et cycle de vie

L'identité de joueur est distincte de l'identité de connexion et, si elle existe un jour, de l'identité de compte. Un joueur invité possède une identité temporaire. Le pseudo est une donnée de présentation, jamais une clé d'identité.

Une connexion est éphémère. Le joueur peut reprendre sa session dans la fenêtre prévue, avec un nouveau jeton après reprise. Une partie survit aux connexions tant que son cycle de vie le permet. Le salon et la partie ont des responsabilités et des cycles de vie distincts.


## Serveur local : propriété et cycle de vie

### Propriété du processus

Lorsqu'un joueur héberge depuis le client desktop, le serveur de parties est lancé en **sous-processus** du client hébergeur. C'est le même programme qu'un serveur autonome (`aiematour-serveur` ou équivalent), exécuté localement. Le client ne partage pas de mémoire avec ce processus : il s'y connecte uniquement par le protocole, à une adresse fournie après démarrage.

Le client hébergeur est propriétaire du cycle de vie de ce sous-processus : il le démarre, en confirme la disponibilité et l'arrête.

### Conditions et moment du démarrage

Le serveur local démarre **à la demande d'hébergement** (création de salon / héberger une partie), pas au lancement du menu. Deux modes d'écoute sont prévus :
- écoute limitée à la machine (`127.0.0.1`) pour un usage strictement local ;
- écoute ouverte au réseau local (`0.0.0.0`) pour un duel LAN, avec un port configurable (défaut 8765) ou un port libre choisi par le système.

Le démarrage n'implique ni découverte automatique, ni accès Internet, ni infrastructure externe.

### Confirmation de disponibilité

Après le lancement du sous-processus, le client **sonde** l'adresse d'écoute (acceptation TCP) pendant un délai borné. Ce n'est qu'après confirmation de disponibilité que le client se connecte en WebSocket et que l'adresse est considérée comme utilisable. Tant que la sonde n'a pas réussi, aucune partie ni salon n'est engagé sur ce serveur.

### Traitement des erreurs de démarrage

Si le port est déjà occupé, si le processus s'arrête prématurément, ou si le délai de démarrage est dépassé, le démarrage échoue de façon explicite. Le client annule alors le sous-processus le cas échéant, n'entre pas en salon, et signale l'échec à l'utilisateur. Un échec de démarrage ne laisse pas de serveur orphelin volontairement actif.

### Conséquences de la fermeture du client hébergeur

La fermeture de l'application hébergeuse **arrête le processus serveur** qu'elle a lancé (y compris via un enregistrement de nettoyage en sortie de processus). Il n'y a **pas de migration d'hôte** : les autres clients voient la perte du serveur et la partie en cours est interrompue. La reconnexion prévue pour un joueur déconnecté ne s'applique pas à la disparition du processus serveur lui-même.

### Comportement après une fin de partie

La fin d'une partie (victoire, défaite, égalité ou abandon métier) **ne ferme ni le salon ni le serveur**. Le salon et le processus restent disponibles pour permettre une nouvelle partie entre les mêmes participants, tant que le salon n'est pas quitté explicitement et que le serveur n'est pas arrêté.

## Navigation : fin de partie, retour au menu, fermeture

| Action | Effet |
|---|---|
| **Fin de partie** | La simulation se termine ; le salon et le serveur sont conservés pour une éventuelle nouvelle partie. |
| **Quitter la partie** | Retour au salon ; le serveur continue d'écouter ; le salon demeure. |
| **Quitter le salon** | Fermeture du salon ; côté hébergeur, arrêt du serveur local associé. |
| **Fermeture de l'application** | Arrêt du serveur local lancé par ce client, avec l'application. |
| **Perte de l'hébergeur** | Interruption de la partie pour tous ; pas de migration d'hôte. |

La reconnexion dans la fenêtre de 60 secondes concerne la perte temporaire de **connexion** d'un joueur, pas la perte du processus serveur.

## Identités et cycle de vie

L'identité de joueur est distincte de l'identité de connexion et, si elle existe un jour, de l'identité de compte. Un joueur invité possède une identité temporaire. Le pseudo est une donnée de présentation, jamais une clé d'identité.

Une connexion est éphémère. Le joueur peut reprendre sa session dans la fenêtre prévue, avec un nouveau jeton après reprise. Une partie survit aux connexions tant que son cycle de vie le permet. Le salon et la partie ont des responsabilités et des cycles de vie distincts ; le serveur leur est commun tant qu'il tourne.

## V3 — Architecture client-serveur unifiée pour le solo et le duel

### Décision

Le jeu utilise une architecture client-serveur unique pour tous les modes de jeu, solo et duel.
Le serveur local est démarré à la demande lorsqu'un joueur entre dans un parcours de jeu et arrêté proprement lorsqu'il revient au menu principal.

### Principes retenus

1. Un seul serveur local est utilisé pour le solo et le duel.
2. Le solo et le duel utilisent le même protocole réseau.
3. Le moteur de simulation reste unique et autoritaire côté serveur.
4. L'intelligence artificielle est exécutée côté serveur.
5. Le client conserve un rôle de présentation et de transmission des commandes.
6. Le serveur reste actif entre la fin d'une partie et le retour au menu, afin de permettre de rejouer sans redémarrage.
7. Le retour au menu principal entraîne l'arrêt propre du serveur local.
8. Le cycle de vie du serveur doit être maîtrisé sous Windows et Linux, y compris en cas de fermeture anormale de l'application hôte.

### Objectifs

- Supprimer la dualité entre moteur local et moteur réseau.
- Mutualiser les règles, les mécanismes de synchronisation et les tests.
- Préserver le fonctionnement et les règles du mode solo historique.
- Simplifier les évolutions futures des modes de jeu.

### Hors périmètre

- Serveur distant ou hébergement public.
- Comptes utilisateurs.
- Migration d'hôte.
- Découverte automatique des serveurs.
- Refonte des règles du jeu.



## Évolutions non décidées

Les éléments suivants ne sont pas autorisés implicitement par leur présence dans la vision :

- serveurs publics, accès Internet, matchmaking, traversée NAT ou relais ;
- comptes obligatoires, profils persistants et classement ;
- admission et diffusion de spectateurs ;
- migration vers Godot ou abandon du client actuel ;
- séparation du dépôt en plusieurs dépôts.

Chacun nécessite une décision explicite avant planification. Les détails du contrat réseau et des messages sont définis dans `network/protocol.md` ; les responsabilités des composants sont décrites dans `network/architecture.md`.
