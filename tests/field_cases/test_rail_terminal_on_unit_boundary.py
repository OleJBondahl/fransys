"""Field case: a unit whose boundary is a bridged 24V run and GND run, fed by a DC supply inside it, inside a container with lamps.
The bug: layout raised LayoutError (a unit's boundary names a function that has no spec), since layout read dropped the rail terminal (V3).
Fixed by layout-0120, the container's page draws the child's boundary terminal as its black-box terminal, one data and two views."""

from typing import TYPE_CHECKING, Any, NamedTuple

import fransys as fr
import pytest
from _drawn_pages import drawn_pages, markers_in, ref_texts, tag_texts
from _model_build_cover import CABINET_PAGES
from annex_tag_spy import ink_boxes, tags_with_annexes
from cross_unit_fixtures import Cross, cross_load, cross_src

from electrical_symbols import power_symbol_key
from fransys_model.derive import (
    boundary_rail_wires,
    conductor_ends,
    item_of_port,
    item_unit,
    power_ends_split,
    rail_source_unit,
    set_context,
)
from fransys_model.derive import unit_system_designation as tag
from fransys_model.derive.stands import stands
from fransys_model.layout import DrawingSet, Page, PowerSymbol, layout_of
from fransys_model.vocab.tables import terminals, unit_releases, units

if TYPE_CHECKING:
    from pathlib import Path


class _Io(NamedTuple):
    rail: tuple[fr.TerminalBlock, ...]


@fr.unit("demo-rail-box", revision=1, interface_version=1, date="2026-01-01", text="first", by="AB")
def _box(u: fr.Design) -> _Io:
    u.location("C1", "Cabinet")
    psu = u.device("T1", "DEMO-PSU-24")
    lamp = u.device("P1", "DEMO-LAMP-24")
    x1 = u.terminal_strip("X1", "DEMO-TB-2.5-TWIN", interface=True)
    plus, minus = x1.run("24V", 2, bridged=True, rail=fr.L_PLUS), x1.run("GND", 2, bridged=True, rail=fr.M)
    dc = u.dc_supply("24V", plus=getattr(psu.output, "+"), minus=getattr(psu.output, "-"), voltage=24)
    fr.series(dc.plus.pin, plus[1].inner, wire=("RD", 0.75))
    fr.series(dc.minus.pin, minus[1].inner, wire=("BK", 0.75))
    fr.series(plus[1].inner, lamp.lamp[1], wire=("RD", 0.75))
    fr.series(minus[1].inner, lamp.lamp[2], wire=("BK", 0.75))
    return _Io((plus[1], plus[2], minus[1], minus[2]))


def _build(tmp_path: Path) -> fr.BuildResult:
    d = fr.design("demo_parts", location="C1")
    cabinet = d.location("C1", "Cabinet")
    io = d.add(_box, "U1")
    lamps = (d.device("H1", "DEMO-LAMP-24"), d.device("H2", "DEMO-LAMP-24"))
    for pair, pole in ((io.rail[:2], "1"), (io.rail[2:], "2")):
        for terminal, lamp in zip(pair, lamps, strict=True):
            fr.series(terminal.outer, getattr(lamp.lamp, pole), wire=("RD", 0.75))
    (tmp_path / "own.md").write_text("# Rail box\n", encoding="utf-8")
    (tmp_path / "box.md").write_text("# Container\n", encoding="utf-8")
    preset = CABINET_PAGES
    own = fr.document("demo-rail-box", "demo-rail-box", pages=preset, cover=tmp_path / "own.md")
    return fr.build(d, own, fr.document("cabinet", cabinet, pages=preset, cover=tmp_path / "box.md"))


def _set_unit_names(model: Any) -> dict[Any, str | None]:
    """The unit release name of each page's drawing set (`None`: the container's own set)."""
    sets = layout_of(model, DrawingSet)
    named = {}
    for page in layout_of(model, Page).values():
        drawing_set = sets[page.drawing_set]
        unit = set_context(drawing_set)
        named[page.id] = None if unit is None else unit_releases(model)[units(model)[unit].release].name
    return named


def test_the_container_draws_the_boundary_terminal_and_the_unit_its_power_symbol(
    tmp_path: Path,
) -> None:
    """No LayoutError, 0 ERROR; `-U1-X1:24V:1` is on the container's page with its wire; the
    unit's own pages hold the rail's power symbol."""
    result = _build(tmp_path)
    assert [f for f in fr.check(result) if f.severity is fr.Severity.ERROR] == []
    model = result.model
    owner = _set_unit_names(model)
    pages = drawn_pages(model)
    designation = "-U1-X1:24V:1"
    tagged = {owner[page] for page, d in pages.items() if tag_texts(d, designation)}
    assert tagged == {None}  # the unit's own pages draw it as no terminal
    # the container draws the boundary strip itself, wired to the lamp: no stub names the terminal (R729)
    assert not any(designation in text for d in pages.values() for m in markers_in(d) for text in ref_texts(m))
    assert "demo-rail-box" in {owner[s.page] for s in layout_of(model, PowerSymbol).values()}


def test_every_where_line_of_a_boundary_rail_terminal_lies_inside_its_annex(tmp_path: Path) -> None:
    """R5652: the placer reserves a line per stand the tag names, as the drawing prints them, so no where line stands outside its annex."""
    drawings, seen = tags_with_annexes(lambda: _build(tmp_path).drawings)
    inks = ink_boxes(drawings, seen)
    assert len([w for d in drawings.values() for w in d.texts if w.kind == "WHERE"]) == 4
    assert [i for i, a in inks if i.x < a.x or i.y < a.y or i.x + i.w > a.x + a.w or i.y + i.h > a.y + a.h] == []


def test_the_wires_into_the_boundary_rail_terminals_are_the_four_lamp_wires(tmp_path: Path) -> None:
    """The container's four lamp wires end on a rail terminal of the unit boundary; the unit's inner wires do not."""
    model = _build(tmp_path).model
    assert len(boundary_rail_wires(model)) == 4


def test_no_function_is_left_unwired_and_no_connection_undrawn(tmp_path: Path) -> None:
    """DS2 part 7: the lamp wires into the boundary rail terminals are nets, so every terminal is wired and drawn."""
    codes = [f.code for f in fr.check(_build(tmp_path))]
    assert "FUNCTION_NOT_WIRED" not in codes
    assert "CONNECTION_NOT_DRAWN" not in codes


def test_a_pin_wired_to_a_boundary_rail_terminal_stands_no_power_symbol(tmp_path: Path) -> None:
    """R868: the four lamp pins are drawn by their wires, so no anchor stands on them; the unit's own rail pins still do."""
    model = _build(tmp_path).model
    wired = {p for w in boundary_rail_wires(model) for p in conductor_ends(model, w)}
    stood = stands(model)
    assert wired
    assert not wired & stood.keys()
    assert stood  # the unit's own lamp and supply pins stand their rails


# Second case (KI-1095, R2589): two unbonded 0 V sources in one cabinet raised RAIL_IDENTITY_SHARED; each ground now prints its unit's tag.
class _Gnd(NamedTuple):
    out: fr.TerminalBlock


def _source_unit(key: str, names: tuple[str, str] | None) -> Any:
    """A source unit: a supply feeding a lamp, its minus pole on an interface strip; `names` renames its rails as `dc_supply(names=)` does."""

    @fr.unit(key, revision=1, interface_version=1, date="2026-01-01", text="first", by="AB")
    def make(u: fr.Design) -> _Gnd:
        psu = u.device("T1", "DEMO-PSU-24")
        lamp = u.device("P1", "DEMO-LAMP-24")
        strip = u.terminal_strip("X1", "DEMO-TB-2.5-TWIN", interface=True).run("GND", 1)
        dc = u.dc_supply("24V", plus=getattr(psu.output, "+"), minus=getattr(psu.output, "-"), voltage=24, names=names)
        fr.series(dc.plus.pin, lamp.lamp[1], wire=("RD", 0.75))
        fr.series(dc.minus.pin, lamp.lamp[2], wire=("BK", 0.75))
        fr.series(lamp.lamp[2], strip[1].inner, wire=("BK", 0.75))
        return _Gnd(strip[1])

    return make


_gnd_source = _source_unit("demo-gnd-src", None)
_named_source = _source_unit("demo-gnd-src-named", ("24V", "GND"))


class _Recv(NamedTuple):
    ground: fr.Run


@fr.unit("demo-gnd-recv", revision=1, interface_version=1, date="2026-01-01", text="first", by="AB")
def _gnd_receiver(u: fr.Design) -> _Recv:
    return _Recv(u.terminal_strip("XR", "DEMO-TB-2.5", interface=True).run("G", 2))


class _Top(NamedTuple):
    pass


def _gnd_top(*, bonded: bool, unit: Any) -> Any:
    """A parent unit holding two source instances and the receiver (the reported shape); `bonded` adds the bond wire between the sources."""

    @fr.unit("demo-gnd-top", revision=1, interface_version=1, date="2026-01-01", text="first", by="AB")
    def top(u: fr.Design) -> _Top:
        first, second, recv = u.add(unit, "X2"), u.add(unit, "X3"), u.add(_gnd_receiver, "R1")
        fr.series(first.out.outer, recv.ground[1].outer, wire=("BK", 0.75))
        fr.series(second.out.outer, recv.ground[2].outer, wire=("BK", 0.75))
        if bonded:
            fr.series(first.out.outer, second.out.outer, wire=("BK", 0.75))
        return _Top()

    return top


def _build_receiver(tmp_path: Path, *, bonded: bool, unit: Any = _gnd_source) -> fr.BuildResult:
    d = fr.design("demo_parts", location="C1")
    d.location("C1", "Cabinet")
    top = d.add(_gnd_top(bonded=bonded, unit=unit), "U1")
    (tmp_path / "cover.md").write_text("# Cover\n", encoding="utf-8")
    return fr.build(d, fr.document("top", top, pages=CABINET_PAGES, cover=tmp_path / "cover.md"))


def _ground_texts(model: Any) -> set[str]:
    """The text every drawn ground symbol prints."""
    ground = power_symbol_key("ground")
    return {text for page in drawn_pages(model).values() for sym in page.symbols if sym.key == ground for _, text in sym.slots}


def _expect_unbonded_shape(result: fr.BuildResult) -> None:
    """KI-1407, KI-1408: every ground of the receiving scope names its source, so no two nets share an identity; every end is drawn (R3699)."""
    codes = {f.code for f in result.findings}
    assert not codes & {"RAIL_IDENTITY_SHARED", "DRAWING_SHORTS_NODES", "CONNECTION_NOT_DRAWN"}
    assert len(power_ends_split(result.model)) == 2  # one set draws both ends of each source's wire, under two identities: wired


def test_two_unbonded_ground_sources_print_their_unit_tags_on_every_ground_of_the_receiving_scope(tmp_path: Path) -> None:
    """R2589: each ground symbol of the receiving scope prints its source unit's tag, the sources' own pins too (KI-1407)."""
    result = _build_receiver(tmp_path, bonded=False)
    _expect_unbonded_shape(result)
    assert {"0V -U1-X2", "0V -U1-X3"} <= _ground_texts(result.model)


def test_a_qualified_ground_prints_the_declared_minus_pole_name(tmp_path: Path) -> None:
    """R2592: with `names=("24V", "GND")` the receiving cabinet's grounds print `GND -U1-X2` and `GND -U1-X3`, the rail's declared name."""
    result = _build_receiver(tmp_path, bonded=False, unit=_named_source)
    _expect_unbonded_shape(result)
    model = result.model
    assert {"GND -U1-X2", "GND -U1-X3"} <= _ground_texts(model)


def test_two_bonded_ground_sources_print_no_ground_text_and_raise_no_identity_finding(tmp_path: Path) -> None:
    """V3: a bond wire between the two sources is one supply to the cabinet: nothing changes, ground prints no text."""
    result = _build_receiver(tmp_path, bonded=True)
    assert "RAIL_IDENTITY_SHARED" not in [f.code for f in fr.check(result)]
    assert power_ends_split(result.model) == ()
    assert _ground_texts(result.model) == set()


def test_rail_source_unit_names_the_declaring_unit_of_each_unbonded_source_and_nothing_else(tmp_path: Path) -> None:
    """R2589: where a drawing set is fed by two sources the fact is the unit of each source, on the source's own pins too; when bonded, None."""
    for bonded in (False, True):
        result = _build_receiver(tmp_path, bonded=bonded)
        if not bonded:
            _expect_unbonded_shape(result)
        model = result.model
        found = set()
        for p in terminals(model):
            source, cabinet = rail_source_unit(model, p), item_unit(model, item_of_port(model, p))
            if source is not None and cabinet is not None:
                found.add((tag(model, cabinet), tag(model, source)))
        assert found == (set() if bonded else {("-U1-R1", "-U1-X2"), ("-U1-R1", "-U1-X3"), ("-U1-X2", "-U1-X2"), ("-U1-X3", "-U1-X3")})


@pytest.mark.parametrize(("collides", "printed"), [(True, "24V -F2 -U1"), (False, "24V -F2")])
def test_a_supply_text_takes_the_declaring_units_tag_last_only_where_another_rail_prints_its_name(
    monkeypatch: pytest.MonkeyPatch, *, collides: bool, printed: str
) -> None:
    """R2591, R5741: the tag follows the device tag (`24V -F2 -U1`) only on a collision; an unflagged net with none prints no tag."""
    from fransys_model.derive import printed_power as power
    from fransys_model.vocab import PowerKind

    monkeypatch.setattr(power, "rail_source_unit", lambda _m, _port: "unit")
    monkeypatch.setattr(power, "unit_system_designation", lambda _m, _unit: "-U1")
    monkeypatch.setattr(power, "_collides", lambda _m, _port, _text: collides)
    assert power._printed(None, "24V -F2", PowerKind.SUPPLY, "port") == printed  # ty: ignore[invalid-argument-type] patched reads


def _not_drawn(tmp_path: Path) -> fr.BuildResult:
    """A ground net with a wire between two units' unflagged interface strips, each unit's end standing a bare ground on its own pages."""
    d = fr.design("demo_parts", location="PLANT")
    plant = d.location("PLANT", "Plant room")
    one, two = d.add(cross_src, "U1", location=None), d.add(cross_load, "U2", location=None)
    for end in (1, 2):
        fr.series(one.strip[end].outer, two.strip[end].outer, wire=("RD", 0.5))
    preset = CABINET_PAGES
    for name in ("cross-src", "cross-load", "plant"):
        (tmp_path / f"{name}.md").write_text("# Unit\n", encoding="utf-8")
    docs = [fr.document(f"demo-{n}", f"demo-{n}", pages=preset, cover=tmp_path / f"{n}.md") for n in ("cross-src", "cross-load")]
    return fr.build(d, *docs, fr.document("plant", plant, pages=preset, cover=tmp_path / "plant.md"))


def test_a_wire_between_two_units_unflagged_strips_with_a_bare_ground_at_each_end_draws_every_end(tmp_path: Path) -> None:
    """R3699: no drawing set holds both ends, so the wire is a net of its own ends and each is drawn: 0 CONNECTION_NOT_DRAWN."""
    result = _not_drawn(tmp_path)
    assert [f for f in result.findings if f.code == "CONNECTION_NOT_DRAWN"] == []
    assert len(power_ends_split(result.model)) == 2  # one group per wire, none left standing
    assert not {p for group in power_ends_split(result.model) for p in group} & stands(result.model).keys()


@fr.unit("demo-bare-grounds", revision=1, interface_version=1, date="2026-01-01", text="first", by="AB")
def _bare_grounds(u: fr.Design) -> Cross:
    x10 = u.terminal_strip("X10", "DEMO-TB-2.5-TWIN", 2, bridged=True, rail=fr.L_PLUS)
    psu, h1, h2 = u.device("T1", "DEMO-PSU-24"), u.device("H1", "DEMO-LAMP-24"), u.device("H2", "DEMO-LAMP-24")
    u.ac_supply("MAINS", 230, psu.input.L, n=psu.input.N)
    u.dc_supply("S", psu)
    fr.series(getattr(psu.output, "+"), x10[1].inner, wire=("BU", 0.5))
    fr.series(x10[1].inner, h1.lamp[1], wire=("BU", 0.5))
    fr.series(x10[2].inner, h2.lamp[1], wire=("BU", 0.5))
    fr.series(getattr(psu.output, "-"), h1.lamp[2], wire=("BU", 0.5))
    fr.series(getattr(psu.output, "-"), h2.lamp[2], wire=("BU", 0.5))
    return Cross(x10)


def test_bare_grounds_of_one_unit_with_no_flagged_0v_rail_are_one_piece_and_no_connection_not_drawn(tmp_path: Path) -> None:
    """ARM-SCOPE: the 0 V net is not flagged in unit U1, yet its bare grounds are one class by `join_power`, so no end is reported."""
    d = fr.design("demo_parts", location="PLANT")
    d.location("PLANT", "Plant room")
    d.add(_bare_grounds, "U1", location=None)
    (tmp_path / "u.md").write_text("# Unit\n", encoding="utf-8")
    result = fr.build(d, fr.document("demo-bare-grounds", "demo-bare-grounds", pages=CABINET_PAGES, cover=tmp_path / "u.md"))
    assert [f for f in result.findings if f.code == "CONNECTION_NOT_DRAWN"] == []
