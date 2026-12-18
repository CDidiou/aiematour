"""Règles de dépendance entre les paquets de ``aiematour`` (roadmap, étape 0).

Les imports sont lus dans l'arbre syntaxique des sources : le test ne charge
aucun module et ne dépend ni de Pygame ni du réseau.

Cible d'architecture (``architecture/client_server.md``) : le client ne connaît
ni le moteur ni le gestionnaire de parties ; il parle à une interface de partie
(étape 1, ``PartieClient``). Les écarts actuels sont listés dans
``EXCEPTIONS_CLIENT``. La liste ne doit que rétrécir :

- un nouvel import interdit fait échouer ``test_le_client_n_ajoute_aucune_dependance_interdite`` ;
- une exception devenue inutile fait échouer ``test_les_exceptions_du_client_sont_toutes_utiles``,
  pour qu'on la supprime dès que le code est corrigé.
"""

import ast
from pathlib import Path

RACINE = Path(__file__).resolve().parents[2] / "src" / "aiematour"

# Écarts connus : (fichier du client, module importé). Ils sont tous voulus ou
# suivis : l'adaptateur local du solo, la sélection des règles et l'aiguillage
# de l'exécutable gelé.
EXCEPTIONS_CLIENT: frozenset[tuple[str, str]] = frozenset(
    {
        # Choix du niveau de difficulté : à exposer par la configuration/commun.
        ("client/__main__.py", "aiematour.server.moteur.rules"),
        # Aiguillage de l'exécutable gelé (``--aiematour-serveur``). À supprimer
        # si le packaging livre un exécutable serveur distinct.
        ("client/__main__.py", "aiematour.server.cli"),
        # Adaptateur local de ``PartieClient`` : seul chemin voulu vers le
        # gestionnaire de parties et le sérialiseur (solo). Les contrôles et le
        # rendu ne parlent qu'à ``PartieClient`` et ``VueJeu``.
        ("client/partie_locale.py", "aiematour.server.game_manager"),
        ("client/partie_locale.py", "aiematour.server.moteur.rules"),
        ("client/partie_locale.py", "aiematour.server.serializer"),
        # Sélection du profil de règles du solo (``selectionner_regles``) : à
        # exposer par la configuration/commun, comme pour ``__main__``.
        ("client/game.py", "aiematour.server.moteur.rules"),
    }
)

# Paquets neutres : ils ne dépendent ni du serveur ni du client.
PAQUETS_NEUTRES = ("commun", "config", "resources")

# Le moteur n'importe, côté serveur, que lui-même et l'IA (qui décide des
# poses sans toucher au transport).
PARTIES_DU_MOTEUR = ("server.moteur", "server.ai")

# Bibliothèques que le moteur (``server/moteur``) ne doit jamais importer.
BIBLIOTHEQUES_INTERDITES_AU_MOTEUR = ("pygame", "tkinter", "websockets")


def _modules_importes(fichier: Path) -> set[tuple[int, str]]:
    """Modules importés par ``fichier`` (y compris dans les fonctions), avec la ligne."""
    arbre = ast.parse(fichier.read_text(encoding="utf-8"), filename=str(fichier))
    trouves: set[tuple[int, str]] = set()
    for noeud in ast.walk(arbre):
        if isinstance(noeud, ast.Import):
            trouves.update((noeud.lineno, alias.name) for alias in noeud.names)
        elif isinstance(noeud, ast.ImportFrom):
            assert noeud.level == 0, (
                f"{fichier}:{noeud.lineno} : import relatif ; utiliser un import absolu"
            )
            if noeud.module:
                trouves.add((noeud.lineno, noeud.module))
    return trouves


def _imports_par_fichier(paquet: str) -> dict[str, set[tuple[int, str]]]:
    return {
        # as_posix : les exceptions s'écrivent avec « / », aussi sous Windows.
        # str(f.relative_to(RACINE)): _modules_importes(f)
        f.relative_to(RACINE).as_posix(): _modules_importes(f)
        for f in sorted((RACINE / paquet).rglob("*.py"))
    }


def _depend_de(module: str, paquet: str) -> bool:
    prefixe = f"aiematour.{paquet}"
    return module == prefixe or module.startswith(prefixe + ".")


def _violations(source: str, interdits: tuple[str, ...]) -> set[tuple[str, str]]:
    return {
        (fichier, module)
        for fichier, imports in _imports_par_fichier(source).items()
        for _, module in imports
        if any(_depend_de(module, interdit) for interdit in interdits)
    }


# ----------------------------------------------------------------------
# Client
# ----------------------------------------------------------------------


def test_le_client_n_ajoute_aucune_dependance_interdite() -> None:
    nouvelles = _violations("client", ("server",)) - EXCEPTIONS_CLIENT

    assert not nouvelles, (
        "Le client ne doit pas importer aiematour.server (moteur, gestionnaire de parties, "
        f"serveur) : passer par l'interface de partie. Imports interdits : {sorted(nouvelles)}"
    )


def test_les_exceptions_du_client_sont_toutes_utiles() -> None:
    inutiles = EXCEPTIONS_CLIENT - _violations("client", ("server",))

    assert not inutiles, (
        f"Ces exceptions ne correspondent plus à aucun import : les retirer de EXCEPTIONS_CLIENT. {sorted(inutiles)}"
    )


# ----------------------------------------------------------------------
# Autres frontières
# ----------------------------------------------------------------------


def test_le_serveur_ne_depend_pas_du_client() -> None:
    assert _violations("server", ("client",)) == set()


def test_les_paquets_neutres_ne_dependent_ni_du_serveur_ni_du_client() -> None:
    violations = {
        (paquet, *v)
        for paquet in PAQUETS_NEUTRES
        for v in _violations(paquet, ("server", "client"))
    }

    assert violations == set()


def test_le_moteur_est_independant_du_transport_et_de_l_interface() -> None:
    interdits = {
        (fichier, module)
        for fichier, imports in _imports_par_fichier("server/moteur").items()
        for _, module in imports
        if module.split(".")[0] in BIBLIOTHEQUES_INTERDITES_AU_MOTEUR
        or (
            _depend_de(module, "server")
            and not any(_depend_de(module, ok) for ok in PARTIES_DU_MOTEUR)
        )
        or _depend_de(module, "client")
    }

    assert interdits == set()


def test_le_scanneur_voit_bien_les_imports_dans_les_fonctions(tmp_path: Path) -> None:
    """Garde-fou du test lui-même : un import tardif ne doit pas lui échapper."""
    source = tmp_path / "exemple.py"
    source.write_text(
        "import os\n\n\ndef f():\n    from aiematour.server.game_manager import GestionnaireParties\n",
        encoding="utf-8",
    )

    assert (5, "aiematour.server.game_manager") in _modules_importes(source)


# Le chemin réseau et tout ce que le client partage avec lui : critère de sortie
# de l'étape 1 (« les contrôles et le rendu réseau ne dépendent pas de
# ``GestionnaireParties``, ``SessionPartie`` ou ``Partie`` »).
CHEMIN_RESEAU = (
    "client/controls.py",
    "client/display.py",
    "client/liaison.py",
    "client/partie_client.py",
    "client/partie_reseau.py",
    "client/tampon.py",
    "client/vue.py",
)


def test_le_chemin_reseau_n_importe_rien_du_serveur() -> None:
    fautifs = {
        (fichier, module)
        for fichier, module in _violations("client", ("server",))
        if fichier in CHEMIN_RESEAU
    }

    assert not fautifs, (
        f"Le chemin réseau ne doit rien importer de server : {sorted(fautifs)}"
    )


def test_la_partie_reseau_ne_depend_pas_de_pygame() -> None:
    """Liaison, adaptateur et tampon se testent sans fenêtre ni pilote vidéo."""
    sans_pygame = {"client/liaison.py", "client/partie_reseau.py", "client/tampon.py"}
    fautifs = {
        (fichier, module)
        for fichier, imports in _imports_par_fichier("client").items()
        if fichier in sans_pygame
        for _, module in imports
        if module == "pygame" or module.startswith("pygame.")
    }

    assert not fautifs, f"Importe pygame : {sorted(fautifs)}"
