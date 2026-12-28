"""La version annoncée vient de pyproject.toml."""

import tomllib
from pathlib import Path

from aiematour.version import VERSION_SERVEUR


def test_la_version_du_serveur_est_celle_de_pyproject():
    pyproject = Path(__file__).parents[3] / "pyproject.toml"
    projet = tomllib.loads(pyproject.read_text(encoding="utf-8"))["project"]
    assert VERSION_SERVEUR == projet["version"]
