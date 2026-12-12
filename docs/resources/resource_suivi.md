# AieMaTour — Suivi de la gestion des ressources

**Document de suivi opérationnel**

- Projet : AieMaTour
- Domaine : Architecture client / Gestion des ressources
- Document de conception associé : [`resource_architecture.md`](resource_architecture.md)
- Rôle : suivre l’état réel du code, les validations et les prochaines étapes.

---

## 1. Règles de tenue du suivi

- Mettre à jour ce document au fil des modifications du code.
- Ne cocher une tâche que lorsque son implémentation est présente et vérifiée.
- Indiquer les tests exécutés, leur résultat et, si nécessaire, les limites de l’environnement.
- Conserver les décisions d’architecture dans `resource_architecture.md` ; consigner ici leur état d’application.
- Distinguer « implémenté », « testé » et « validé » : ces états ne sont pas équivalents.

## 2. État courant

À renseigner à chaque revue du projet. Ne pas déduire l’état réel du code des seules cases historiques de la feuille de route.

| Élément | État | Preuve / commentaire |
|---|---|---|
| Socle des modèles de thèmes | Validé sur les tests du chapitre 10 | Six images obligatoires ; alpha strictement entier ; mappings immuables ; couleurs `CouleurHex` avec conversion `.rgb` centralisée et sérialisation hexadécimale conservée. |
| Chargement et validation TOML | Validé pour les chemins | TOML résolu dans `resources/themes`; liens symboliques externes refusés. |
| Chargeur physique | Implémenté et testé | `ChargeurRessources` délègue aux adaptateurs injectés et applique les replis définis pour les ressources facultatives. |
| Tests du socle et des ressources | Validés sur le périmètre couvert | `PYTHONPATH=src python -m pytest -q` : 273 réussis le 08/12/2026. Compilation Python réussie (`compileall`). Ruff non exécuté : commande absente de l'environnement. |
| Gestionnaire central | Implémenté et testé | `GestionnaireRessources` charge le thème, possède les adaptateurs, met en cache images/polices/sons, précharge et gère une fermeture idempotente. |
| Chargement des images, polices et sons | À vérifier | |
| Intégration du menu Tkinter | À vérifier | |
| Intégration du jeu Pygame | À vérifier | |
| Thèmes multiples | À vérifier | |
| Packaging PyInstaller | À vérifier | |

### Historique des validations

| Date | Périmètre | Commande / méthode | Résultat |
|---|---|---|---|
| 08/12/2026 | Validation des chemins, liens symboliques et six images obligatoires | `PYTHONPATH=src python -m pytest -q` | 184 tests réussis. |
| 08/12/2026 | Immutabilité profonde et typage strict des valeurs alpha | `PYTHONPATH=src python -m pytest -q` ; `PYTHONPATH=src python -m compileall -q src tests` | 201 tests réussis ; compilation réussie. Ruff non disponible dans l'environnement. |
| 08/12/2026 | Conversion RGB centralisée et complétude du chapitre 10 | `PYTHONPATH=src python -m pytest -q` ; `PYTHONPATH=src python -m compileall -q src tests` | 237 tests réussis après ajout des cas RGB, champs obligatoires, ressources facultatives et erreurs TOML. |
| 08/12/2026 | Chargeur physique, caches, préchargement et cycle de vie du gestionnaire | `PYTHONPATH=src python -m pytest -q` ; `PYTHONPATH=src python -m compileall -q src tests` | 273 tests réussis ; compilation réussie. Ruff non exécuté : commande absente de l'environnement. |

### Points ouverts / anomalies

| Priorité | Sujet | Action attendue | État |
|---|---|---|---|
|---|---|---|---|
| P1 | Validation complète du socle | Conversion RGB et couverture des scénarios du chapitre 10 implémentées et testées ; exécuter Ruff dans l'environnement de développement lorsque disponible | À vérifier pour Ruff |
| P2 | Course entre validation et ouverture de ressource | La résolution protège contre les liens symboliques statiques ; évaluer le risque de modification concurrente du système de fichiers si le modèle de menace l'exige | À évaluer |

---

## 3. Feuille de route

Les étapes ci-dessous sont reprises du document initial. Les cases sont conservées telles quelles lors de la scission ; elles ne constituent pas une nouvelle vérification de l’état du dépôt. Elles devront être réévaluées à partir du code et des tests.

## 11. Plan de développement

Le développement sera réalisé en plusieurs étapes indépendantes et vérifiables.

### Étape 1 — Socle de gestion des thèmes

**Objectif :** disposer d'un thème chargé et validé.

Travaux :
- [x] Conserver le package existant `resources`.
- [x] Créer et compléter `theme.py`.
- [x] Définir les modèles Pydantic.
- [x] Définir les règles strictes de validation des couleurs (`#RRGGBB`).
- [x] Définir et appliquer les modèles des ressources.
- [x] Adapter `config_models.py` avec `resources` et `affichage`.
- [x] Ajouter les préférences de fenêtre et le thème actif à `AppConfig`.
- [x] Créer `chargeur_theme.py` (l'ancien import depuis `chargeur.py` reste temporairement compatible).
- [x] Vérifier les chemins des ressources et empêcher les sorties de la racine, y compris via les liens symboliques.
- [x] Aligner les références du thème classique sur les fichiers présents.
- [x] Ajouter les tests unitaires du socle.
- [x] Couvrir les chemins ambigus, les traversées et les liens symboliques internes/externes.
- [x] Rendre obligatoires les six déclarations et fichiers images de personnages.
L'immutabilité des mappings de ressources, le typage strict des paramètres alpha et la conversion centralisée des couleurs en RGB sont implémentés et couverts par les tests. La suite actuelle couvre les scénarios du chapitre 10 ; Ruff reste à exécuter dans un environnement où il est installé.

### Étape 2 — Gestionnaire central

**Objectif :** centraliser l'accès à toutes les ressources.

Travaux :
- [x] Créer `gestionnaire.py`.
- [x] Créer `chargeur.py`.
- [x] Intégrer le chargement du thème dans le gestionnaire.
- [x] Implémenter le chargement des images via le chargeur et son adaptateur graphique.
- [x] Implémenter le chargement des polices via le chargeur et son adaptateur graphique.
- [x] Implémenter le chargement des sons via le chargeur et son adaptateur audio.
- [x] Mettre en place les caches (images par nom, polices par nom/taille, sons par nom).
- [x] Gérer les ressources manquantes via les replis du chargeur et ignorer les noms non déclarés au préchargement.
- [x] Ajouter les tests unitaires du chargeur et du gestionnaire avec adaptateurs simulés.

**Critère de validation :**

Une instance de `GestionnaireRessources` doit permettre d'accéder aux ressources chargées sans connaître leurs chemins physiques.

### Étape 3 — Intégration dans le menu Tkinter

**Objectif :** appliquer le thème à l'ensemble du menu.

Travaux :
- [ ] Initialiser le gestionnaire dans le processus du menu.
- [ ] Remplacer les couleurs codées en dur.
- [ ] Centraliser les styles des widgets.
- [ ] Appliquer les polices du thème.
- [ ] Gérer les images d'interface.
- [ ] Prévoir les sons des interactions si nécessaire.

**Critère de validation :**

Le menu doit utiliser le thème actif sans dépendre de valeurs graphiques codées directement dans ses modules.

### Étape 4 — Intégration dans le jeu Pygame

**Objectif :** supprimer les dépendances directes aux ressources physiques dans le rendu.

Travaux :
- [ ] Initialiser le gestionnaire dans `jeu.py`.
- [ ] Adapter les appels à `dessiner()`.
- [ ] Remplacer les couleurs RGB codées en dur.
- [ ] Centraliser l'accès aux images.
- [ ] Centraliser l'accès aux polices.
- [ ] Intégrer les effets visuels du thème.
- [ ] Intégrer les sons du jeu.

**Critère de validation :**

Le jeu doit fonctionner avec le thème actif sans modifier les règles métier.

### Étape 5 — Gestion des thèmes multiples

**Objectif :** permettre plusieurs apparences pour AieMaTour.

Travaux :
- [ ] Créer un deuxième thème.
- [ ] Vérifier l'indépendance des thèmes.
- [ ] Ajouter la sélection du thème dans la configuration.
- [ ] Tester le changement de thème au redémarrage.
- [ ] Vérifier la cohérence des ressources référencées.

Exemples de thèmes futurs :
- Classique.
- Médiéval.
- Futuriste.
- Sombre.

**Critère de validation :**

Changer le nom du thème dans `config_app.yaml` doit modifier l'apparence de toute l'application sans modifier le code client.

### Étape 6 — Distribution et packaging

**Objectif :** garantir le fonctionnement dans la version distribuée.

Travaux :
- [ ] Vérifier l'inclusion du répertoire `resources/`.
- [ ] Adapter la résolution des chemins pour PyInstaller.
- [ ] Vérifier le chargement des fichiers TOML.
- [ ] Vérifier les images, polices et sons dans la version compilée.
- [ ] Tester le lancement depuis différents répertoires de travail.

**Critère de validation :**

La version distribuée doit retrouver toutes ses ressources sans dépendre de l'arborescence du poste de développement.

## 16. Ordre de réalisation retenu

| Ordre | Étape | Priorité |
|---|---|---|
| 1 | Socle et validation des thèmes | Haute |
| 2 | Gestionnaire central des ressources | Haute |
| 3 | Intégration Tkinter | Haute |
| 4 | Intégration Pygame | Haute |
| 5 | Thèmes multiples | Moyenne |
| 6 | Packaging et distribution | Moyenne |

**Décision finale :** procéder par incréments, en validant chaque étape par des tests avant de passer à la suivante.

La première livraison porte exclusivement sur le modèle `Theme`, le chargement TOML et la validation des ressources. Aucun changement majeur ne sera apporté au rendu graphique avant la validation de ce socle.

## 4. Prochaine revue

À chaque revue, compléter au minimum :

1. Les éléments réellement présents dans le code.
2. Les tests exécutés et leur résultat.
3. Les écarts entre le code, la conception et la feuille de route.
4. Les tâches pouvant être déclarées terminées.
5. Le prochain objectif et son critère de sortie.

---

Référence de conception : [`resource_architecture.md`](resource_architecture.md).
