# Rôle de `ai.py` — Intelligence artificielle de La Bataille des Tours

- **Statut :** Référence
- **Domaine :** Moteur
- **Dernière vérification :** À vérifier (non relue depuis la migration)
- **Documents associés :** `engine/levels.md`, `tests/engine_tests.md`

## 1. Objectif

Le module `ai.py` regroupe les décisions prises automatiquement par un camp contrôlé par l'ordinateur.

Il représente le **cerveau d'un camp** : il décide quand envoyer des renforts, quels personnages choisir et où les poser.

`ai.py` ne doit pas devenir un second moteur de jeu. Il **propose** des actions ; le moteur les **valide et les applique**, exactement comme pour un joueur humain.

## 2. Principe : l'IA est un contrôleur sans privilège

Un camp est piloté par un *contrôleur* : un humain (via le client) ou une IA. Le moteur ne fait pas la différence : quel que soit le contrôleur, une pose passe par la même méthode, `Partie.poser_avec_resultat(camp, nom, x, y)`, qui applique les mêmes règles :

- la partie doit être en cours ;
- le personnage doit exister ;
- la position doit être dans la zone du camp ;
- le camp doit avoir assez d'énergie, et la dépense est prélevée sur **sa** réserve.

L'IA n'a donc ni énergie gratuite, ni accès à une zone interdite, ni création directe de soldats. Les poses qu'elle propose peuvent être refusées par le moteur (un refus est écrit dans le journal en avertissement) ; dans l'implémentation actuelle l'IA ne propose que des poses qu'elle sait pouvoir payer et situées dans sa zone, si bien qu'un refus signalerait un défaut de cohérence.

Cette symétrie permet :

- de jouer humain contre IA, IA contre IA (`camps_ia=(Camp.A, Camp.B)`) ou humain contre humain, sans modifier les règles ;
- de tester l'équilibrage en faisant jouer l'IA des deux côtés.

## 3. Responsabilités de `ai.py`

Le module décide des actions propres à un camp :

- gérer le délai entre deux vagues ;
- déterminer le moment où le camp envoie des renforts ;
- choisir le ou les personnages à envoyer, parmi ceux que le camp peut payer ;
- choisir leurs positions d'apparition dans les limites prévues par `ParametresIA` ;
- à terme, accueillir des stratégies plus élaborées sans déplacer les règles générales du jeu.

### Comportement actuel

Chaque IA est associée à un camp et à une partie. À chaque pas de simulation (20 Hz), elle reçoit la durée du pas `dt` (toujours `DT = 0,05 s`), l'énergie courante de son camp et une fonction donnant le coût d'un personnage pour ce camp :

1. `attente` est décrémenté de `dt` ; tant qu'il reste strictement positif, l'IA ne fait rien (un reste inférieur à 1e-9 compte pour zéro : sinon l'arrondi des flottants retarderait chaque vague d'un pas entier, 7 s deviendrait 7,05 s) ;
2. quand il atteint zéro ou moins, l'IA prépare **une seule vague** par appel, de `nombre_par_vague` poses au plus ;
3. pour chaque pose, elle tire un personnage au hasard parmi ceux dont le coût est inférieur ou égal à son budget restant, puis retire ce coût du budget ;
4. elle tire une abscisse au hasard entre `x_min` et `x_max` ; l'ordonnée est à `distance_fond` du bord arrière de son camp (y = 180 pour le camp B, y = 420 pour le camp A) ;
5. si elle a proposé au moins une pose, `attente` augmente de `pause` (le retard éventuel est conservé) ;
6. si elle n'a pas pu payer **un seul** personnage, elle ne propose rien et `attente` est ramenée à 0 : elle reste prête et réessaie à chaque pas dès que son énergie le permet, sans accumuler de retard qui déclencherait ensuite des vagues en rafale.

Lorsque l'énergie suffit toujours (cas des profils actuels), le comportement est identique à celui de l'ancienne IA gratuite, tirage aléatoire compris : le test `tests/server/engine/test_ai_reference.py` le garantit sur tous les profils : personnages et abscisses de la trace sont ceux de l'ancienne IA.

## 4. Ce qui ne relève pas de `ai.py`

Les règles communes aux unités et au monde restent dans le moteur (`regles.py`) :

- valider et appliquer les placements (zone, énergie) ;
- créer les soldats et leur attribuer un identifiant ;
- déplacer les soldats et rechercher les cibles ;
- gérer les attaques, les dégâts et les avantages/faiblesses ;
- gérer les tirs des tours ;
- régénérer et dépenser l'énergie ;
- supprimer les unités détruites ;
- déterminer la fin de la partie (victoire, défaite ou égalité).

`Partie._agir()` applique le même comportement de déplacement et d'attaque aux soldats des deux camps : c'est une règle de simulation commune, pas une décision d'IA. De même, `Partie._tirer()` décrit le fonctionnement des tours.

## 5. Répartition des rôles entre les modules

| Module / classe | Rôle |
|---|---|
| `moteur/parametres.py` — `ParametresCamp`, `ParametresIA` | Valeurs de réglage par camp et pour l'IA |
| `moteur/regles.py` — `Regles` | Paramètres d'une partie et profils de difficulté |
| `moteur/regles.py` — `Partie` | État de la partie, validation des poses, orchestration |
| `moteur/regles.py` — `Soldat` et `Tour` | État et comportements élémentaires des unités et des tours |
| `ai.py` — `IntelligenceArtificielle`, `ActionPose` | Décisions d'un camp |
| `commun/camp.py`, `commun/terrain.py` | Les camps et la géométrie du terrain (zones de pose, `y_depuis_le_fond`) |
| `commun/personnages.py` | Caractéristiques de base des six personnages |

Les paramètres de difficulté restent définis dans `Regles` et dans `NIVEAUX`. `ai.py` consulte `ParametresIA` ; il ne redéfinit aucun profil.

Dépendances : `regles.py` importe `ai.py`, et `ai.py` importe `moteur/parametres.py` (et non `regles.py`) pour éviter tout import circulaire.

## 6. Interface

```python
@dataclass(frozen=True)
class ActionPose:
    personnage: str  # nom du personnage
    x: float
    y: float


class IntelligenceArtificielle:
    def __init__(self, params: ParametresIA, camp: Camp, rng=None): ...

    attente: float  # temps restant avant la prochaine vague

    def decider(self, dt, energie, cout_de) -> list[ActionPose]:
        """Poses à tenter pendant ce pas de simulation."""
```

- `params` : le `ParametresIA` de la partie (`regles.ia`).
- `camp` : le camp piloté ; il détermine l'ordonnée de pose.
- `rng` : le générateur aléatoire de la partie (`Partie._rng`, initialisé par `seed`). L'IA n'utilise jamais le module `random` global, ce qui rend une partie rejouable à graine fixe.
- `energie` : énergie courante du camp ; `cout_de(personnage)` : coût d'un personnage pour ce camp. L'IA s'en sert pour ne choisir que des poses payables ; elle ne lit ni ne modifie jamais l'état de la partie.
- `ActionPose` ne contient pas de camp : c'est le moteur qui applique l'action au camp que contrôle cette IA, de sorte qu'une IA ne peut pas agir pour l'autre camp.

Côté moteur, `Partie.avancer()` (un pas, sans argument) fait pour chaque camp piloté par une IA :

```python
actions = ia.decider(DT, self.energie[camp], lambda p: self.cout_personnage(camp, p))
for action in actions:
    self.poser_avec_resultat(camp, action.personnage, action.x, action.y)
```

La partie crée une IA par camp demandé dans `camps_ia` (par défaut `(Camp.B,)`), toutes avec le même `ParametresIA` et le même générateur aléatoire. Elles sont stockées dans `partie.ia`, un dictionnaire `{camp: IntelligenceArtificielle}`.

Lorsque la partie n'est plus `en_cours`, `Partie.avancer()` s'arrête immédiatement et n'appelle plus l'IA. C'est le moteur qui gère cet état terminal, pas l'IA.

## 7. Principes de conception

`ai.py` doit respecter les principes suivants :

1. **Indépendance graphique** : aucune dépendance à Pygame, Tkinter ou au réseau.
2. **Séparation décision/exécution** : l'IA propose des actions ; le moteur les valide et les applique.
3. **Aucun privilège** : mêmes règles que le joueur humain (énergie, zone). L'IA ne contourne jamais `poser_avec_resultat`.
4. **Dépendance aux règles configurées** : les décisions utilisent `ParametresIA` et les coûts fournis par le moteur.
5. **État propre à chaque partie** : la temporisation appartient à l'instance d'IA de cette partie, pas à des variables globales.
6. **Reproductibilité** : le hasard vient uniquement du générateur de la partie.
7. **Comportement testable** : les décisions se testent sans interface graphique, avec un générateur aléatoire déterministe.
8. **Évolution progressive** : toute amélioration stratégique s'ajoute après avoir figé le comportement actuel par un test de référence.

## 8. Tests

| Fichier | Ce qui est vérifié |
|---|---|
| `tests/server/engine/test_ai.py` | Délais, nombre de poses par vague, bornes de position, tirage reproductible, indépendance entre IA ; économie : ne propose que des personnages payables, budget décroissant, reste prête sans énergie, pas de rafale après une longue pénurie |
| `tests/server/engine/test_ai_rules.py` | Intégration avec le moteur : les poses de l'IA créent des soldats dans le bon camp, consomment l'énergie, sont refusées sans énergie, restent dans la zone du camp ; une IA par camp demandé ; l'IA n'est plus sollicitée une fois la partie terminée |
| `tests/server/engine/test_ai_reference.py` | Non-régression : décisions de l'IA à graine fixe (graine 42, 1 200 pas de 20 Hz, sans déplacement ni combat) pour chaque profil de `NIVEAUX`, et régularité exacte des vagues |
| `tests/server/engine/test_fixed_step.py`, `tests/commun/test_temps.py` | Pas fixe : `avancer()` sans durée, 20 pas = 1 s, première vague après `pause` secondes, recharges tenues au pas près ; accumulateur de temps réel |
| `tests/server/engine/test_game_states.py`, `test_entity_ids.py` | Une IA factice vérifie que le moteur gère correctement la fin de partie et les identifiants de soldats |

Une IA de remplacement doit seulement exposer `decider(dt, energie, cout_de)` : les tests de `Partie` s'appuient sur ce contrat.

## 9. Évolutions prévues

- **Contrôleur humain en réseau (étapes suivantes de la migration client/serveur)** : le serveur recevra les poses d'un client et appellera la même méthode `poser_avec_resultat` pour le camp de ce client. L'interface `decider` pourra alors être généralisée en un protocole de contrôleur commun à l'IA et aux joueurs.
- **Énergie de l'IA comme levier de difficulté** : tous les profils donnent aujourd'hui au camp B les valeurs d'énergie par défaut. Faire varier `camp_b.energie_par_seconde` et `camp_b.energie_initiale` permettra de régler la difficulté sans toucher à l'algorithme.
- **Stratégies plus élaborées** : choix du personnage selon les unités adverses, concentration sur une tour, etc. L'IA devra alors recevoir une *vue* en lecture seule de la partie (sans pouvoir la modifier), en plus de l'énergie et des coûts.
