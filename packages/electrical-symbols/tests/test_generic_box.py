"""`generic_box`: the labelled-box placeholder as a real toolkit symbol."""

from dataclasses import replace

import pytest
from symdef import Orientation, Port, Reference, Slot, Status, Stretch, Symbol, measure, repeat, stretch
from symdef.boxes import body_box, slot_box
from symdef.geometry import Box, Direction, Point, Polyline
from symdef.lint import lint
from symdef.model import SymbolKind

from electrical_symbols import G_PER_MODULE, GENERIC_BOX_KEY, LIBRARY, box_marking_widths, box_pitch, generic_box, is_connector_marking


def _widths(names: tuple[str, ...]) -> dict[str, int]:
    """Marking widths in G the caller would measure: "longmarking" is 41 G, any other 4 G."""
    return {name: 41 if "longmarking" in name else 4 for name in names}


def _box(names, **kwargs):
    return generic_box(_widths(names), **kwargs)


def test_the_key_is_the_symbol_reference_number():
    symbol = _box(())
    assert symbol.reference.number == GENERIC_BOX_KEY
    assert symbol.kind is SymbolKind.SYMBOL


def test_a_generic_box_without_ports_is_the_minimum_body_and_has_no_ports():
    symbol = _box(())
    assert symbol.ports == ()
    assert body_box(symbol) == Box(Point(-2, -2), Point(2, 2))
    (outline,) = symbol.elements
    assert isinstance(outline, Polyline)
    assert outline.closed is True


def test_three_ports_are_two_pairs_and_a_wider_body():
    """Port i is at x = 2 M x (i // 2): `a`, `b`, `c` sit at (0,-2), (0,2), (2,-2)."""
    symbol = _box(("a", "b", "c"))
    assert [(p.id, p.position, p.direction) for p in symbol.ports] == [
        ("a", Point(0, -2), Direction.N),
        ("b", Point(0, 2), Direction.S),
        ("c", Point(2, -2), Direction.N),
    ]
    assert body_box(symbol) == Box(Point(-2, -2), Point(4, 2))


def test_the_tag_slot_is_where_design_puts_it():
    symbol = _box(())
    (tag,) = symbol.slots
    assert tag.id == "tag"
    assert tag.position == Point(2.5, 0)
    assert tag.side is Direction.E
    assert tag.box == (6, 1)
    assert slot_box(tag) == Box(Point(2.5, -0.5), Point(8.5, 0.5))


def test_the_symbol_is_never_repeated():
    assert _box(("a", "b")).pole_pitch is None


def test_explicit_sides_overrides_the_alternating_rule():
    """`sides` puts every named port where asked, not on the alternating N/S rule."""
    symbol = _box(("a", "b"), sides=("n", "n"))
    assert [port.direction for port in symbol.ports] == [Direction.N, Direction.N]


def test_sides_shorter_than_port_names_raises():
    # `match=r"."` only satisfies ruff's PT011 (a bare `pytest.raises(ValueError)` is "too
    # broad"); it asserts nothing about the message's wording, which is `zip`'s own, an
    # implementation detail this test does not pin.
    with pytest.raises(ValueError, match=r"."):
        _box(("a", "b"), sides=("n",))


def test_a_marking_slot_sits_beside_each_port():
    """One `marking.<port id>` slot per port, E of its wire, just inside the body."""
    symbol = _box(("a", "b", "function.longmarking"))
    markings = symbol.slots[1:]
    assert [marking.id for marking in markings] == ["marking.a", "marking.b", "marking.function.longmarking"]
    # CAN-FAIL: the pole data's `marking.a` at another x or side moves it off its wire; the text sets the width (TEXT-BOX-MEASURED)
    assert [(m.position.x, m.side) for m in markings[:2]] == [(0.25, Direction.E)] * 2
    reach, *_ = _measured(symbol, ("1", "1", "LONGNAME12"))
    assert [(b.max.x - b.min.x) for b in map(reach.get, ("marking.a", "marking.b", "marking.function.longmarking"))] == [5, 5, 51]
    for marking, port in zip(markings, symbol.ports, strict=True):
        assert marking.side is Direction.E
        offset_y = 0.75 if port.direction is Direction.N else -0.75
        assert marking.position == Point(port.position.x + 0.25, port.position.y + offset_y)


def test_pitch_rounds_the_offset_up_not_down():
    """Pitch is `ceil(text_width / 8 + 0.5)` M; "longmarking" (41 G) needs 6 M, not 5."""
    # CAN-FAIL: generic_box.py `_pitch`: `math.ceil` -> `math.floor` (5 M) fails the box width
    symbol = _box(("function.longmarking",))
    assert body_box(symbol) == Box(Point(-2, -2), Point(10, 2))


def test_offsets_set_each_ports_x_and_the_body_ends_one_pitch_past_the_last():
    """model-0129: `offsets` (M) replace the pitch; the body covers the farthest port."""
    # UNDO: generic_box.py `x=offsets[i]` -> the pitch rule: the ports stand at 0 and 2
    symbol = _box(("a", "b"), sides=("n", "n"), offsets=(0, 10))
    assert [port.position.x for port in symbol.ports] == [0, 10]
    assert body_box(symbol).max.x == 12


def test_offsets_of_the_wrong_length_raise():
    with pytest.raises(ValueError, match=r"offsets"):
        _box(("a", "b"), sides=("n", "n"), offsets=(0,))


def test_no_offsets_leaves_the_default_box_as_it_was():
    assert _box(("a", "b", "c")) == _box(("a", "b", "c"), offsets=())


def test_a_side_other_than_the_four_raises():
    """A side is n, s, e or w; any other is refused, never drawn south."""
    with pytest.raises(ValueError, match="got 'x'"):
        _box(("a", "b"), sides=("n", "x"))


_FOUR = (("a", "b", "c", "d", "e", "f"), ("n", "s", "e", "w", "e", "w"))


def _gap(one: Box, other: Box) -> float:
    """The clear distance between two boxes along the axis they are furthest apart on."""
    return max(other.min.x - one.max.x, one.min.x - other.max.x, other.min.y - one.max.y, one.min.y - other.max.y)


def test_a_four_sided_box_holds_adjacent_side_markings_one_text_height_apart():
    """R4194: the body grows so an N or S marking and an E or W marking clear by one text height (1 M)."""
    # CAN-FAIL: `_side_start` returns half a pitch when mixed: the first E or W marking stands 0.25 M below the N marking
    names, sides = _FOUR
    symbol = _box(names, sides=sides)
    marks = {s.id.removeprefix("marking."): slot_box(s) for s in symbol.slots[1:]}
    for flat in "ab":
        for side in "cdef":
            assert _gap(marks[flat], marks[side]) >= 1
    top = body_box(symbol).min.y
    assert {p.id: p.position.y - top for p in symbol.ports if p.id in "cd"} == {"c": 3.0, "d": 3.0}


def test_the_tag_of_a_four_sided_box_stands_off_the_top_left_corner_not_over_the_north_lanes():
    names, sides = _FOUR
    symbol = _box(names, sides=sides)
    tag = symbol.slots[0]
    assert (tag.side, tag.position) == (Direction.W, Point(-2, body_box(symbol).min.y - 0.5))
    assert slot_box(tag).max.x <= body_box(symbol).min.x


@pytest.mark.parametrize("orient", list(Orientation))
@pytest.mark.parametrize("sides", [("n", "s", "e", "w"), ("n", "e", "w", "w"), ("s", "s", "e", "w")])
def test_a_four_sided_box_lints_without_error_at_each_orient(orient, sides):
    symbol = _box(("a", "b", "c", "d"), sides=sides)
    assert [f for f in lint(symbol) if f.severity.value == "error" and f.orientation in (None, orient)] == []


def test_a_box_of_east_and_west_ports_only_stands_ports_on_its_side_edges():
    """Part A: W ports on the left edge, E on the right, one every 2 M down; tag above, markings inside."""
    # CAN-FAIL: re-adding the n/s-only guard in `_ports` makes this box raise
    symbol = _box(("a", "b", "c", "d"), sides=("w", "e", "w", "e"))
    assert [(p.id, p.position, p.direction) for p in symbol.ports] == [
        ("a", Point(-2, -2 + 1), Direction.W),
        ("b", Point(2, -2 + 1), Direction.E),
        ("c", Point(-2, -2 + 3), Direction.W),
        ("d", Point(2, -2 + 3), Direction.E),
    ]
    assert body_box(symbol) == Box(Point(-2, -2), Point(2, 2))
    tag = symbol.slots[0]
    assert (tag.id, tag.side, tag.position) == ("tag", Direction.N, Point(0, -2.5))
    marks = {m.id: m for m in symbol.slots[1:]}
    assert (marks["marking.a"].side, marks["marking.a"].position) == (Direction.E, Point(-1.75, -1))
    assert (marks["marking.b"].side, marks["marking.b"].position) == (Direction.W, Point(1.75, -1))


def test_a_tall_east_west_box_grows_to_hold_its_rows():
    symbol = _box(tuple("abcdef"), sides=("w",) * 6)
    assert body_box(symbol).max.y - body_box(symbol).min.y == 12
    assert [p.position.y for p in symbol.ports] == [-5, -3, -1, 1, 3, 5]


@pytest.mark.parametrize("orient", list(Orientation))
def test_an_east_west_box_lints_without_error_at_each_orient(orient):
    symbol = _box(("a", "b", "c", "d"), sides=("w", "e", "w", "e"))
    assert [f for f in lint(symbol) if f.severity.value == "error" and f.orientation in (None, orient)] == []


@pytest.mark.parametrize("count", [8, 9, 16])
def test_the_kth_north_and_south_pin_of_a_half_split_box_share_one_x(count: int):
    """BOX-SIDES D: the half split (first half N, rest S) puts pin k over pin k at one pitch."""
    names = tuple(f"p{i:02d}" for i in range(count))
    north = (count + 1) // 2
    sides = ("n",) * north + ("s",) * (count - north)
    symbol = _box(names, sides=sides)
    x = {port.id: port.position.x for port in symbol.ports}
    over, under = names[:north], names[north:]
    assert [x[a] for a in over[: len(under)]] == [x[b] for b in under]
    assert x[names[1]] - x[names[0]] == box_pitch(tuple(_widths(names).values()))


def test_box_marking_widths_are_symdefs_widths_rounded_up_to_the_grid():
    """Pinned to symdef's answer in the library font (CC1): ceil of the 1 M wide marking in G."""
    from electrical_symbols import LIBRARY, box_marking_widths

    assert box_marking_widths(LIBRARY, ["1", "A1", "PE", "LONGNAME", "13"]) == (5, 10, 9, 42, 10)


def test_turned_markings_stand_beside_their_wires_inside_a_body_that_holds_them():
    """R2069: a turned slot is 1 M wide and as long as its text, from its edge; the pitch is 2 M and the body holds one from each edge."""
    # CAN-FAIL: generic_box.py `_height` returns 4 M when turned: the body is shorter than the long slot's 5.25 M
    symbol = generic_box(_widths(("function.longmarking", "b")), turn=True)
    long, short = symbol.slots[1:]
    assert (long.turn, long.side, long.box) == (True, Direction.S, (1.0, 41 / 8))
    assert (short.turn, short.side) == (True, Direction.N)
    top, bottom = body_box(symbol).min.y, body_box(symbol).max.y
    assert (long.position, short.position) == (Point(0.75, top + 0.25), Point(0.75, bottom - 0.25))
    assert body_box(symbol).max.y - body_box(symbol).min.y >= 2 * long.box[1]
    assert [p.position.x for p in symbol.ports] == [0.0, 0.0]
    assert [p.position.x for p in generic_box(dict.fromkeys("abcd", 41), turn=True).ports] == [0.0, 0.0, 2.0, 2.0]


def _before(widths: tuple[int, ...]):
    """The box as it was built before the pole data: ports one pole apart, each marking as wide as its measured text (set per slot)."""
    slot = lambda id_, y, w: Slot(f"marking.{id_}", Point(0.25, y), Direction.E, (w / G_PER_MODULE, 1.0))  # noqa: E731 -- a one-line positional closure used twice below
    pole = Symbol(
        "pole",
        SymbolKind.SYMBOL,
        Status.UNVERIFIED,
        Reference("generic", "pole"),
        (),
        pole_pitch=int(box_pitch(widths)),
        ports=(Port("a", Point(0, -2), Direction.N), Port("b", Point(0, 2), Direction.S)),
        slots=(slot("a", -1.25, 0), slot("b", 1.25, 0)),
    )
    frame = Symbol(
        "frame",
        SymbolKind.SYMBOL,
        Status.UNVERIFIED,
        Reference("generic", "frame"),
        stretch=(Stretch("x", 0),),
        elements=(Polyline((Point(-2, -2), Point(2, -2), Point(2, 2), Point(-2, 2)), closed=True),),
        slots=(Slot("tag", Point(2.5, 0), Direction.E, (6.0, 1.0)),),
    )
    count = (len(widths) + 1) // 2
    ports = repeat(pole, count, port_format="{port}{k}")
    body = stretch(frame, "x", max(4, box_pitch(widths) * (count + 1)))
    marks = [replace(s, box=(w / G_PER_MODULE, 1.0)) for s, w in zip(ports.slots, widths, strict=True)]
    return replace(body, ports=ports.ports[: len(widths)], slots=(*body.slots, *marks))


def _measured(symbol: Symbol, marks: tuple[str, ...]):
    """What layout reads: the marking slots measured around their texts, and the keep-out (TEXT-BOX-MEASURED)."""
    names = [p.id for p in symbol.ports]
    found = measure(symbol, Orientation.R0, LIBRARY, {f"marking.{n}": m for n, m in zip(names, marks, strict=True) if m}, 1.0)
    return found.slots, found.keepout, [(s.id, s.position, s.side) for s in symbol.slots if s.id == "tag"]


@pytest.mark.parametrize("marks", [("1", "A1"), ("1", "A1", "PE", "13"), ("1", "A1", "LONGNAME12", "13"), ("1", "", "PE", "")])
def test_the_pole_data_gives_the_ports_tag_slots_and_keepout_the_box_had_before(marks):
    """CAN-FAIL: a pole pitch off `box_pitch`, an id not the caller's, or a marking read off the wrong pole moves one of the five."""
    names = tuple(f"p{i}" for i in range(len(marks)))
    widths = box_marking_widths(LIBRARY, marks)
    made = generic_box(dict(zip(names, widths, strict=True)))
    before = _before(widths)
    assert [p.id for p in made.ports] == list(names)
    assert [(p.position, p.direction) for p in made.ports] == [(p.position, p.direction) for p in before.ports]
    renamed = replace(
        before,
        ports=made.ports,
        slots=tuple(replace(s, id=f"marking.{n}") if s.id != "tag" else s for s, n in zip(before.slots, ("tag", *names), strict=True)),
    )
    assert _measured(made, marks) == _measured(renamed, marks)
    assert body_box(made) == body_box(before)


def _marked(names, **kwargs):
    """`_box` with each name read as its pin's marking, as both callers read it."""
    return _box(names, connectors=frozenset(filter(is_connector_marking, names)), **kwargs)


@pytest.mark.rule("PIN-PITCH-OWN")
@pytest.mark.parametrize(
    ("names", "kwargs", "xs", "right"),
    [
        (("-X1:longmarking", "s0", "n1", "s1", "e", "w"), {"sides": tuple("nsnsew")}, (0, 0, 6, 6, 8, -2), 8),
        (("n0", "s0", "-X1:longmarking", "s1"), {}, (0, 0, 2, 2), 12),
        (("longmarking", "s0", "n1", "-X1:1"), {}, (0, 0, 6, 6), 16),
        (("-X1:longmarking", "s0"), {"offsets": (0, 2)}, (0, 2), 6),
        (("-X1:longmarking", "s0"), {"turn": True}, (0, 0), 2),
    ],
    ids=["connector first, with side pins", "connector last", "ordinary pitch holds", "connector at an offset", "turned"],
)
def test_only_a_connector_pin_takes_more_than_the_box_pitch(names, kwargs, xs, right):
    symbol = _marked(names, **kwargs)
    assert tuple(p.position.x for p in symbol.ports) == xs
    assert body_box(symbol).max.x == right


@pytest.mark.rule("PIN-PITCH-OWN")
@pytest.mark.parametrize("long", ["-longmarking", "longmarking:1"])
def test_a_box_without_a_connector_pin_is_the_same_box(long):
    """Neither a leading dash nor a colon alone names a connector: the long marking sets the whole box's pitch."""
    names = (long, "-", "L/+")
    symbol = _marked(names)
    assert [p.position.x for p in symbol.ports] == [0, 0, 6]
    assert body_box(symbol).max.x == 16


@pytest.mark.rule("PIN-PITCH-OWN")
def test_an_uneven_box_puts_each_marking_where_the_pole_data_does():
    """Position and side match the poled slot; the width is the measured text, as on every box off the pole path."""
    names = ("a", "b", "-X1:longmarking", "d", "e")
    poled, uneven = _box(("a", "b")), _marked(names)
    at = {s.id: (s.position, s.side) for s in uneven.slots}
    assert [at[s.id] for s in poled.slots[1:]] == [(s.position, s.side) for s in poled.slots[1:]]
