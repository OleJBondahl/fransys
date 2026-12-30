"""References at a terminal strip's PE net: none lacks room, none stands for a strap or in a second set."""

from typing import Any

import fransys_parts
import pytest
from _drawn_pages import drawn_pages, note
from _factory import built, folded
from _model_build_cover import cabinet_document, layout_trigger_document
from dd_chain_fixtures import markers_in
from fransys_author.design import Design

from fransys_model.kernel import Severity
from fransys_model.layout import DrawingSet, Page, layout_of

_PROJECT: dict[str, Any] = {
    "title": "Marker at port",
    "number": "P-1009",
    "customer": "Example Co",
    "revision": 1,
    "author": "OJB",
}
# (strip, group) of each terminal, in author order; the first is the hub
_PUMPS = (("X1", 1), ("X3", 2), ("X3", 3))  # the hub is beside -X3:1 in the top-level set only
_PAIR = (("X1", 1), ("X3", 2), ("X3", 2))  # -X3:1 and -X3:2 are beside each other in both sets


@folded
def _built(spec: tuple[tuple[str, int], ...], *, pair: bool = False, relays: int = 3, fresh: bool = False, from_release: bool = False):
    """A cabinet unit `+C1` with one boundary terminal per `spec` entry, the first wired to each
    other on the inner side (one PE net). Outer sides run to another location. `relays` relays stand
    in each group. Fourteen terminals on one strip pass a page's width, so the unit's set cuts them. With `pair` the
    second and third terminals are also wired to each other. With `from_release` the unit's own release prints its set."""
    parts = fransys_parts.load("demo_parts")
    d = Design(parts)
    d.project(**_PROJECT)
    d.revision(1, date="2026-09-24", text="First issue", created="XX")
    cab = d.scope("cab").unit("demo-pump-cabinet", revision=1, interface="1", from_release=from_release)
    cab.revision(1, date="2026-01-01", text="First release", created="XX")
    c1 = cab.location("C1", "Cabinet")
    groups = {n: cab.group(f"G{n}", f"Group {n}") for _, n in spec}
    strips = {name: cab.strip(name, at=c1) for name in dict.fromkeys(n for n, _ in spec)}
    terminals = [strips[name].terminal("DEMO-TB-2.5-TWIN", group=groups[n]) for name, n in spec]
    earth, blue = cab.wiring(colour="GNYE", cross_section="2.5"), cab.wiring(colour="BU", cross_section="0.5")
    for other in terminals[1:]:
        earth(terminals[0].inner, other.inner)
    if pair:
        earth(terminals[1].inner, terminals[2].inner)
    outside, field = d.location("EXT", "External"), d.group("FLD", "Field")
    for n, terminal in enumerate(terminals, start=1):  # every outer side runs to another location
        end = d.strip(f"XE{n}", at=outside).terminal("DEMO-TB-2.5", group=field)
        cable = d.cable("DEMO-CBL-4G1.5", designation=f"W{n}", at=outside, group=field)
        cable.core(1, terminal.outer, end.outer)
    for terminal in terminals:
        cab.boundary(terminal)
    for tag, n in enumerate(relays * sorted({n for _, n in spec}), start=1):
        relay = cab.item("DEMO-RLY-2CO-24", designation=f"K{tag}", at=c1, group=groups[n])
        blue(relay.fn("coil").A1, relay.fn("coil").A2)
        for contact, pins in (("co_1", ("11", "14")), ("co_2", ("21", "24"))):  # layout-0112
            blue(getattr(relay.fn(contact), pins[0]), getattr(relay.fn(contact), pins[1]))
    result = built(parts, d.draft(), layout_trigger_document("demo-pump-cabinet"), cabinet_document(outside), fresh=fresh)
    assert not [f for f in result.findings if f.severity is Severity.ERROR]
    return result


@pytest.mark.parametrize(("spec", "pair"), [pytest.param(_PUMPS, False, id="pumps"), pytest.param(_PAIR, True, id="pair")])
def test_every_branch_marker_the_loop_makes_has_room(spec: tuple[tuple[str, int], ...], *, pair: bool) -> None:
    """The strap's tag pair is planned by the cut and reserved by the placement: no REFERENCE_UNPLACED (layout-0508)."""
    codes = [f.code for f in _built(spec, pair=pair).findings]
    assert "REFERENCE_UNPLACED" not in codes
    assert codes.count("CONNECTION_NOT_DRAWN") == 0


@pytest.mark.rule("REFERENCE-SIDE")
@pytest.mark.parametrize(("spec", "pair"), [pytest.param(_PAIR, True, marks=pytest.mark.rule("STRAP-ROOM"), id="STRAP-ROOM")])
def test_a_strap_is_drawn(spec: tuple[tuple[str, int], ...], *, pair: bool) -> None:
    """A wire between two pins of one symbol has a free track beside it, so it is no reference (R7342)."""
    assert "WIRE_AS_REFERENCE" not in [f.code for f in _built(spec, pair=pair).findings]


def _strip(terminals: int) -> tuple[tuple[str, int], ...]:
    """One PE net: the hub -X1:1 and the rest on -X3."""
    return (("X1", 1), *(("X3", 1),) * (terminals - 1))


@pytest.mark.rule("REFERENCE-SIDE")
@pytest.mark.parametrize("terminals", [pytest.param(5, id="one-row"), pytest.param(20, id="several-rows")])
def test_the_cable_set_refers_to_no_wire_the_unit_set_draws(terminals: int) -> None:
    """The unit's own set draws the PE net, so no reference stands in the cable set (R7456)."""
    result = _built(_strip(terminals), relays=0)
    note(result)  # a worker that loaded the folded result ran no build, so the door could not note it
    model = result.model
    pages, sets = layout_of(model, Page), layout_of(model, DrawingSet)
    drawn = drawn_pages(model).items()
    cable = [drawing for page, drawing in drawn if sets[pages[page].drawing_set].location is not None]  # towards the cables' location
    assert cable
    assert [m for drawing in cable for m in markers_in(drawing)] == []


def test_a_unit_its_release_prints_keeps_its_findings() -> None:
    """The wire is drawn in the unit's release: no connection is lost and no set is unprinted (R7456)."""
    codes = [f.code for f in _built(_strip(20), relays=0, from_release=True).findings]
    assert (codes.count("CONNECTION_NOT_DRAWN"), codes.count("UNPRINTED_SET")) == (0, 0)
