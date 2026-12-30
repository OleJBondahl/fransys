"""Field case: `fr.mate` between two units builds (R6580): a unit below is touched, a sibling unit is referenced.

`JB` holds the plug `X1`, `U1` in it the header `J1`: a nested pair stands pin on pin (MATE-TOUCHING), siblings print partners."""

from typing import NamedTuple

import fransys as fr
import pytest
from _expected_codes import expect_codes
from _model_build_cover import unit_document
from _touching import touching
from fransys.colours import BU

from fransys_model.derive import connector_items, connector_rows_of, port_designation
from fransys_model.derive.marker_text import marker_text
from fransys_model.layout import LinkMarker, PowerSymbol, layout_of


class _One(NamedTuple):
    X: fr.Device


def _unit(name: str, body) -> fr.UnitDef[_One]:
    return fr.unit(f"demo-mated-{name}", revision=1, interface_version=1, date="2026-02-02", text="First", by="XX")(body)


def _wire(u: fr.Design, strip: str, device: fr.Device, pins: str) -> None:
    if pins:
        terminals = u.terminal_strip(strip, "DEMO-TB-2.5", 4)
        for pin in pins:
            fr.series(terminals[int(pin)].outer, device.x1[int(pin)], wire=(BU, 0.5))


def _board(pins: str, mpn: str = "DEMO-HSG-4M") -> fr.UnitDef[_One]:
    def board(u: fr.Design) -> _One:
        header = u.device("J1", mpn, interface=True)
        _wire(u, "X11", header, pins)
        return _One(header)

    return _unit(f"header-{mpn[-1]}-{pins or 'bare'}", board)


def _box(plug_pins: str, header_pins: str, *, earthed: bool = False) -> fr.UnitDef[_One]:
    def box(u: fr.Design) -> _One:
        plug = u.device("X1", "DEMO-HSG-4F")
        _wire(u, "X10", plug, plug_pins)
        if earthed:
            fr.earth(plug.x1[3], plug.x1[4])
        fr.mate(plug, u.add(_board(header_pins), "U1").X)
        return _One(plug)

    return _unit(f"box-{plug_pins}-{header_pins}-{earthed}", box)


def _twice(u: fr.Design) -> _One:
    """One board design on two plugs."""
    for plug_tag, tag in (("X1", "U1"), ("X2", "U2")):
        plug = u.device(plug_tag, "DEMO-HSG-4F")
        _wire(u, f"X1{plug_tag[1]}", plug, "1234")
        fr.mate(plug, u.add(_board("1234"), tag).X)
    return _One(plug)


def _middle(u: fr.Design) -> _One:
    """A board that is itself plugged, and holds a plug on a third board."""
    header = u.device("J1", "DEMO-HSG-4M", interface=True)
    plug = u.device("X9", "DEMO-HSG-4F")
    _wire(u, "X12", header, "1234")
    _wire(u, "X13", plug, "1234")
    fr.mate(plug, u.add(_board("1234"), "U2").X)
    return _One(header)


def _chain(u: fr.Design) -> _One:
    plug = u.device("X1", "DEMO-HSG-4F")
    _wire(u, "X10", plug, "1234")
    fr.mate(plug, u.add(_unit("mid", _middle), "U1").X)
    return _One(plug)


def _siblings(u: fr.Design) -> _One:
    first = u.add(_board("1234"), "U1").X
    second = u.add(_board("12", "DEMO-HSG-4F"), "U2").X
    fr.mate(first, second)
    return _One(first)


def _built(box: fr.UnitDef[_One]) -> fr.BuildResult:
    d = fr.design("demo_parts")
    return fr.build(d, unit_document(d.add(box, "JB")))


_PLUG = ("JB-X1", "U1-J1", "JB-U1-J1", "JB-X1")  # a pin, what it prints, its partner, what the partner prints


def _assert_partners(result: fr.BuildResult, *links: tuple[str, str, str, str], inner: str | None = None) -> None:
    """Each pin of each mated link prints its partner; no other connector's pin; the arrow glyph follows the flag.

    A nested link (`inner` set, its header's wired pins) touches: only the header's own page prints, at each wired pin."""
    assert [f.code for f in result.findings if f.severity is not fr.Severity.INFO] == []
    markers = layout_of(result.model, LinkMarker).values()
    drawn = {(port_designation(result.model, m.port), marker_text(result.model, None, m)) for m in markers}
    for one, one_text, other, other_text in links:
        for near, text, wired in ((one, one_text, "" if inner is not None else "1234"), (other, other_text, "1234" if inner is None else inner)):
            for k in "1234":
                texts = {t.split()[1] for port, t in drawn if port == f"-{near}:{k}" and ("J1:" in t or "-JB-X" in t or "X9:" in t)}
                assert texts == ({f"-{text}:{k}"} if k in wired else set())


@pytest.mark.parametrize(("plug", "header"), [("1234", "1234"), ("", "1234"), ("", ""), ("1234", ""), ("12", "1234")])
def test_each_mated_pin_of_a_board_below_touches_its_partner(plug: str, header: str) -> None:
    result = _built(_box(plug, header))
    _assert_partners(result, _PLUG, inner=header)
    touching(result, marks=False)


def test_an_earthed_mated_pin_builds_and_touches_its_partner() -> None:
    result = _built(_box("12", "1234", earthed=True))
    _assert_partners(result, _PLUG, inner="1234")
    touching(result, marks=False)


@pytest.mark.parametrize(
    ("body", "links", "plugs"),
    [
        (_twice, (_PLUG, ("JB-X2", "U2-J1", "JB-U2-J1", "JB-X2")), (("-X1", "U1-J1"), ("-X2", "U2-J1"))),
        (_chain, (_PLUG, ("JB-U1-X9", "U2-J1", "JB-U1-U2-J1", "JB-U1-X9")), (("-X1", "U1-J1"), ("-X9", "U2-J1"))),
    ],
    ids=["one board twice", "three units in a chain"],
)
def test_every_nested_mate_touches_its_own_partner(body, links: tuple[tuple[str, str, str, str], ...], plugs: tuple[tuple[str, str], ...]) -> None:
    result = _built(_unit(body.__name__[1:], body))
    _assert_partners(result, *links, inner="1234")
    for plug, header in plugs:
        touching(result, plug, header, marks=False)


@pytest.mark.rule("NAMED")
@pytest.mark.parametrize("_rule", [pytest.param(None, marks=pytest.mark.rule("MATE-PARTNER-REFERENCE"), id="MATE-PARTNER-REFERENCE")])
def test_two_sibling_units_print_the_partner_at_each_pin(_rule: None) -> None:
    _assert_partners(_built(_unit("siblings", _siblings)), ("JB-U1-J1", "JB-U2-J1", "JB-U2-J1", "JB-U1-J1"))


def test_the_connector_list_names_the_mate_of_an_unwired_pin(tmp_path) -> None:
    result = _built(_box("", ""))
    rows = connector_rows_of(result.model, connector_items(result.model))
    assert {(row.designation, pin.marking, pin.mate) for row in rows for pin in row.pins if pin.marking == "1"} == {
        ("-JB-X1", "1", "-JB-U1-J1:1"),
        ("-JB-U1-J1", "1", "-JB-X1:1"),
    }
    fr.write(result, tmp_path / "out", intermediates=tmp_path / "inter")
    assert 'text("-U1-J1:1")' in "".join(page.read_text() for page in (tmp_path / "inter").glob("*.typ"))


def _rail(u: fr.Design) -> _One:
    """Three plug pins on rails and one on a terminal, all mated to the board."""
    plug = u.device("X1", "DEMO-HSG-4F")
    for strip_tag, rail, pins in (("X9", fr.L_PLUS, "1"), ("X8", fr.M, "24")):
        strip = u.terminal_strip(strip_tag, "DEMO-TB-2.5", len(pins), rail=rail, bridged=len(pins) > 1)
        for n, pin in enumerate(pins, 1):
            fr.series(strip[n].outer, plug.x1[int(pin)], wire=(BU, 0.5))
    _wire(u, "X10", plug, "3")
    fr.mate(plug, u.add(_board("1234"), "U1").X)
    return _One(plug)


def _two_mates(u: fr.Design) -> _One:
    plug = u.device("X1", "DEMO-HSG-4F")
    for tag in ("U1", "U2"):
        fr.mate(plug, u.add(_board(""), tag).X)
    return _One(plug)


def test_a_mated_pin_on_a_rail_draws_its_supply_symbol_and_touches_its_partner() -> None:
    result = _built(_unit("rail", _rail))
    _assert_partners(result, _PLUG, inner="1234")
    touching(result, marks=False)
    drawn = {port_designation(result.model, s.port) for s in layout_of(result.model, PowerSymbol).values()}
    pins = {f"-{near}:{k}" for near in ("JB-X1", "JB-U1-J1") for k in "1234"}
    assert drawn & pins == pins - {"-JB-X1:3", "-JB-U1-J1:3"}  # the header's own page draws its symbols


def test_a_connector_on_two_mates_is_refused() -> None:
    expect_codes(_built(_unit("two_mates", _two_mates)), "MATES_DISABLED")


@pytest.mark.rule("STUB-FAR-POSITION")
def test_stubs_nearer_than_two_lines_print_the_place_behind_the_name() -> None:
    """Pins 16 G apart: the box is one line across and holds what print says (R7154). A nested pair touches, so siblings."""
    result = _built(_unit("siblings", _siblings))
    stubs = [m for m in layout_of(result.model, LinkMarker).values() if "-U1-J1:" in marker_text(result.model, None, m)]  # U2's, 16 G apart
    assert stubs
    for stub in stubs:
        text = marker_text(result.model, None, stub)
        assert (text.count("\n"), text.split()[-1][0], stub.width) == (0, "p", 12)
