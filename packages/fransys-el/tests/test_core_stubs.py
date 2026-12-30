"""A lone core marker (a stub) is an off stub whose far end is a conductor's (CORE-TEXTS C).

w07 (a cabinet of lamps on a board's connectors, nested units) is built once for every check. The
lone markers are those of every drawing set's own solve: a set stubs the nets it cuts (R468 U1).
"""
# CONNECTION_NOT_DRAWN 10 per default-salt build set (MATES-DISABLED): mated, harness or board-unit input, refused for now (R1216).

from dataclasses import replace
from typing import TYPE_CHECKING, cast

import pytest
from conventions_fixtures import TINTS, house
from fransys_el import build_fitted, lay_out_drawn, symbol_kit
from fransys_el.placement_env import make_env
from fransys_el.placement_ids import pin_ports
from fransys_el.placement_markers import facing_views, marker_boxes_value, tag_boxes_value
from fransys_el.placement_options import options
from fransys_el.placement_syms import strip_tags
from fransys_el.placement_views import marker_boxes
from fransys_el.read_markers import drawn_marker
from fransys_el.restrict import restriction
from fransys_el.scopes import bare_pins, drawing_scopes, sym_units
from fransys_el.write_stubs import far_port
from kit_instances import INSTANCES

from electrical_symbols import (
    LIBRARY,
    MARKER_FACING,
    MARKER_SLOT,
    MARKER_TURN_FACING,
)
from fransys_layout.core import Box, PinRef, solve, stub_bundles
from fransys_layout.symbols import library_symbol, marker_rule
from fransys_model.derive import build_indexes, conductor_ends, inner_wires, port_function
from fransys_model.derive.drawing_text import marker_text
from fransys_model.kernel import ModelError
from fransys_model.layout import LinkMarker, Side, StarKind, layout_of
from fransys_model.vocab.tables import terminals

if TYPE_CHECKING:
    from fransys_layout.core import Orientation

_CORE = ("layout", "core", "link_marker")


def _solved(model, kit, scope, part, chosen):
    """One set's own solve, with the marker boxes `lay_out` fits to its pins (a lead moves them)."""
    pins = [PinRef(s.id, p.id) for s in part.symbols for p in s.pins]
    boxes, lines, table = marker_boxes_value(model, kit, (scope.of_unit, LIBRARY, frozenset()), pins, stub_bundles(part))
    turned = facing_views()
    tag_lines, tag_table = tag_boxes_value(model, kit, (scope.of_unit, LIBRARY), max((len(n.pins) for n in part.nets), default=2))
    return solve(
        part,
        replace(
            chosen,
            marker_boxes=boxes,
            stub_lines=lines,
            stub_table=table,
            tag_lines=tag_lines,
            tag_table=tag_table,
            marker_vertical=turned,
        ),
    )


@pytest.fixture(scope="module")
def built():
    model = INSTANCES["w07"]()
    kit = symbol_kit(model, LIBRARY)
    conventions = house()
    kit, (problem, _), sets = build_fitted(model, kit, conventions, LIBRARY)
    bare = bare_pins(model, kit)
    chosen = options(conventions, LIBRARY)
    tags = strip_tags(make_env(model, kit, conventions, LIBRARY))
    units = sym_units(model, kit)
    of_pin = {port: pin for pin, ports in pin_ports(model, kit).items() for port in ports}
    inner = {one: {of_pin[p] for g in inner_wires(model, one.of_unit) for p in g if p in of_pin} for one in drawing_scopes(model, kit)}
    parts = [
        (one, restriction(problem, one, bare, options=conventions.options, tags=tags, units=units, inner=pins).problem) for one, pins in inner.items()
    ]
    core = [_solved(model, kit, one, part, chosen) for one, part in parts]
    written, *_ = lay_out_drawn(model, kit, sets, conventions, LIBRARY)
    stubs = [m for m in layout_of(written, LinkMarker).values() if m.key[:3] == _CORE and m.key[3] == "stub"]
    return model, core, written, stubs


def test_every_lone_core_marker_is_one_off_stub_record(built) -> None:
    _, core, _, stubs = built
    lone = [m for c in core for m in c.annotations.markers if str(m.kind) == "stub"]
    assert len(lone) > 0
    assert len(stubs) == len(lone)
    assert {s.star for s in stubs} == {StarKind.OFF}
    assert all(s.partner == s.id for s in stubs)


def test_a_stub_names_a_conductors_far_end_prints_an_arrow_and_is_drawn_as_a_marker_with_its_text(built) -> None:
    model, _, written, stubs = built
    for stub in stubs:
        at_port = build_indexes(model).conductors_by_port[stub.port]
        assert any(stub.far in conductor_ends(model, c) for c in at_port)
        assert stub.far != stub.port
        text = marker_text(written, None, stub)
        assert "←" in text or "→" in text
        assert ":" in text
        assert dict(drawn_marker(written, stub, LIBRARY, TINTS, None).slots)[MARKER_SLOT] == text


def test_every_listed_pair_of_a_stub_is_a_conductor_at_its_own_port(built) -> None:
    """BUNDLE (R1319): the pairs a stub lists, the first its own, each name a conductor that leaves the pair's port."""
    model, _, _, stubs = built
    assert all(s.pairs[0].port == s.port and s.pairs[0].far == s.far for s in stubs)
    for pair in (p for s in stubs for p in s.pairs):
        assert any(pair.far in conductor_ends(model, c) for c in build_indexes(model).conductors_by_port[pair.port])


def test_a_port_no_conductor_leaves_is_refused_not_guessed() -> None:
    model = INSTANCES["p02"]()
    wired = set(build_indexes(model).conductors_by_port)
    wired_functions = {port_function(model, p) for p in wired}
    free = next(p for p in terminals(model) if port_function(model, p) not in wired_functions)
    with pytest.raises(ModelError, match="no conductor leaves its pin"):
        far_port(model, [free])


# ROOM-BY-MODEL (R7455): the box drawn is that of the printed text; the record's size is the room kept.
@pytest.mark.parametrize("side", list(Side))
def test_a_one_line_stub_in_a_two_line_room_is_drawn_at_its_text_inside_the_room(built, side: Side) -> None:
    written, _, _, stubs = built
    stub = next(s for s in stubs if len(s.pairs) == 1 and "\n" not in marker_text(written, None, s))
    text, along = marker_text(written, None, stub), side.name in MARKER_TURN_FACING
    room = marker_boxes(LIBRARY, f"{text}\n{text}")[cast("Orientation", MARKER_FACING[side.name])]
    record = replace(stub, facing=side, width=room.w, height=room.h)
    drawn = drawn_marker(written, record, LIBRARY, TINTS, None)
    kept = marker_rule(library_symbol(LIBRARY, drawn.key), drawn.orient, (room.w, room.h), LIBRARY, along=along)[1]
    out, left, top = cast("Box", drawn.outline), record.x + kept.x, record.y + kept.y
    assert (drawn.x, drawn.y, out.w * out.h < kept.w * kept.h) == (record.x, record.y, True)  # the tip stays
    assert left <= out.x <= out.x + out.w <= left + kept.w
    assert top <= out.y <= out.y + out.h <= top + kept.h
    two = drawn_marker(written, replace(record, pairs=stub.pairs * 2), LIBRARY, TINTS, None)
    assert two.outline == drawn.outline  # two conductors on one pin, one line of text: one line high
