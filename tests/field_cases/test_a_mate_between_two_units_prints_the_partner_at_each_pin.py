"""Field case: `fr.mate` between two units builds, and each mated pin prints its partner as a reference (R6580).

A container unit `JB` holds the plug `X1`; the nested unit `U1` holds the header `J1`. Before R6580 every mate was refused."""

from typing import NamedTuple

import fransys as fr
import pytest
from _expected_codes import expect_codes
from _model_build_cover import unit_document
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


def _assert_partners(result: fr.BuildResult, *links: tuple[str, str, str, str]) -> None:
    """Each pin of each mated link prints its partner, and no other connector's pin; the arrow glyph follows the flag."""
    assert [f.code for f in result.findings if f.severity is not fr.Severity.INFO] == []
    markers = layout_of(result.model, LinkMarker).values()
    drawn = {(port_designation(result.model, m.port), marker_text(result.model, m)) for m in markers}
    for one, one_text, other, other_text in links:
        for near, text in ((one, one_text), (other, other_text)):
            for k in "1234":
                texts = {t.split(" ", 1)[1] for port, t in drawn if port == f"-{near}:{k}" and ("J1:" in t or "-JB-X" in t or "X9:" in t)}
                assert texts == {f"-{text}:{k}"}


@pytest.mark.rule("NAMED")
@pytest.mark.parametrize("_rule", [pytest.param(None, marks=pytest.mark.rule("MATE-PARTNER-REFERENCE"), id="MATE-PARTNER-REFERENCE")])
@pytest.mark.parametrize(("plug", "header"), [("1234", "1234"), ("", "1234"), ("", ""), ("1234", ""), ("12", "1234")])
def test_each_mated_pin_prints_its_partner_pin(_rule: None, plug: str, header: str) -> None:
    _assert_partners(_built(_box(plug, header)), _PLUG)


def test_an_earthed_mated_pin_builds_and_prints_its_partner() -> None:
    _assert_partners(_built(_box("12", "1234", earthed=True)), _PLUG)


@pytest.mark.parametrize(
    ("body", "links"),
    [
        (_twice, (_PLUG, ("JB-X2", "U2-J1", "JB-U2-J1", "JB-X2"))),
        (_chain, (_PLUG, ("JB-U1-X9", "U2-J1", "JB-U1-U2-J1", "JB-U1-X9"))),
        (_siblings, (("JB-U1-J1", "JB-U2-J1", "JB-U2-J1", "JB-U1-J1"),)),
    ],
    ids=["one board twice", "three units in a chain", "two sibling units"],
)
def test_every_link_names_its_own_partner(body, links: tuple[tuple[str, str, str, str], ...]) -> None:
    _assert_partners(_built(_unit(body.__name__[1:], body)), *links)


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


def test_a_mated_pin_on_a_rail_draws_its_supply_symbol_and_prints_its_partner() -> None:
    result = _built(_unit("rail", _rail))
    _assert_partners(result, _PLUG)
    drawn = {port_designation(result.model, s.port) for s in layout_of(result.model, PowerSymbol).values()}
    pins = {f"-{near}:{k}" for near in ("JB-X1", "JB-U1-J1") for k in "1234"}
    assert drawn & pins == pins - {"-JB-X1:3", "-JB-U1-J1:3"}


def test_a_connector_on_two_mates_is_refused() -> None:
    expect_codes(_built(_unit("two_mates", _two_mates)), "MATES_DISABLED")
