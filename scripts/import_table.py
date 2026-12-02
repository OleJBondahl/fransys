"""The import table of CLAUDE.md invariant 2, read from `[tool.importlinter]` in the root `pyproject.toml` (its one home, decision 0658).

Each `table-<package>` contract forbids the first-party packages that package may not import; what it does not forbid it may import.
"""

import tomllib
lazy from pathlib import Path

TABLE_PREFIX = "table-"


def allowed_table(root: Path) -> dict[str, frozenset[str]]:
    """Package import name -> the other first-party packages it may import."""
    contracts = tomllib.loads((root / "pyproject.toml").read_text(encoding="utf-8"))["tool"]["importlinter"]["contracts"]
    forbidden = {c["id"].removeprefix(TABLE_PREFIX): set(c["forbidden_modules"]) for c in contracts if c["id"].startswith(TABLE_PREFIX)}
    return {package: frozenset(forbidden.keys() - banned - {package}) for package, banned in forbidden.items()}
