"""`out/` freshness check: each example's committed exports equal a fresh build, byte for byte.

One test per example folder (`example_dir`, parametrized in conftest.py over `example_folders()`).
The folder is copied to a temp directory and its `build.py` runs `main([])` there; the build
writes `out/` beside the script, so the copy keeps the committed `out/` untouched. A second
test checks that every folder holding an `out/` also holds a `build.py`, and the reverse.

Its own module, not folded into another test file: it runs the full build (slow-ish), which
`test_smoke.py` and the other test modules don't need. The can-fail proof for this test
(flip a byte in a committed export, confirm this test fails, revert) is a manual
verification done once with `Edit`, not a permanent test.
"""

import shutil
from collections.abc import Callable
from pathlib import Path
from types import ModuleType

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent


def test_committed_out_dir_matches_a_fresh_build(
    example_dir: Path,
    load_build: Callable[[Path], ModuleType],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.chdir(tmp_path)
    shutil.copytree(REPO_ROOT / "assets", tmp_path / "assets")
    copy = tmp_path / example_dir.name
    shutil.copytree(example_dir, copy, ignore=shutil.ignore_patterns("out", ".fransys"))
    load_build(copy / "build.py").main([])
    committed_out_dir = example_dir / "out"
    fresh_out_dir = copy / "out"

    committed_files = {
        p.relative_to(committed_out_dir) for p in committed_out_dir.rglob("*") if p.is_file()
    }
    fresh_files = {p.relative_to(fresh_out_dir) for p in fresh_out_dir.rglob("*") if p.is_file()}
    assert committed_files, "expected out/ to hold at least one committed file"
    assert fresh_files, "expected the fresh build to write at least one file"
    assert committed_files == fresh_files, (
        f"file sets differ; only in committed: {committed_files - fresh_files}; "
        f"only in fresh build: {fresh_files - committed_files}"
    )

    for rel_path in sorted(committed_files):
        committed_bytes = (committed_out_dir / rel_path).read_bytes()
        fresh_bytes = (fresh_out_dir / rel_path).read_bytes()
        assert committed_bytes == fresh_bytes, f"{rel_path} differs from a fresh build"


def test_every_committed_out_has_a_build_script(
    unmatched_out_folders: Callable[[Path], set[str]],
) -> None:
    unmatched = unmatched_out_folders(REPO_ROOT)
    assert not unmatched, (
        f"folders that hold an out/ xor a build.py (one of the two is missing): {sorted(unmatched)}"
    )


def test_unmatched_out_folders_reports_only_the_orphan_out(
    tmp_path: Path, unmatched_out_folders: Callable[[Path], set[str]]
) -> None:
    (tmp_path / "matched" / "out").mkdir(parents=True)
    (tmp_path / "matched" / "build.py").write_text("", encoding="utf-8")
    (tmp_path / "orphan" / "out").mkdir(parents=True)
    assert unmatched_out_folders(tmp_path) == {"orphan"}
