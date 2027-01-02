# Règles du jeu

## Objectif

La Bataille des Tours est un jeu de stratégie en temps réel opposant deux camps. Chaque camp déploie des personnages pour détruire les trois tours adverses. Un camp gagne dès qu'il détruit la tour centrale adverse, qui frappe plus fort et plus loin que les deux autres. Au bout de 3 minutes de jeu, le camp qui a conservé la plus grande part de ses PV de tours gagne ; à parts égales, la partie est prolongée d'une minute, puis départagée de la même façon ; toujours à parts égales, elle est nulle. Si les deux camps perdent leur dernière tour au même terme d'un pas de simulation, la partie est nulle.

Le terrain est un rectangle de 480 × 600 unités. Chaque camp déploie ses personnages dans sa moitié ; la ligne médiane et les bords horizontaux sont exclus des zones de pose. Les deux camps suivent les mêmes règles. Leurs paramètres peuvent toutefois différer selon le profil de partie.

## Déploiement et énergie

Chaque camp possède une réserve d'énergie indépendante, limitée par un maximum et alimentée progressivement. Déployer un personnage consomme immédiatement son coût effectif. Un déploiement n'est accepté que si la partie est en cours, si le personnage existe, si la position appartient à la zone du camp et si l'énergie est suffisante.

Un refus ne modifie pas l'état de la partie. Les commandes humaines et les propositions de l'IA sont soumises aux mêmes règles de validation.

## Combats

Un soldat recherche d'abord un soldat adverse à proximité ; s'il en trouve, il cible le plus proche. À défaut, il se dirige vers la tour adverse vivante la plus proche. La rivière ne se franchit que par les deux ponts, sauf pour le Dragon, qui vole ; les tirs passent au-dessus de l'eau, pas les coups au corps à corps, et rien ne se pose dans l'eau. « Le plus proche » se mesure à la distance à parcourir. Il se déplace vers sa cible tant qu'elle est hors de portée, puis attaque lorsque son délai d'attaque est écoulé.

Les dégâts entre soldats tiennent compte des relations de force et de faiblesse définies pour les personnages. Ces modificateurs ne s'appliquent pas aux dégâts infligés aux tours.

Chaque tour vivante peut tirer automatiquement sur le soldat adverse vivant le plus proche situé dans sa portée, sous réserve de son délai de recharge. Une tour détruite ne tire plus et ne constitue plus une cible valide.

## Temps et fin de partie

La simulation avance par pas fixes de 0,05 seconde, soit 20 pas par seconde. Elle ne dépend pas de la fréquence de rendu graphique. Les délais de déplacement, d'attaque, de tir et de régénération sont exprimés dans le temps de simulation.

À la fin de chaque pas, le moteur détermine si la partie continue, si l'un des camps a gagné ou si la partie est nulle. Une partie terminée ne progresse plus et n'accepte plus de déploiement. L'abandon entraîne la défaite du camp qui abandonne.

## Mode triche

Le mode triche est une variante explicitement autorisée par la configuration du serveur. En réseau, il est demandé lors de la création du salon et reste fixé pour toute la partie. Le serveur peut le refuser ; il est interdit lorsqu'un salon accueille deux joueurs humains. Le client ne peut pas s'accorder lui-même cette autorisation.

Une partie utilisant les règles de triche est irréversiblement non classée. En solo, le mode triche peut être activé par le joueur, si le serveur l'autorise (`features.cheat_mode`). Il ne rend pas les résultats éligibles à un classement officiel.

Le mode triche ne réintroduit ni pause volontaire ni redémarrage en cours de partie : pour rejouer, une nouvelle partie est créée.
