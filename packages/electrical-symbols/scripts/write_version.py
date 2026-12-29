"""Write `_version.py` from `pyproject.toml`'s version and `_rules.py` from `library.toml`.

`tests/test_version.py` fails while they differ. The bundle drops `number_pattern` and
`[rules] required_slots`, so `extend` reads them from `_rules.py` (es-0095).

`just build-electrical-symbols` runs it, then `symdef build` writes `build/` and `bundle.json`.
"""

import json
import tomllib
from pathlib import Path

ROOT = Path(__file__).parent.parent
PYPROJECT = ROOT / "pyproject.toml"
LIBRARY_TOML = ROOT / "library.toml"
VERSION_MODULE = ROOT / "src" / "electrical_symbols" / "_version.py"
RULES_MODULE = ROOT / "src" / "electrical_symbols" / "_rules.py"


def project_version(pyproject_text: str) -> str:
    """Return `[project].version` of a `pyproject.toml`'s text."""
    return str(tomllib.loads(pyproject_text)["project"]["version"])


def version_module(version: str) -> str:
    """Return the text of `_version.py` for `version`."""
    return f'"""The package version, written by scripts/write_version.py. Do not edit."""\n\nLIBRARY_VERSION = "{version}"\n'


def rules_module(library_text: str) -> str:
    """Return the text of `_rules.py`: `library.toml`'s number pattern and required slots."""
    config = tomllib.loads(library_text)
    prefix = "marking."  # a marking slot spells itself through `marking_slot`, its one home
    slots = [
        f"marking_slot({json.dumps(slot.removeprefix(prefix))})" if slot.startswith(prefix) else json.dumps(slot)
        for slot in config["rules"]["required_slots"]
    ]
    return (
        '"""`library.toml`\'s number pattern and required slots, written by scripts/write_version.py. Do not edit."""\n\n'
        "from electrical_symbols.box_ports import marking_slot\n\n"
        f"NUMBER_PATTERN = {json.dumps(config['number_pattern'])}\nREQUIRED_SLOTS = ({', '.join(slots)}{',' * (len(slots) == 1)})\n"
    )


def main() -> None:
    """Write `_version.py` and `_rules.py`."""
    version = project_version(PYPROJECT.read_text(encoding="utf-8"))
    VERSION_MODULE.write_text(version_module(version), encoding="utf-8", newline="\n")
    RULES_MODULE.write_text(rules_module(LIBRARY_TOML.read_text(encoding="utf-8")), encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
