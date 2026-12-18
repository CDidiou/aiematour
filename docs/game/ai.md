# Intelligence artificielle

## Rôle

L'intelligence artificielle contrôle les renforts d'un camp. Elle décide quand proposer une vague, quels personnages choisir et où les déployer. Elle ne simule pas les unités et ne modifie pas directement l'état de la partie.

## Décisions et validation

L'IA prépare des propositions de déploiement à partir des paramètres de son profil, de l'énergie disponible et des coûts des personnages. Les vagues sont des tentatives : une énergie insuffisante peut réduire leur taille ou empêcher tout déploiement.

Chaque proposition est ensuite soumise par le moteur aux mêmes validations qu'une commande humaine. L'IA ne peut donc contourner ni la zone de pose, ni les coûts, ni l'état de la partie. Un refus métier reste de la responsabilité du moteur, pas de l'IA.

## Reproductibilité

Les choix aléatoires de l'IA utilisent le générateur associé à la partie. À graine et déroulement identiques, les décisions sont reproductibles. Cette propriété permet de comparer des profils et d'analyser une partie sans rendre l'IA dépendante de l'interface graphique ou du transport réseau.

## Paramètres et évolution

Les principaux paramètres sont le délai entre les vagues, le nombre maximal de propositions par vague et les limites de placement. Ils sont indépendants du camp piloté.

Une stratégie plus élaborée pourra exploiter une représentation en lecture seule de la partie. Elle devra conserver la séparation fondamentale : l'IA propose des actions, le moteur reste seul responsable de leur validation et de leur application.
