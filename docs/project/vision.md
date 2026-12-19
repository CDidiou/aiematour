# Vision du produit

AieMaTour (« La Bataille des Tours ») est un jeu de stratégie en temps réel dans lequel deux camps déploient des personnages et cherchent à détruire les tours adverses.

Le projet est personnel, non commercial et sert aussi de support d'apprentissage du développement logiciel.

## Expérience recherchée

- Jouer une partie solo complète contre l'intelligence artificielle.
- Jouer à deux sur un réseau local, sans compte ni service externe.
- Comprendre les interruptions réseau et pouvoir reprendre une partie dans le délai prévu.
- Retrouver une expérience de jeu cohérente en solo et en duel, même si leur exécution technique diffère.

Le mode solo doit rester disponible sans Internet. Le duel LAN ne doit pas introduire de dépendance à un service central.

## Principes directeurs

1. En réseau, le serveur est l'autorité sur l'état de la partie et les actions autorisées.
2. Les responsabilités du client, de la partie, du salon et de la connexion sont distinctes.
3. Le client dépend de contrats de partie et de données d'affichage, pas des mécanismes internes du serveur.
4. Les échanges entre composants reposent sur des contrats explicites et compatibles.
5. Le solo et le jeu en invité restent possibles sans compte ni service distant.
6. Les évolutions préparent les besoins plausibles sans ajouter d'abstractions prématurées.
7. Une évolution technique ne modifie pas implicitement les règles du jeu.

## Trajectoire envisagée

| Version   | Intention                                                             |
|---        |---                                                                    |
| V1        | Jeu solo contre l'IA                                                  |
| V2        | Préserver le solo et livrer un duel LAN pour deux joueurs invités     |
| V3        | Client pur : solo et duel rejoignent un serveur indépendant, menu en écrans Pygame-ce |
| V4        | Évaluer un client Godot pour le PC et le mobile (portage mobile hors périmètre avant) |
| V5        | Unifier les parcours de connexion aux différents types de serveurs    |
| V6        | Introduire les spectateurs                                            |
| V7        | Introduire comptes, profils et statistiques persistantes              |
| V8        | Réduire le caractère aléatoire de l'IA                                |
| V9        | Proposer plusieurs cartes                                             |

Ces versions expriment une direction, pas des engagements de livraison. Chaque évolution doit être évaluée et arbitrée avant d'entrer dans la planification. En particulier, Godot, les serveurs publics, Internet, le matchmaking, Android et les comptes ne sont pas des prérequis de la V2.

## Périmètre de la V2

La V2 vise un démonstrateur jouable du duel LAN entre deux joueurs invités, tout en conservant le client graphique actuel. Le parcours de référence est volontairement simple : un joueur héberge un salon et communique ses informations ; le second le rejoint. Le serveur est autoritaire pendant le duel.

Le mode solo V1 est préservé et reste indépendant du serveur. La découverte automatique du LAN et la préparation de données adaptées à plusieurs catégories de participants sont des compléments facultatifs : elles ne conditionnent pas la livraison du duel.
