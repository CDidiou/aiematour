# État du projet

Ce document est l'unique référence de l'état constaté du projet. Il distingue l'objectif décidé, sa réalisation dans le code et sa validation. Une fonctionnalité implémentée n'est pas considérée comme validée tant que les tests ou essais prévus n'ont pas été exécutés.

## Synthèse

| Élément | État connu | Commentaire |
|---|---|---|
| V1 — jeu solo contre l'IA | Réalisée | Le mode solo est la base fonctionnelle à préserver. |
| V2 — démonstrateur de duel LAN | En cours | C'est la priorité actuelle. |
| Préparation des contrats (étape 0) | Référencée dans la roadmap | Les validations effectives doivent être confirmées avant clôture. |
| Abstraction de partie et intégration réseau (étape 1) | Réalisée selon le suivi de réalisation | Le parcours utilisateur complet de salon reste distinct. |
| Parcours complet du duel (étape 2) | Implémenté ; essai deux machines (2.6) à réaliser | Hébergement, jonction, salon, partie, retour au salon, états de connexion : codés et testés en boucle locale (voir `docs/testing/lan-trial.md` pour l'essai restant). |
| Durcissement V2 (étape 3) | À réaliser / valider | Reconnexion, resynchronisation, non-régression et validation finale. |

## Points de validation de la V2

La livraison ne peut être déclarée terminée qu'après vérification des points suivants :

- création d'un salon par un joueur et jonction par un second joueur invité ;
- déroulement complet d'une partie à deux joueurs ;
- affichage cohérent des résultats et des refus métier ;
- suspension, reprise et expiration après déconnexion ;
- cohérence des séquences, snapshots et mécanismes de resynchronisation ;
- absence de régression du mode solo ;
- tests automatisés nécessaires passants ;
- essai réel sur deux machines physiques du même réseau local.

## Limites de l'état documenté

Les anciens relevés de tests, nombres de tests, dates de vérification, inventaires de classes et listes détaillées de tâches ne constituent pas une preuve d'état actuel et ne sont pas reconduits ici. Les résultats doivent être actualisés à partir d'une exécution réelle de la suite et des essais d'acceptation avant toute annonce de validation.
