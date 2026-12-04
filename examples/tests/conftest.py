"""Shared "rebuild fresh" fixtures for the export checks.

Each example is a folder under the repo root that holds a `build.py` script (the pump station is
`pump-station/`). A script is loaded by path with `importlib.util`, never imported as a package,
and `fr.build` and the three `fr.write` calls are made here (the script itself only does that under
`if __name__ == "__main__":`). Each `load_build()` call re-execs the script fresh, so a test that
Edits `build.py` and calls the `built` fixture again always sees the edited version.

Everything cross-module is exposed as a fixture, not as a plain import between test files:
this project's `--import-mode=importlib` pytest setting does not put `tests/` on `sys.path`,
so `from some_test_helper import x` between sibling test modules is not reliable, while
fixture injection always is.
"""

import importlib.util
import sys
from collections.abc import Callable
from pathlib import Path
from types import ModuleType

import fransys as fr
import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
PUMP_BUILD = REPO_ROOT / "pump-station" / "build.py"
sys.path.insert(0, str(PUMP_BUILD.parent))  # the script imports its typed parts module


def example_folders(root: Path = REPO_ROOT) -> list[Path]:
    """The folders directly under `root` that hold a `build.py`, sorted."""
    return sorted(p for p in root.iterdir() if p.is_dir() and (p / "build.py").is_file())


def unmatched_out_folders(root: Path) -> set[str]:
    """Names of root folders where exactly one of `out/` and `build.py` is present."""
    with_out = {p.name for p in root.iterdir() if p.is_dir() and (p / "out").is_dir()}
    with_build = {p.name for p in example_folders(root)}
    return with_out ^ with_build


def load_build(script: Path) -> ModuleType:
    """Exec an example's `build.py` fresh, with its own folder first on `sys.path`."""
    spec = importlib.util.spec_from_file_location("example_build", script)
    assert spec is not None and spec.loader is not None
    saved_path = sys.path[:]
    sys.modules.pop("parts_typed", None)  # each example has its own parts_typed.py
    sys.path.insert(0, str(script.parent))
    try:
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
    finally:
        sys.path[:] = saved_path
    return module


def pytest_generate_tests(metafunc: pytest.Metafunc) -> None:
    """Parametrize `example_dir` over every example folder, named by folder."""
    if "example_dir" in metafunc.fixturenames:
        metafunc.parametrize("example_dir", example_folders(), ids=lambda p: p.name)


@pytest.fixture(name="load_build")
def _load_build_fixture() -> Callable[[Path], ModuleType]:
    """The `load_build` function, for tests that exec an example's script."""
    return load_build


@pytest.fixture(name="unmatched_out_folders")
def _unmatched_out_folders_fixture() -> Callable[[Path], set[str]]:
    """The `unmatched_out_folders` function, for tests on a tree of their own."""
    return unmatched_out_folders


def _load_build_module() -> ModuleType:
    """Exec the pump `build.py` fresh and return the loaded module."""
    return load_build(PUMP_BUILD)


def _rebuild(tmp_path: Path) -> tuple[fr.BuildResult, Path, Path]:
    """Load `build.py` fresh, build and write its two folders into `tmp_path`.

    Returns the `BuildResult`, the fresh `out_dir` (the root holding `cabinet/` and
    `all/`), and the fresh `intermediates` dir (written with the `all/` write only).
    """
    module = _load_build_module()
    result = fr.build(module.d, *module.documents)
    out_dir = tmp_path / "out"
    intermediates = tmp_path / "intermediates"
    fr.write(result, out_dir=out_dir / "cabinet", unit="pump-cabinet")
    fr.write(result, out_dir=out_dir / "all", intermediates=intermediates)
    return result, out_dir, intermediates


@pytest.fixture(scope="module")
def built(tmp_path_factory: pytest.TempPathFactory) -> tuple[fr.BuildResult, Path, Path]:
    """One rebuild per test module, shared by every read-only assertion test in it.

    Module-scoped: since `build.py` is re-exec'd fresh on every call to
    `_rebuild`, a whole new `pytest` run (as a can-fail probe uses,
    run manually after an `Edit`-based mutation) always picks up the current file on disk --
    no test in this suite needs its own function-scoped rebuild.
    """
    tmp_path = tmp_path_factory.mktemp("build")
    return _rebuild(tmp_path)
