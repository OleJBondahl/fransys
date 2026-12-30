"""Field case: a pump cabinet released as unit revision 1.1 with floating relays and tagged I/O boards, and revision 1.2 adds one more.
The bug: tags floated in development with nothing to hold them after a release, so a new item could not take a number without a written tag.
Fixed by model-0135 and model-0134: an untagged new item takes the next free number and gives DESIGNATION_NEW_IN_REVISION."""

import json
import shutil
from typing import TYPE_CHECKING, Any, NamedTuple

import fransys as fr
import pytest
from _demo_board import demo_board
from _model_build_cover import unit_document

from fransys_model import derive
from fransys_model.vocab.tables import items, units

if TYPE_CHECKING:
    from pathlib import Path

_CODE = "DESIGNATION_NEW_IN_REVISION"


class _Open(NamedTuple):
    """The cabinet hands nothing back."""


@pytest.fixture(scope="module")
def released(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """Revision 1.1 released once: relays `k_a`, `k_b`; boards `m1`, `m2`."""
    into = tmp_path_factory.mktemp("cabinet_releases")
    result = _build(1, relays=("k_a", "k_b"), modules=("m1", "m2"))
    model = result.model
    board = next(  # two instances share the name, so release by one instance's id
        u for u in derive.units(model) if derive.unit_release(model, u).name == "demo-board"
    )
    fr.release(result, into, unit=board)
    fr.release(result, into, unit="demo-cab")
    return into


@pytest.fixture
def own_releases(released: Path, tmp_path: Path) -> Path:
    """A private copy of the releases, for a test that releases into it."""
    return shutil.copytree(released, tmp_path / "releases")


def _build(
    revision: int,
    *,
    relays: tuple[str, ...],
    modules: tuple[str, ...],
    written: dict[str, str] | None = None,
    releases: Path | None = None,
) -> fr.BuildResult:
    """The cabinet at `revision`: floating relays, boards tagged U1, U2, ..., and a `written` tag on a relay."""
    tags = written or {}

    board = demo_board()

    history = [{"revision": r, "date": "2026-01-01", "text": f"revision {r}", "created": "AB"} for r in range(1, revision)]

    @fr.unit(
        "demo-cab",
        revision=revision,
        interface_version=1,
        date="2026-02-01",
        text=f"revision {revision}",
        by="AB",
        history=history,
    )
    def cab(u: Any) -> _Open:
        for name in relays:
            u.device(tags.get(name), "DEMO-RLY-2CO-24", name=name)
        for n, name in enumerate(modules, 1):
            u.add(board, f"U{n}", name=name)
        return _Open()

    d = fr.design("demo_parts", location="C1")
    d.location("C1", "Cabinet")
    d.add(cab, "U1")
    return fr.build(d, unit_document("demo-cab"), releases=releases)


def _inside(model: fr.Model, unit: Any, cabinet: Any) -> Any:
    """Whether `unit` is the cabinet or one of its direct board instances."""
    return unit == cabinet or (unit is not None and units(model)[unit].parent == cabinet)


def _numbers(result: fr.BuildResult) -> dict[str, str]:
    """Each relay and board by name: the unit's own printed text for it (a board by its `X1`)."""
    model = result.model
    unit = next(u for u in derive.units(model) if derive.unit_release(model, u).name == "demo-cab")
    found = {}
    for item in items(model).values():
        if item.key[-1] != "U9" and _inside(model, item.unit, unit):
            name = item.key[-2] if item.key[-1] == "X1" else item.key[-1]
            found[name] = derive.printed_designation(model, item.id, unit=unit)
    return found


def _warnings(result: fr.BuildResult) -> list[fr.Finding]:
    return [f for f in fr.check(result) if f.code == _CODE]


def test_a_new_floating_relay_warns_and_takes_the_next_free_number(released: Path) -> None:
    first = _build(1, relays=("k_a", "k_b"), modules=("m1", "m2"))
    assert _warnings(first) == []
    assert _numbers(first) == {"k_a": "-K1", "k_b": "-K2", "m1": "-U1-X1", "m2": "-U2-X1"}
    # revision 1.2 retires `k_b` (K2) and adds `k_c`: K3, never K2 again
    second = _build(2, relays=("k_a", "k_c"), modules=("m1", "m2"), releases=released)
    (warning,) = _warnings(second)
    assert warning.severity is fr.Severity.INFO
    assert "-U1-K3" in warning.message  # the printed name, not the key
    assert "K3" in warning.message
    assert _numbers(second) == {"k_a": "-K1", "k_c": "-K3", "m1": "-U1-X1", "m2": "-U2-X1"}


def test_a_new_item_with_a_written_tag_gives_no_such_finding(released: Path) -> None:
    second = _build(
        2,
        relays=("k_a", "k_b", "k_n"),
        modules=("m1", "m2"),
        written={"k_n": "K7"},
        releases=released,
    )
    assert _warnings(second) == []
    assert _numbers(second)["k_n"] == "-K7"
    assert _numbers(second)["k_a"] == "-K1"
    # the boards are tagged, so only the relays can warn
    assert _numbers(second)["m2"] == "-U2-X1"


def test_retagging_a_released_item_is_designation_moved_at_release(own_releases: Path) -> None:
    second = _build(2, relays=("k_a", "k_b"), modules=("m1", "m2"), written={"k_a": "K9"}, releases=own_releases)
    with pytest.raises(fr.BuildFailedError) as raised:
        fr.release(second, own_releases, unit="demo-cab")
    assert "DESIGNATION_MOVED" in {f.code for f in raised.value.findings}


def test_releasing_the_revision_leaves_the_info_out_of_the_manifest_warnings(
    own_releases: Path,
) -> None:
    """`fr.release` returns only a path: the warning is read back from `baseline/manifest.json`."""
    second = _build(2, relays=("k_a", "k_b", "k_c"), modules=("m1", "m2"), releases=own_releases)
    target = fr.release(second, own_releases, unit="demo-cab")
    manifest = json.loads((target / "baseline" / "manifest.json").read_text(encoding="utf-8"))
    codes = [w["code"] for w in manifest["warnings"]]
    assert _CODE not in codes
