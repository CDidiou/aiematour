# Intelligence artificielle

- **Statut :** Référence
- **Domaine :** Moteur
- **Dernière vérification :** 2026-12-17 (lecture du code ; tests non exécutés)
- **Documents associés :** [`rules.md`](rules.md), [`levels.md`](levels.md)

## 1. Responsabilité

`ai.py` implémente le contrôleur qui propose les renforts d'un camp piloté par l'ordinateur. Il décide **quand**, **quoi** et **où** poser ; il ne simule pas les unités et ne modifie pas directement la partie.

L'IA n'a aucun privilège : chaque proposition est soumise par `Partie` à la même validation métier que le placement d'un joueur humain. Elle ne peut donc ni créer directement un soldat, ni contourner la zone de pose ou le coût en énergie.

Cette séparation permet d'utiliser le même moteur avec un humain, une IA ou deux IA, sans changer les règles de simulation.

## 2. Déroulement d'une décision

Le moteur appelle `decider()` à chaque pas fixe de simulation (20 Hz), avec :

- `dt` : durée du pas (`DT = 0,05 s`) ;
- `energie` : énergie courante du camp piloté ;
- `cout_de(personnage)` : fonction donnant le coût de ce personnage pour ce camp.

À chaque appel :

1. L'IA décrémente son délai `attente` de `dt`. Un reste inférieur ou égal à la tolérance `1e-9` est considéré comme nul afin d'éviter un retard d'un pas dû aux arrondis flottants.
2. Si le délai reste positif, elle ne propose aucune action.
3. À échéance, elle prépare au plus une vague, contenant jusqu'à `nombre_par_vague` poses.
4. Pour chaque pose, elle choisit au hasard parmi les personnages dont le coût tient dans le budget restant, puis déduit ce coût de son budget local.
5. Elle tire une abscisse entre `x_min` et `x_max`. L'ordonnée est calculée à partir de `distance_fond` et du bord arrière du camp.
6. Si au moins une pose est proposée, elle ajoute `pause` à `attente` : le retard éventuel est conservé.
7. Si aucun personnage n'est payable, elle remet `attente` à zéro. Elle reste ainsi prête à réessayer à chaque pas, sans accumuler de retard susceptible de provoquer des vagues en rafale.

Une vague est donc une tentative, pas une garantie de déploiement. L'énergie disponible peut limiter son nombre de poses.

## 3. Contrat Python

```python
@dataclass(frozen=True)
class ActionPose:
    personnage: str
    x: float
    y: float


class IntelligenceArtificielle:
    def __init__(self, params: ParametresIA, camp: Camp, rng=None): ...

    attente: float

    def decider(
        self, dt: float, energie: float, cout_de: Callable
    ) -> list[ActionPose]: ...
```

`ActionPose` décrit une intention et ne contient pas le camp : `Partie` connaît le camp associé à cette instance d'IA et applique les actions pour celui-ci.

Le générateur `rng` est injectable. Dans une partie, `Partie` transmet le générateur propre à cette partie, initialisé avec sa graine. Les décisions de l'IA sont alors reproductibles à graine et déroulement identiques. Hors de ce contexte, le constructeur peut utiliser le générateur standard par défaut.

L'IA ne lit ni ne modifie l'état de la partie. Elle reçoit uniquement l'énergie et la fonction de coût nécessaires à ses choix.

## 4. Intégration dans le moteur

`Partie` crée une instance d'IA pour chaque camp présent dans `camps_ia` (par défaut, le camp B). Toutes utilisent les paramètres `regles.ia` et le générateur aléatoire de la partie.

À chaque pas, le moteur :

1. appelle `decider()` ;
2. transmet chaque `ActionPose` à `poser_avec_resultat()` pour le camp concerné ;
3. journalise un éventuel refus.

La validation commune reste l'autorité : elle vérifie l'état de la partie, le personnage, la zone et l'énergie. Lorsque la partie est terminée, `Partie.avancer()` s'arrête et ne sollicite plus l'IA.

## 5. Répartition des responsabilités

| Élément | Responsabilité |
|---|---|
| `server/ai.py` | Décisions et temporisation des vagues |
| `server/moteur/rules.py` — `Partie` | État, validation, création des unités et simulation |
| `server/moteur/rules.py` — `Soldat`, `Tour` | État et comportements des entités |
| `server/moteur/parameters.py` | `ParametresCamp` et `ParametresIA` |
| `commun/characters.py` | Caractéristiques et relations entre personnages |
| `commun/terrain.py` | Géométrie, zones de pose et calcul de position depuis le fond |

`ai.py` dépend de `ParametresIA`, mais pas de `Partie` ni de `rules.py`, ce qui évite une dépendance circulaire. Il ne dépend ni de l'interface graphique ni du transport réseau.

## 6. Invariants de conception

- L'IA propose ; le moteur valide et exécute.
- Les règles de placement et les coûts sont identiques à ceux d'un joueur humain.
- L'état de temporisation appartient à l'instance d'IA de la partie, jamais à une variable globale.
- Le hasard est injectable ; le moteur fournit le générateur de la partie.
- Une seule vague au maximum est traitée par appel à `decider()`.
- Les décisions doivent pouvoir être testées sans interface graphique.

## 7. Tests de référence

| Test | Vérifications principales |
|---|---|
| `tests/server/engine/test_ai.py` | Délais, taille des vagues, positions, reproductibilité, budget, absence de rafales après une pénurie |
| `tests/server/engine/test_ai_rules.py` | Intégration avec les placements, énergie, zones, camps pilotés et fin de partie |
| `tests/server/engine/test_ai_reference.py` | Trace de décisions à graine fixe sur les profils de `NIVEAUX` |
| `tests/server/engine/test_fixed_step.py` | Pas fixe et échéances exprimées en temps de simulation |
| `tests/server/engine/test_game_states.py` | Arrêt des décisions lorsque la partie est terminée |

Une évolution de l'algorithme doit préserver ou mettre à jour explicitement les tests de référence. Une IA de remplacement doit respecter le contrat `decider(dt, energie, cout_de)` attendu par `Partie`.

## 8. Évolutions possibles

- Généraliser le contrat de contrôleur si le serveur doit traiter de manière uniforme les commandes humaines et les décisions de l'IA.
- Faire de l'énergie du camp piloté un levier de difficulté supplémentaire.
- Enrichir les stratégies à partir d'une représentation de la partie en lecture seule. Cette représentation ne devra donner à l'IA aucun moyen de modifier directement la simulation.

Ces pistes ne font pas partie du comportement actuel.
