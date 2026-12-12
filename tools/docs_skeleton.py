#!/usr/bin/env python3
"""D2 (feat_docs_skeleton) : déplace la documentation vers l'arborescence anglaise.

Le script ne modifie pas le contenu des documents, sauf les références vers
d'autres documents (liens relatifs et chemins cités), pour qu'elles suivent les
déplacements.

Usage (depuis n'importe où dans le dépôt) :

    python tools/docs_skeleton.py            # simulation : n'écrit rien
    python tools/docs_skeleton.py --apply    # déplace avec `git mv` et corrige les références

Le script ne fait pas de commit. Il écrit `docs/development/docs_moves.tsv`
(ancien chemin, nouveau chemin) pour la redirection prévue en D8.

Les fins de ligne (LF ou CRLF) de chaque fichier sont conservées.
"""

from __future__ import annotations

import argparse
import posixpath
import re
import subprocess
import sys
from pathlib import Path

# Chemins relatifs à docs/. Seuls les fichiers qui ont une destination définitive
# sont listés ; les autres (cheat_mode, note_ui, resource_suivi) ne bougent pas.
MOVES: dict[str, str] = {
    "architecture/architecture_client_serveur.md": "architecture/client_server.md",
    "architecture/architecture_jeu.md": "architecture/overview.md",
    "architecture/architecture_moteur.md": "architecture/engine.md",
    "client/affichage_jeu.md": "client/display.md",
    "client/tkinter.md": "archive/tkinter.md",
    "evolutions/deploiement_android.md": "evolution/android_deployment.md",
    "evolutions/evolution_serveurs.md": "evolution/server_evolution.md",
    "evolutions/orga_docs.md": "development/docs_organization.md",
    "moteur_jeu/niveaux.md": "engine/levels.md",
    "moteur_jeu/personnages.md": "engine/characters.md",
    "moteur_jeu/regles.md": "engine/rules.md",
    "moteur_jeu/role_ai.md": "engine/ai.md",
    "protocole/decisions_protocole_v1.0.md": "archive/protocol_decisions_v1.0.md",
    "protocole/protocole_communication.md": "protocol/specification.md",
    "protocole/protocole_reseau.md": "protocol/implementation.md",
    "protocole/threads_asyncio_websocket.md": "protocol/websocket_asyncio.md",
    "resources/resource_architecture.md": "resources/architecture.md",
    "resources/etape2.md": "archive/resources_step2.md",
    "serveur/architecture_serveur.md": "server/architecture.md",
    "serveur/boucle_simulation.md": "server/simulation_loop.md",
    "serveur/decisions_server_v2.0.md": "protocol/decisions.md",
    "serveur/gestionnaire_parties.md": "server/game_manager.md",
    "serveur/gestionnaire_salons.md": "server/lobby_manager.md",
    # Provisoires : gardent leur nom français jusqu'à leur étape (D3, D4).
    "serveur/mise_en_place_serveur.md": "server/mise_en_place_serveur.md",
    "todo/todo.md": "development/todo.md",
    "tests/tests_unitaires.md": "tests/engine_tests.md",
    "tests/vision_globale_tests.md": "tests/strategy.md",
}

# Documents dont les références ne doivent pas être réécrites :
# - l'audit décrit justement les anciens chemins ;
# - orga_docs décrit l'ancienne structure cible (remplacé en D7).
NO_REWRITE = {
    "docs/development/docs_migration.md",
    "docs/evolutions/orga_docs.md",
}

TEXT_SUFFIXES = {".md", ".py", ".toml", ".yaml", ".yml", ".txt", ".cfg", ".ini"}
MOVES_FILE = "docs/development/docs_moves.tsv"

# Chemin se terminant par .md, sans être le milieu d'un autre mot ou d'une URL.
TOKEN = re.compile(r"(?<![\w/.:~-])((?:\.{1,2}/)*(?:[\w.-]+/)*[\w.-]+\.md)(?!\w)")
LINK_TARGET = re.compile(r"\]\(([^)\s#]+)(?:#[^)]*)?\)")
OLD_DIRS = re.compile(r"\b(moteur_jeu|serveur|protocole|todo|evolutions)/")


def git(root: Path, *args: str) -> str:
    result = subprocess.run(
        ["git", *args], cwd=root, capture_output=True, text=True, encoding="utf-8"
    )
    if result.returncode != 0:
        sys.exit(f"Erreur git {' '.join(args)} :\n{result.stderr.strip()}")
    return result.stdout


def read(path: Path) -> str | None:
    try:
        return path.read_bytes().decode("utf-8")
    except UnicodeDecodeError:
        return None


class Rewriter:
    def __init__(self, old_docs: set[str], moves: dict[str, str]) -> None:
        self.old_docs = old_docs
        self.moves = moves
        by_name: dict[str, list[str]] = {}
        for path in old_docs:
            by_name.setdefault(posixpath.basename(path), []).append(path)
        self.unique_name = {n: p[0] for n, p in by_name.items() if len(p) == 1}

    def new_path(self, old: str) -> str:
        return self.moves.get(old, old)

    def rewrite(self, text: str, old_file: str, new_file: str, is_markdown: bool) -> tuple[str, int]:
        count = 0

        def replace(match: re.Match[str]) -> str:
            nonlocal count
            token = match.group(1)
            start = match.start(1)
            is_link = text[max(0, start - 2) : start] == "]("
            target, style = self.resolve(token, old_file, is_link, is_markdown)
            if target is None:
                return token
            new_target = self.new_path(target)
            if style == "repo":
                new_token = new_target
            elif style == "docs":
                new_token = new_target.removeprefix("docs/")
            else:
                new_token = posixpath.relpath(new_target, posixpath.dirname(new_file))
                if token.startswith("./") and not new_token.startswith("."):
                    new_token = "./" + new_token
            if new_token != token:
                count += 1
            return new_token

        return TOKEN.sub(replace, text), count

    def resolve(
        self, token: str, old_file: str, is_link: bool, is_markdown: bool
    ) -> tuple[str | None, str]:
        """Renvoie (ancien chemin visé, style de la référence)."""
        here = posixpath.dirname(old_file)
        relative = posixpath.normpath(posixpath.join(here, token))
        if token.startswith("docs/"):
            return (token, "repo") if token in self.old_docs else (None, "")
        if is_markdown:
            if token.startswith(("./", "../")):
                return (relative, "relative") if relative in self.old_docs else (None, "")
            if "/" in token:
                if "docs/" + token in self.old_docs:
                    return "docs/" + token, "docs"
                return (relative, "relative") if relative in self.old_docs else (None, "")
            if relative in self.old_docs:
                return relative, "relative"
        elif "/" in token:
            return None, ""
        if not is_link and token in self.unique_name:
            return self.unique_name[token], "docs"
        return None, ""


def broken_links(files: dict[str, str]) -> set[tuple[str, str]]:
    """Liens Markdown relatifs dont la cible n'existe pas dans `files`."""
    existing = set(files)
    broken = set()
    for path, text in files.items():
        if not path.endswith(".md"):
            continue
        for m in LINK_TARGET.finditer(text):
            target = m.group(1)
            if re.match(r"^[a-z][a-z0-9+.-]*:", target):
                continue
            resolved = posixpath.normpath(posixpath.join(posixpath.dirname(path), target))
            if resolved not in existing and not any(f.startswith(resolved + "/") for f in existing):
                broken.add((path, target))
    return broken


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--apply", action="store_true", help="exécute les déplacements")
    parser.add_argument("--force", action="store_true", help="ignore le contrôle d'arbre git propre")
    args = parser.parse_args()

    root = Path(git(Path.cwd(), "rev-parse", "--show-toplevel").strip())
    tracked = [p for p in git(root, "ls-files").splitlines() if p]

    if args.apply and not args.force and git(root, "status", "--porcelain").strip():
        sys.exit("L'arbre git n'est pas propre : commit ou stash d'abord (ou --force).")

    # Le script contient les anciens chemins : il ne doit jamais se réécrire lui-même.
    try:
        NO_REWRITE.add(Path(__file__).resolve().relative_to(root.resolve()).as_posix())
    except ValueError:
        pass

    old_docs = {p for p in tracked if p.startswith("docs/") and p.endswith(".md")}
    moves = {f"docs/{o}": f"docs/{n}" for o, n in MOVES.items()}

    missing = [o for o in moves if o not in old_docs]
    if missing:
        sys.exit("Fichiers à déplacer introuvables (non suivis par git ?) :\n  " + "\n  ".join(missing))
    clashes = [n for n in moves.values() if n in tracked and n not in moves]
    if clashes:
        sys.exit("Destinations déjà occupées :\n  " + "\n  ".join(clashes))

    contents: dict[str, str] = {}
    for path in tracked:
        if Path(path).suffix in TEXT_SUFFIXES:
            text = read(root / path)
            if text is not None:
                contents[path] = text

    before = broken_links(contents)

    rewriter = Rewriter(old_docs, moves)
    new_contents: dict[str, str] = {}
    changed: dict[str, int] = {}
    for path, text in contents.items():
        new_path = rewriter.new_path(path)
        if path in NO_REWRITE:
            new_contents[new_path] = text
            continue
        new_text, count = rewriter.rewrite(text, path, new_path, path.endswith(".md"))
        new_contents[new_path] = new_text
        if count:
            changed[path] = count

    print(f"{len(moves)} fichiers à déplacer, {sum(changed.values())} références corrigées dans {len(changed)} fichiers.\n")
    for old, new in moves.items():
        print(f"  {old.removeprefix('docs/'):52} -> {new.removeprefix('docs/')}")
    print("\nRéférences corrigées par fichier :")
    for path, count in sorted(changed.items()):
        print(f"  {count:3} {path}")

    if not args.apply:
        print("\nSimulation uniquement. Relance avec --apply pour exécuter.")
        return 0

    for old, new in moves.items():
        (root / new).parent.mkdir(parents=True, exist_ok=True)
        git(root, "mv", old, new)

    for old in moves:
        directory = (root / old).parent
        while directory != root and directory.is_dir() and not any(directory.iterdir()):
            directory.rmdir()
            directory = directory.parent

    for path, text in new_contents.items():
        file = root / path
        if file.exists() and read(file) != text:
            file.write_bytes(text.encode("utf-8"))

    tsv = root / MOVES_FILE
    tsv.parent.mkdir(parents=True, exist_ok=True)
    lines = [f"{o.removeprefix('docs/')}\t{n.removeprefix('docs/')}" for o, n in moves.items()]
    tsv.write_bytes(("ancien\tnouveau\n" + "\n".join(lines) + "\n").encode("utf-8"))
    git(root, "add", MOVES_FILE)
    git(root, "add", "-u")

    after_files = {p: t for p, t in new_contents.items()}
    after_files[MOVES_FILE] = ""
    after = broken_links(after_files)
    new_broken = sorted(after - {(moves.get(p, p), t) for p, t in before})
    print(f"\nLiens Markdown cassés : {len(before)} avant, {len(after)} après.")
    for path, target in new_broken:
        print(f"  NOUVEAU CASSÉ : {path} -> {target}")
    for path, target in sorted(after - set(new_broken)):
        print(f"  déjà cassé    : {path} -> {target}")

    print("\nAnciens noms de dossiers encore cités (à relire à la main) :")
    leftovers = 0
    for path, text in new_contents.items():
        if not path.startswith("docs/") or not path.endswith(".md") or path in NO_REWRITE:
            continue
        if path in {"docs/development/docs_migration.md", "docs/development/docs_organization.md"}:
            continue
        for number, line in enumerate(text.splitlines(), 1):
            if OLD_DIRS.search(line) and ".md" in line:
                print(f"  {path}:{number}: {line.strip()[:110]}")
                leftovers += 1
    if not leftovers:
        print("  aucun")

    print("\nFait. Vérifie avec `git status`, puis commit.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
