# Vision simple du produit

AieMaTour (« La Bataille des Tours ») est un jeu de stratégie en temps réel dans lequel deux camps déploient des personnages et cherchent à détruire les tours adverses.

Le projet est personnel, non commercial et sert aussi de support d'apprentissage du développement logiciel.

## Expérience recherchée

- Jouer une partie solo complète contre l'intelligence artificielle.
- Jouer à deux, sur un réseau local ou par Internet, avec ou sans compte.
- Comprendre les interruptions réseau et pouvoir reprendre une partie dans le délai prévu.
- Retrouver une expérience de jeu cohérente en solo et en duel, même si leur exécution technique diffère.

À partir de la V7, toute connexion passe par le serveur de joueurs, solo et duel local compris : la simplicité d'un chemin unique est préférée au jeu sans service central.

## Principes directeurs

1. En réseau, le serveur est l'autorité sur l'état de la partie et les actions autorisées.
2. Les responsabilités du client, de la partie, du salon et de la connexion sont distinctes.
3. Le client dépend de contrats de partie et de données d'affichage, pas des mécanismes internes du serveur.
4. Les échanges entre composants reposent sur des contrats explicites et compatibles.
5. Le solo et le duel restent possibles en invité, sans compte.
6. Les évolutions préparent les besoins plausibles sans ajouter d'abstractions prématurées.
7. Une évolution technique ne modifie pas implicitement les règles du jeu.

## Trajectoire envisagée

| Version   | Intention                                                             |
|---        |---                                                                    |
| V1        | Jeu solo contre l'IA                                                  |
| V2        | Préserver le solo et livrer un duel LAN pour deux joueurs invités     |
| V3        | Client pur : solo et duel rejoignent un serveur indépendant, menu en écrans Pygame-ce |
| V4        | Passer au client Godot, Android en priorité |
| V5        | Connexion unique, client Godot seul, découverte locale et accès Internet |
| V6        | Introduire les spectateurs                                            |
| V7        | Introduire comptes, profils, statistiques persistantes, serveur de joueurs |
| V8        | Réduire le caractère aléatoire de l'IA                                |
| V9        | Proposer plusieurs cartes                                             |

Ces versions expriment une direction, pas des engagements de livraison. Chaque évolution doit être évaluée et arbitrée avant d'entrer dans la planification. En particulier, Godot, les serveurs publics, Internet, le matchmaking, Android et les comptes ne sont pas des prérequis de la V2.
