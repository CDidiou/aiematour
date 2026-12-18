# Personnages et équilibrage

- **Statut :** Référence (valeurs d'équilibrage provisoires)
- **Domaine :** Moteur
- **Dernière vérification :** 2026-12-17 (lecture du code ; tests non exécutés)
- **Documents associés :** [`rules.md`](rules.md), [`levels.md`](levels.md)

## 1. Caractéristiques

Le jeu comporte six personnages. Leurs valeurs de base sont définies dans `commun/characters.py` et sont communes aux deux camps.

| Personnage | PV | Attaque | Vitesse (px/s) | Portée | Coût |
|---|---:|---:|---:|---:|---:|
| Golem | 420 | 30 | 35 | 30 | 5 |
| Ninja | 160 | 40 | 90 | 30 | 3 |
| Archer | 130 | 28 | 55 | 130 | 3 |
| Dragon | 260 | 45 | 60 | 70 | 5 |
| Pirate | 230 | 34 | 60 | 30 | 4 |
| Mage | 150 | 42 | 45 | 110 | 4 |

- **PV** : points de vie initiaux.
- **Attaque** : dégâts de base par coup.
- **Vitesse** : vitesse de déplacement en pixels par seconde.
- **Portée** : distance d'attaque, à laquelle s'ajoute le rayon de la cible.
- **Coût** : énergie nécessaire au placement avant application du multiplicateur du camp.

Les multiplicateurs de PV, d'attaque et de coût sont définis par camp dans `ParametresCamp` ; ils ne changent pas les valeurs de base de `Personnage`. Voir [`levels.md`](levels.md).

## 2. Rôles indicatifs

Les rôles décrivent les compromis induits par les caractéristiques ; ils ne constituent pas des règles supplémentaires.

| Personnage | Atout principal | Limite principale |
|---|---|---|
| Golem | Très grande résistance | Lent, portée courte et coût élevé |
| Ninja | Très rapide, attaque élevée | Peu de PV et portée courte |
| Archer | Portée maximale | Peu de PV |
| Dragon | Attaque de base maximale | Coût élevé |
| Pirate | Caractéristiques intermédiaires et équilibrées | Pas de spécialisation dominante |
| Mage | Attaque élevée et longue portée | Peu de PV |

## 3. Relations de force et de faiblesse

Chaque personnage possède un adversaire contre lequel il est avantagé et un autre contre lequel il est désavantagé.

| Personnage attaquant | Fort contre | Faible contre |
|---|---|---|
| Golem | Ninja | Mage |
| Ninja | Archer | Golem |
| Archer | Dragon | Ninja |
| Dragon | Pirate | Archer |
| Pirate | Mage | Dragon |
| Mage | Golem | Pirate |

Les coefficients sont définis dans `Regles` et peuvent varier selon le profil :

- avantage : dégâts multipliés par `multiplicateur_force` ;
- faiblesse : dégâts multipliés par `multiplicateur_faiblesse` ;
- sans relation : dégâts de base inchangés.

Ces modificateurs s'appliquent aux attaques entre soldats. Ils ne modifient pas les dégâts infligés aux tours. Les valeurs par profil sont répertoriées dans [`levels.md`](levels.md).

## 4. Coût et déploiement

Le coût de base est indiqué dans le tableau des caractéristiques. Le coût réellement prélevé est :

```text
cout_effectif = personnage.cout * camp.cout_personnages
```

Chaque camp paie sur sa propre réserve. Le moteur vérifie le coût et les autres conditions de placement ; l'IA est soumise à la même validation qu'un joueur.

## 5. Principes d'équilibrage

Les personnages sont conçus pour être complémentaires : résistance, vitesse, portée, puissance et relations de contre encouragent l'adaptation à la situation.

Les valeurs sont des paramètres de jeu provisoires, pas une garantie d'équilibre définitif. Leur évolution doit être évaluée par des tests de combat, des simulations et des parties réelles. Toute modification des caractéristiques de base doit être cohérente avec les règles de combat et les profils de difficulté.
