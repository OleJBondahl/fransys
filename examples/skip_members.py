"""Print the ruff arguments that skip the root workspace members under examples/.

In the Fransys root workspace `examples/` also holds members (demo-parts, demo-skid) that the root
settings own. They are read from `../pyproject.toml`; standalone, that file is absent and nothing
is skipped (owner ruling R4552).
"""

import tomllib
from pathlib import Path

PREFIX = "examples/"


def skip_members(root_pyproject: Path) -> set[str]:
    """The folder names under examples/ that the root workspace lists as members."""
    if not root_pyproject.is_file():
        return set()
    members = tomllib.loads(root_pyproject.read_text())["tool"]["uv"]["workspace"]["members"]
    return {m.removeprefix(PREFIX) for m in members if m.startswith(PREFIX)}


if __name__ == "__main__":
    here = Path(__file__).resolve().parent
    names = sorted(skip_members(here.parent / "pyproject.toml"))
    print(" ".join(f"--extend-exclude={n}" for n in names))
