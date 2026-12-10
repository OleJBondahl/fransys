"""Shared synthetic fixtures. Built only from examples/demo-parts.

Each fixture authors through `fransys_author`, then merges, freezes, numbers, allocates
PLC and lays out through `fr.build(...)`: the facade's acceptance, the
proof that `build` is the real pipeline. Root tests may import every workspace package.
"""

import importlib
import os
import sys
from pathlib import Path
from typing import TYPE_CHECKING, Any

import fransys as fr
import fransys_parts
import pytest
from fransys_author.design import Design
from hypothesis import settings

# Decision 0020: the one hypothesis profile for every test dir: derandomized, no deadline, bounded examples (R2609 J1).
settings.register_profile("fransys", deadline=None, derandomize=True, max_examples=25)
settings.load_profile("fransys")

_ROOT = Path(__file__).resolve().parent
if str(_ROOT) not in sys.path:
    # `--import-mode=importlib` (root pyproject.toml) never puts the rootdir on `sys.path`,
    # and `demo_designs` is a plain script module, not an installed package (unlike
    # `fransys_parts` and friends above), so it needs this the way
    # `tests/test_reauthoring.py` needs it for `layout_cabinet`.
    sys.path.insert(0, str(_ROOT))

_TESTS = str(_ROOT / "tests")  # the tests import their sibling test modules by name
if _TESTS not in sys.path:
    sys.path.insert(0, _TESTS)

# The full repo's own helper folders (the maintainers' tools); the export has no such file and adds nothing (R1348).
_INTERNAL_LIST = _ROOT / "internal" / "search-paths.txt"
for _line in _INTERNAL_LIST.read_text("utf-8").split() if _INTERNAL_LIST.is_file() else ():
    if str(_ROOT / _line) not in sys.path:
        sys.path.insert(0, str(_ROOT / _line))

from _expected_codes import REFUSED  # noqa: E402
from _export_signature import SKIP_REASON, is_export  # noqa: E402
from _factory import built  # noqa: E402
from _factory_store import pytest_configure, pytest_unconfigure  # noqa: E402, F401 - the factory's run directory is made and deleted by these hooks
from _model_build_cover import cabinet_document  # noqa: E402
from demo_designs import cabinet_design  # noqa: E402

if TYPE_CHECKING:
    from collections.abc import Generator

    from fransys.pipeline import BuildResult
    from placement_corpus.run import Observed

    from fransys_model.kernel import Model

REFUSED_CODES = frozenset({"MATES_DISABLED", "SCREEN_DISABLED"})
_refuse: Any = importlib.import_module("fransys_model.checks.mates_disabled")
_refuse_one = _refuse._refuse


def _recording_refuse(subject: object, what: str) -> object:
    found = _refuse_one(subject, what)
    REFUSED.append(found)
    return found


_refuse._refuse = _recording_refuse  # the guard below sees every MATES_DISABLED the check raises
_screens_one = _refuse._connected_screens


def _recording_screens(model: object) -> list[Any]:
    found = _screens_one(model)
    REFUSED.extend(found)
    return found


_refuse._connected_screens = _recording_screens  # and every SCREEN_DISABLED (R1799)


def pytest_addoption(parser: pytest.Parser) -> None:
    """`--regenerate-golden` rewrites the golden files a test reads from the current output (`just regen-goldens`, R4230)."""
    parser.addoption("--regenerate-golden", action="store_true", default=False, help="rewrite the golden files instead of comparing to them")


def pytest_sessionstart(session: pytest.Session) -> None:
    """Refuse `--regenerate-golden` under pytest-xdist: parallel workers would overwrite the golden files concurrently."""
    if session.config.getoption("--regenerate-golden") and session.config.getoption("numprocesses", None):
        message = "--regenerate-golden must be run single-process (no -n): parallel workers would overwrite the golden files concurrently."
        raise pytest.UsageError(message)


@pytest.fixture
def regenerate(request: pytest.FixtureRequest) -> bool:
    """True under `--regenerate-golden`: the golden is rewritten instead of compared."""
    return bool(request.config.getoption("--regenerate-golden"))


@pytest.hookimpl(tryfirst=True, wrapper=True)
def pytest_runtest_setup() -> Generator[None, object, object]:
    """Start each test with no refused build; module fixtures build inside this phase."""
    REFUSED.clear()
    return (yield)


@pytest.hookimpl(wrapper=True)
def pytest_runtest_call(item: pytest.Item) -> Generator[None, object, object]:
    """A test that built a mate, a harness, a board or a connected screen must assert the refusal with `expect_codes` (model-0405)."""
    from _build_gate import reached  # noqa: PLC0415 - a top import would load the plugin before pytest registers it for assert rewriting

    REFUSED.extend(f for r in reached(item) for f in r.findings if f.code in REFUSED_CODES)  # a memo hit or a module fixture ran no check here
    result = yield
    if REFUSED:
        pytest.fail(
            "this test built a refused thing (mate, harness, board, screen) and ignored its finding: assert it with expect_codes or build without it",
            pytrace=False,
        )
    return result


DEMO_PARTS = _ROOT / "examples" / "demo-parts"


@pytest.fixture
def corpus_build(request: pytest.FixtureRequest) -> Observed:
    """The corpus build named by the indirect param, through the factory door; its cost lands in setup, outside the timed body (R4990)."""
    from placement_corpus.run import observed  # noqa: PLC0415 - the export has no internal/ folder

    return observed(request.param)


@pytest.fixture
def demo_cabinet_result() -> BuildResult:
    """A small cabinet: supply, one relay circuit, a terminal strip, one field cable, built once per key by the factory.

    The `SYSTEM` document (no subject) satisfies PS1's "layout runs only on a model with a document" gate (MODEL-BUILD,
    decision 0037); it changes no layout record and no export byte. Every pass's `Finding`s are just not asserted on here.
    """
    parts = fransys_parts.load("demo_parts")
    return built(parts, cabinet_design(parts).draft(), cabinet_document(Design(parts).location("C1", "Demo cabinet")))


@pytest.fixture
def demo_cabinet(demo_cabinet_result: BuildResult) -> Model:
    """`demo_cabinet_result`'s model."""
    return demo_cabinet_result.model


@pytest.fixture
def demo_cabinet_document(tmp_path: Path) -> BuildResult:
    """The demo cabinet as a `CABINET_SCHEMATIC` document, with its default pages (F9, P13).

    `SCHEMATIC` is kept: `fransys_render.pages`/`check` are fully implemented now, so the
    document's real laid-out schematic pages render and export cleanly, with no
    `DOCUMENT_NO_DRAWINGS` finding. Returns the `BuildResult`, not collapsed to `.model` like
    `demo_cabinet_result` -- this fixture exists to exercise `fr.write`, which needs the findings
    alongside the model. Cover and notes text are written fresh under `tmp_path` each call
    (function-scoped, matching `demo_cabinet`), never a tracked example asset.
    """
    parts = fransys_parts.load("demo_parts")
    design = cabinet_design(parts)
    # `Design(parts).location("C1", ...)` mints the same id `cabinet_design` already put in
    # its own draft (a location's id is a deterministic hash of its key); this scratch
    # `Design`'s own draft is discarded -- only the returned handle's id is used.
    c1 = Design(parts).location("C1", "Demo cabinet")
    cover = tmp_path / "cabinet.md"
    cover.write_text("# Demo cabinet\n", encoding="utf-8")
    (tmp_path / "cabinet.notes.md").write_text("Invented demo notes for the cabinet.\n", encoding="utf-8")
    document_draft = fr.document(fr.DocumentPreset.CABINET_SCHEMATIC, c1, cover=cover)
    return fr.build(parts, design.draft(), document_draft)


# the strict xfails of the tests still red on the core (FLIP-NOW F4); a recording run (REL_SWEEP_RECORD) adds the sweep's plugin here, after
# coverage has started: `-p rel_sweep` would import the whole workspace first and `just ci` would measure 50% (GATE-SWEEP, R2698)
# FRANSYS_TIERS selects and orders the test tiers (internal/scripts/tier_plan.py, TIER-ORDER); it is set only by the maintainers' gate
pytest_plugins = (
    "_gap_flip_hook",
    "_build_gate",
    *(("rel_sweep",) if "REL_SWEEP_RECORD" in os.environ else ()),
    *(("tier_plan", "suite_durations") if os.environ.get("FRANSYS_TIERS") else ()),
)

HEAVY_MODULES = ("test_scale_call_counts.py", "test_render_scale_counts.py")
SALTED = frozenset("abcde")  # the id salts the daily sweep covers; the gate runs the default ("-") only


def pytest_collection_modifyitems(config: pytest.Config, items: list[pytest.Item]) -> None:
    """Put each scale-count module at the start of its own xdist worker slice (AW15).

    Each module holds a worker for a `build_scale(16)`. xdist gives worker k the k-th slice of
    `len(items) // workers` tests and runs it in order. Order only; the rest keep theirs.
    In the export (no `internal/` root) a `private_input` test is skipped (R462).
    A test parametrized by `salt` a to e is marked `salted`: `addopts` leaves it out, and the daily sweep runs it (`-m ""`).
    """
    for item in items:
        spec = getattr(item, "callspec", None)
        if spec is not None and spec.params.get("salt") in SALTED:
            item.add_marker(pytest.mark.salted)
    workers = getattr(config, "workerinput", {}).get("workercount", 1)
    names = [Path(str(item.path)).name for item in items]
    groups = [[i for i, n in zip(items, names, strict=True) if n == m] for m in HEAVY_MODULES]
    rest = [i for i, n in zip(items, names, strict=True) if n not in HEAVY_MODULES]
    step = len(items) // workers if workers > 1 else 0
    for k in range(len(groups)):
        rest[k * step : k * step] = groups[k]
    items[:] = rest
    if is_export():
        skip = pytest.mark.skip(reason=SKIP_REASON)
        for item in items:
            if item.get_closest_marker("private_input"):
                item.add_marker(skip)


@pytest.fixture(autouse=True)
def _id_namespace_is_left_as_found(request: pytest.FixtureRequest) -> Generator[None]:
    """R1560: a test that leaves the id namespace changed salts every later test of its worker (KI-566)."""
    from fransys_model.kernel import make_id  # noqa: PLC0415 - only the guard reads ids
    from fransys_model.vocab.templates import PartLibrary  # noqa: PLC0415 - a registered record class to make a probe id from

    before = make_id(PartLibrary, ("namespace-probe",))
    yield
    if make_id(PartLibrary, ("namespace-probe",)) != before:
        pytest.fail(f"{request.node.nodeid} left the id namespace changed for every later test: use `with id_namespace(...)`")
