"""Field case: a contact written in another block's series draws in that block.
The bug: the contact drew in its device's block A, so block B's path crossed blocks and `CHAIN_BROKEN` warned on a page split.
Fixed by author-0050, now derived (model-0442): a function whose wires were all made in block B draws in block B."""
# Each series runs between its own terminal of a bridged plus terminal and of a bridged minus terminal, so no pin takes more than two conductors.

from typing import TYPE_CHECKING, Any, NamedTuple
lazy from pathlib import Path

import fransys as fr
import pytest
from _drawn_pages import designation_line, drawn_pages
from _model_build_cover import CABINET_PAGES

from fransys_model.derive import function_moves
from fransys_model.vocab.tables import functions

if TYPE_CHECKING:
    from fransys_layout.drawing import Drawing, DrawnSymbol

_UNIT: dict[str, Any] = {
    "revision": 1,
    "interface_version": 1,
    "date": "2026-01-01",
    "text": "first",
    "by": "AB",
}
_FILL = {
    "one": 3,
    "two": 3,
    "both": 3,
    "single": 3,
}  # coils in block A that push B's path to the next page
_RELAY = "DEMO-RLY-2CO-24"
_NOT_TAGGED = ("junction-dot", "power-supply", "ground", "protective-earth")


class _Io(NamedTuple):
    g1: Any


def _unit(shape: str, fill: int) -> Any:
    @fr.unit("demo-pb", **_UNIT)
    def _pb(d: Any) -> _Io:
        g1 = d.device("G1", "DEMO-PSU-24")
        dc = d.dc_supply("24VDC", g1)
        loads = fill + 3 + (shape == "both")  # the series between the rails
        strip = d.terminal_strip("X1", "DEMO-TB-2.5", 2)
        plus, minus = strip.run("P", loads, bridged=True), strip.run("M", loads, bridged=True)
        fr.series(dc.plus, plus[1].outer, wire=0.75)
        fr.series(dc.minus, minus[1].outer, wire=0.75)
        rails = iter(range(1, loads + 1))

        def series(*chain: Any) -> None:
            n = next(rails)
            fr.series(plus[n].inner, *chain, minus[n].inner, wire=0.75)

        with d.group("A", "Relays"):
            k4 = d.device("K4", _RELAY)
            series(k4.coil)
            f2 = d.device("F2", "DEMO-FUSE-DC-160") if shape == "single" else None
            for i in range(fill):
                series(d.device(f"KX{i}", _RELAY).coil)
        with d.group("C", "More relays"):
            k5 = d.device("K5", _RELAY)
            series(k5.coil)
        with d.group("B", "Load"):
            f1 = d.device("F1", "DEMO-FUSE-DC-160")
            h1 = d.device("H1", "DEMO-LAMP-24")
            contacts = (k4.co_1.make, k5.co_1.make) if shape == "two" else (k4.co_1.make,)
            extra = (f2.element,) if f2 is not None else ()
            series(f1.element, *extra, *contacts, h1)
        if shape == "both":
            with d.group("D", "Second load"):
                h2 = d.device("H2", "DEMO-LAMP-24")
                series(k4.co_1.brk, h2)
        return _Io(g1)

    return _pb


def _build(shape: str, tmp_path: Path) -> fr.BuildResult:
    (tmp_path / "c.md").write_text("# c\n", encoding="utf-8")
    d = fr.design("demo_parts")
    d.add(_unit(shape, _FILL[shape]), "U1")
    cover = fr.document("demo-pb", "demo-pb", pages=CABINET_PAGES, cover=tmp_path / "c.md")
    return fr.build(d, cover)


def _fn(result: fr.BuildResult, device: str, name: str) -> Any:
    (one,) = (f.id for f in functions(result.model).values() if "/".join(f.key).endswith(f"/{device}/fn/{name}"))
    return one


def _tagged(result: fr.BuildResult, device: str) -> list[tuple[Any, Drawing, DrawnSymbol]]:
    """Each page, Drawing and symbol whose tag text names `device`: the symbol nearest its tag."""
    found = []
    for pid, d in drawn_pages(result.model).items():
        for text in d.texts:
            if text.kind == "TAG" and designation_line(text.text).endswith(f"-{device}"):
                near = min(
                    (s for s in d.symbols if s.key not in _NOT_TAGGED),
                    key=lambda s: abs(s.x - text.box.x) + abs(s.y - text.box.y),
                )
                found.append((pid, d, near))
    return found


def _page(result: fr.BuildResult, device: str, name: str) -> Any:
    """The page of the drawn `name` of `device`; a coil is its operating device."""
    key = "operating-device" if name == "coil" else None
    pages = {pid for pid, _, s in _tagged(result, device) if (s.key == key if key else s.key != "operating-device")}
    (one,) = pages
    return one


def _codes(result: fr.BuildResult) -> set[str]:
    return {f.code for f in result.findings}


@pytest.mark.rule("FUNCTION-BLOCK-DRAWS-ITS-WIRES")
def test_a_contact_in_blocks_series_stands_with_the_path(
    tmp_path: Path,
) -> None:
    result = _build("one", tmp_path)
    assert "CHAIN_BROKEN" not in _codes(result)
    assert _fn(result, "K4", "co_1") in function_moves(result.model)
    assert _page(result, "K4", "co_1") == _page(result, "F1", "element")


def test_contacts_of_relays_from_two_blocks_stand_in_the_third_blocks_series(
    tmp_path: Path,
) -> None:
    result = _build("two", tmp_path)
    assert "CHAIN_BROKEN" not in _codes(result)
    page = _page(result, "F1", "element")
    assert _page(result, "K4", "co_1") == page
    assert _page(result, "K5", "co_1") == page


@pytest.mark.parametrize(("shape", "device", "name"), [("both", "K4", "co_1"), ("single", "F2", "element")])
def test_a_function_wired_in_another_blocks_series_stays_in_its_block(shape: str, device: str, name: str, tmp_path: Path) -> None:
    result = _build(shape, tmp_path)
    assert _fn(result, device, name) not in function_moves(result.model)


def test_the_contact_keeps_its_device_and_designation(tmp_path: Path) -> None:
    """Drawing in B changes no designation: the contact is still the device K4 of block A."""
    result = _build("one", tmp_path)
    tags = {f.id: "/".join(f.key) for f in functions(result.model).values()}
    assert tags[_fn(result, "K4", "co_1")].endswith("U1/A/K4/fn/co_1")
    assert tags[_fn(result, "K4", "coil")].endswith("U1/A/K4/fn/coil")


# TEXT_HIDES_TEXT: a falling stock of this file's builds, KI-1133 (R2647, TEXT-WIRE P0).


@pytest.mark.rule("ROW-ON-GRID")
@pytest.mark.parametrize("shape", sorted(_FILL))
def test_every_symbol_origin_and_wire_point_x_stands_on_the_wiring_grid(shape: str, tmp_path: Path) -> None:
    """A contact's lanes in two blocks are pushed apart by whole cells, so the column's wires meet it at one x."""
    drawings = list(drawn_pages(_build(shape, tmp_path).model).values())
    assert [s.x for d in drawings for s in d.symbols if s.x % 8] == []
    assert [pt for d in drawings for w in d.wires for pt in w.points if pt[0] % 8] == []
