"""`scripts/regen_goldens.py` regenerates every `golden/` directory and lists exactly the test files that read `--regenerate-golden`.

A missing file would leave its golden stale after `just regen-goldens`; an extra one would
only cost time. Both sets are found by scanning, so a new golden directory or test fails here until it is listed.
"""

import importlib.util
import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("fransys_regen_goldens", ROOT / "scripts" / "regen_goldens.py")
if _spec is None or _spec.loader is None:
    msg = "could not load scripts/regen_goldens.py"
    raise ImportError(msg)
regen_goldens = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = regen_goldens
_spec.loader.exec_module(regen_goldens)


@pytest.mark.parametrize("tests_dir", sorted(regen_goldens.GOLDEN_TESTS))
def test_golden_list_is_the_set_of_files_that_read_the_option(tests_dir: str) -> None:
    readers = {
        path.relative_to(ROOT).as_posix()
        for path in (ROOT / tests_dir).rglob("test_*.py")
        if re.search(r"\bregenerate\b", path.read_text(encoding="utf-8"))
    }
    assert readers, "the scan found no test reading the option"
    listed = regen_goldens.GOLDEN_TESTS[tests_dir]
    assert set(listed) == readers
    assert list(listed) == sorted(listed)


def _unlisted_golden_dirs(root: Path) -> list[str]:
    """Each `golden/` directory under `packages` and `tests` that no RUNS tree is, or contains."""
    found = {path.relative_to(root).as_posix() for base in ("packages", "tests") for path in (root / base).rglob("golden") if path.is_dir()}
    trees = [tree for _, tree in regen_goldens.RUNS.values()]
    return sorted(d for d in found if not any(d == tree or d.startswith(f"{tree}/") for tree in trees))


def test_every_golden_directory_has_a_regeneration_run() -> None:
    assert _unlisted_golden_dirs(ROOT) == []


def test_a_golden_directory_with_no_run_is_found(tmp_path: Path) -> None:
    (tmp_path / "packages" / "fransys-wago" / "tests" / "golden").mkdir(parents=True)
    (tmp_path / "packages" / "fransys-new" / "tests" / "golden").mkdir(parents=True)
    assert _unlisted_golden_dirs(tmp_path) == ["packages/fransys-new/tests/golden"]
