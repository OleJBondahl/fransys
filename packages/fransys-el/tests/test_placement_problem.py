"""`build`: the problem round-trips, is repeatable, and names only symbols it draws."""

import dataclasses
import os
import subprocess
import sys

import pytest
from conventions_fixtures import house
from fransys_el import ProblemError, build_fitted, placement_syms, placement_where
from fransys_el.kit_keys import PickKey, function_of
from fransys_el.placement_annexes import _ladder, corner_spot, label_annexes, turned_size
from fransys_el.placement_env import make_env
from fransys_el.placement_ids import symbol_key
from fransys_el.placement_syms import strip_tags, syms_of
from fransys_el.placement_where import where_room
from fransys_el.restrict import restriction
from fransys_el.scopes import drawing_scopes, sym_units
from hypothesis import given
from hypothesis import strategies as st
from placement_fixtures import demo_model, fixture_codes, kit_for, planted_model, sid
from symdef import from_divisions, text_footprint

from electrical_symbols import LIBRARY
from fransys_layout.core import PlacementProblem, Size, Spot, from_plain, to_plain
from fransys_layout.symbols import text_width_g
from fransys_model.derive import function_role, port_designation, position_room, run_point_text, tag_text, where_targets
from fransys_model.derive.order import functions_in_order
from fransys_model.layout import sheet_for
from fransys_model.vocab import PageKind, terminals
lazy from fransys_model.kernel import Model


@pytest.fixture(scope="module")
def planted() -> tuple[Model, PlacementProblem]:
    """The all-features planted model and its problem, built once for the module."""
    model = planted_model()
    return model, build_fitted(model, kit_for(model), house(), LIBRARY)[1][0]


@pytest.fixture(scope="module")
def demo() -> PlacementProblem:
    """The demo model's problem, built once for the module."""
    model = demo_model()
    return build_fitted(model, kit_for(model), house(), LIBRARY)[1][0]


def test_round_trip_demo(demo: PlacementProblem) -> None:
    """The demo problem survives `to_plain` and `from_plain` unchanged."""
    assert from_plain(PlacementProblem, to_plain(demo)) == demo


def test_round_trip_planted_all_features(planted: tuple[Model, PlacementProblem]) -> None:
    """The all-features planted problem survives `to_plain` and `from_plain` unchanged."""
    _, problem = planted
    assert from_plain(PlacementProblem, to_plain(problem)) == problem


def test_build_twice_gives_equal_problems(planted: tuple[Model, PlacementProblem]) -> None:
    """Building the same model twice gives equal problems."""
    model, problem = planted
    assert build_fitted(model, kit_for(model), house(), LIBRARY)[1][0] == problem


def test_authoring_order_does_not_change_problem(planted: tuple[Model, PlacementProblem]) -> None:
    """The same design authored in reverse order gives an equal problem."""
    _, problem = planted
    model = planted_model(reverse=True)
    assert build_fitted(model, kit_for(model), house(), LIBRARY)[1][0] == problem


def test_every_net_pin_names_a_pin_of_a_symbol(planted: tuple[Model, PlacementProblem]) -> None:
    """Each pin of each net names a symbol of the problem and one of that symbol's pins."""
    _, problem = planted
    assert problem.nets
    pins_of = {s.id: {p.id for p in s.pins} for s in problem.symbols}
    for net in problem.nets:
        for ref in net.pins:
            assert ref.sym in pins_of
            assert ref.pin in pins_of[ref.sym]


def test_symbols_keep_the_kit_order(planted: tuple[Model, PlacementProblem]) -> None:
    """The symbols come in function order (model-0396); `syms_of` sorts nowhere (R349); loose ones drop."""
    model, problem = planted
    env = make_env(model, kit_for(model), house(), LIBRARY)
    ids = [s.id for s in problem.symbols]
    assert len(ids) > 1
    kept = set(ids)
    assert ids == [i for i in (env.ids[lead] for lead in functions_in_order(model, env.kit)) if i in kept]


def test_strip_terminals_carry_row_fields_and_two_pin_sensor_does_not(planted: tuple[Model, PlacementProblem]) -> None:
    """Closest honest T4 check: row fields follow the strip, not the symbol kind.

    No fixture swaps a terminal's kind for a two-pin device with the same geometry, so this
    compares the row fields of a strip terminal with a two-pin generic box that is no strip.
    """
    model, problem = planted
    by_id = {s.id: s for s in problem.symbols}
    terminal = by_id[sid(model, "1.terminal")]
    sensor = by_id[sid(model, "B1.sig")]
    assert len(sensor.pins) == 2
    assert terminal.row_group is not None
    assert terminal.row_footprint is not None
    assert sensor.row_group is None
    assert sensor.row_footprint is None


def test_missing_pick_raises_problem_with_fix(planted: tuple[Model, PlacementProblem]) -> None:
    """A kit with one function's pick removed makes `build` raise `ProblemError`."""
    model, _ = planted
    kit = kit_for(model)
    lead = _pin_of(model, "-U1-X1:1")  # a wired pin: a spare one needs no pick
    partial = frozendict({f: pick for f, pick in kit.items() if f != lead})
    with pytest.raises(ProblemError) as info:
        build_fitted(model, partial, house(), LIBRARY)
    assert info.value.fix
    own = [p for p, r in terminals(model).items() if r.function == lead]
    assert any(info.value.subject == f"port {port_designation(model, p)}" for p in own)


def test_a_terminals_where_room_is_its_own_and_one_digit_wider_per_page_digit(planted: tuple[Model, PlacementProblem]) -> None:
    """No document-wide line remains (R1883): the room is per terminal, one line per other `where_targets` entry, its page number `digits` long."""
    model, _ = planted
    env = make_env(model, kit_for(model), house(), LIBRARY)
    assert not hasattr(env, "where")
    pin = function_of(model, _pin_of(model))
    one, two = where_room(env, pin), where_room(env, pin, 2)
    assert one.count("\n") == len(where_targets(model, pin)) - 1 >= 1
    assert two.count("\n") == one.count("\n")
    assert len(two.splitlines()[1]) == len(one.splitlines()[1]) + 1  # a digit more, no more
    assert (
        where_room(
            env, function_of(model, next(k for k in env.owner if k != _pin_of(model) and not function_role(model, function_of(model, k)).terminal))
        )
        == ""
    )


def test_a_terminal_with_a_where_room_holds_its_label_again_per_extra_page_digit(planted: tuple[Model, PlacementProblem]) -> None:
    """`Sym.wider` is the label at 2, 3, ... digits, growing; a symbol with no room holds none (R1883)."""
    model, _ = planted
    env = make_env(model, kit_for(model), house(), LIBRARY)
    found = {s.id: s for s in syms_of(env)}
    pin = found[symbol_key(model, _pin_of(model))]
    widths = [pin.labels[""].w, *(w[""].w for w in pin.wider)]
    assert len(pin.wider) == house().options.where_digit_rounds
    assert widths == sorted(set(widths))
    assert all(not s.wider for s in found.values() if s.row_group is None)


def _pin_of(model: Model, text: str = "-U1-X1:2") -> PickKey:
    """The kit key of the terminal whose full designation is `text` (a drawing prints its point only, STRIP-TAG-ONCE)."""
    return next(f for f in kit_for(model) if tag_text(model, function_of(model, f)) == text)


def _label_of_pin(model: Model) -> tuple[Size, float, str]:
    """The label size of the pin `-U1-X1:2` over `model`, the cap height in mm, and its where room."""
    env = make_env(model, kit_for(model), house(), LIBRARY)
    pin = _pin_of(model)
    label = next(s.labels[""] for s in syms_of(env) if s.id == symbol_key(model, pin))
    cap = from_divisions(LIBRARY.grid, house().text_height) * LIBRARY.font.cap_height / LIBRARY.font.units_per_em * LIBRARY.grid.module_mm
    return label, cap, where_room(env, function_of(model, pin))


def test_a_tag_with_where_lines_is_measured_as_the_block_of_its_lines(planted: tuple[Model, PlacementProblem]) -> None:
    """The tag and its where line are one block: the widest line wide, two lines tall, not the sum of both widths by one line."""
    label, cap, room = _label_of_pin(planted[0])
    assert room
    point = run_point_text(planted[0], function_of(planted[0], _pin_of(planted[0])))
    assert label == Size(*text_footprint(LIBRARY.font, point + room, cap, LIBRARY.grid))  # the point, the strip tag is the run's (STRIP-TAG-ONCE)
    assert label.h > text_footprint(LIBRARY.font, point, cap, LIBRARY.grid)[1]


def test_a_tag_in_a_unit_scoped_set_is_measured_as_that_set_prints_it(monkeypatch: pytest.MonkeyPatch) -> None:
    """KI-734 (GAP-FLIP-734 in tests/gap_flip_other.toml): `-U1-X1` prints `-X1` in its unit's set: its run tag there has that width."""
    monkeypatch.setattr(placement_syms, "where_room", lambda *_: "")
    model = planted_model(fresh=True)
    kit = kit_for(model)
    problem = build_fitted(model, kit, house(), LIBRARY)[1][0]
    tags = strip_tags(make_env(model, kit, house(), LIBRARY))
    scopes = drawing_scopes(model, kit)
    pin = _pin_of(model)
    scope = next(s for s in scopes if s.of_unit is not None and symbol_key(model, pin) in s.symbols)
    strip = next(sym.row_group for sym in problem.symbols if sym.id == symbol_key(model, pin))
    label = next(
        a.size
        for a in restriction(problem, scope, scopes=scopes, options=house().options, tags=tags, units=sym_units(model, kit), inner=()).problem.annexes
        if a.owner == strip
    )
    cap = from_divisions(LIBRARY.grid, house().text_height) * LIBRARY.font.cap_height / LIBRARY.font.units_per_em * LIBRARY.grid.module_mm
    assert label.w == text_footprint(LIBRARY.font, "-X1", cap, LIBRARY.grid)[0]


def test_a_symbol_with_no_tag_slot_has_a_zero_label_in_every_set_that_draws_it(planted: tuple[Model, PlacementProblem]) -> None:
    """`Sym.labels` holds every scope key the sets use, so `label_annexes` of a unit's set never misses a zero-label symbol."""
    env = make_env(planted[0], kit_for(planted[0]), house(), LIBRARY)
    got = placement_syms._labels(env, None, None, Size(0, 0), {"U1": "-X1:2"})  # ty: ignore[invalid-argument-type] a zero label reads neither
    assert got == {"": Size(0, 0), "U1": Size(0, 0)}


def test_a_strip_named_like_a_symbol_is_refused_naming_the_strip(planted: tuple[Model, PlacementProblem]) -> None:
    """The strip owns its template annex and a symbol its own: one id space, so a clash raises."""
    sym = planted[1].symbols[0]
    with pytest.raises(ProblemError, match=sym.id):
        label_annexes((dataclasses.replace(sym, row_group=sym.id),), house().options, "", {sym.id: {"": Size(8, 8)}})


@pytest.mark.rule("LABEL-LADDER")
def test_a_strip_terminals_ladder_has_a_rung_a_label_height_out_at_each_corner_after_the_twelve(planted: tuple[Model, PlacementProblem]) -> None:
    """R4008: the tags of terminals one pitch apart must not share a row, so a strip member has a rung one label height out at each corner."""
    options, sym = house().options, planted[1].symbols[0]
    label = Size(43, 16)
    assert label.h != options.wiring_grid
    member = dataclasses.replace(sym, labels={"": label}, row_group="S", far_rung=True)
    plain = dataclasses.replace(sym, labels={"": label}, row_group=None, far_rung=False)
    (in_strip, _), (alone,) = label_annexes((member,), options, "", {"S": {"": label}}), label_annexes((plain,), options, "", {})
    for annex, kept, extra in ((in_strip, 14, 4), (alone, 22, 0)):  # two column rungs; a device adds the corners above and below (R6643)
        for spots in annex.spots.values():
            assert len(spots) == kept + extra
            assert [s.name for s in spots[12 : 12 + extra]] == list(options.corner_order)[:extra]
            assert [s.clear - spots[0].clear for s in spots[12 : 12 + extra]] == [label.h] * extra
            if extra:  # the strip's twelve earlier rungs: corners above and below, the turned pair after the second, centred, upright
                assert [(s.name, s.turned) for s in spots[:12]] == [
                    (n, t) for n, t in (("TL", 0), ("BL", 0), ("TL", 1), ("TR", 0), ("BR", 0)) for _ in (0, 1)
                ] + [("TL", True), ("TR", False)]
                assert spots[:4] + spots[6:10] == tuple(corner_spot(c, s, label, options.label_gap + s) for c in options.corner_order for s in (0, 8))


CLASH = (
    "from types import SimpleNamespace as S; from fransys_el.placement_annexes import label_annexes; n = 'abcde'; "
    "label_annexes([S(id=c, row_group=c) for c in n], None, '', {c: {} for c in n})"
)


def test_the_clash_a_refusal_names_is_the_first_symbol_under_two_hash_seeds() -> None:
    """SEED-ORDER R3392: the clash named is the first in the symbols' order, never a pick from a set (str hashes are seeded)."""
    for seed in ("1", "3"):
        run = subprocess.run([sys.executable, "-c", CLASH], env={**os.environ, "PYTHONHASHSEED": seed}, capture_output=True, text=True, check=False)  # noqa: S603 -- own interpreter
        assert "strip a" in run.stderr


def test_a_where_line_is_never_wider_than_its_reserve(planted: tuple[Model, PlacementProblem]) -> None:
    """TP5: the reserve line is at least the widest position text any frame cell and digit prints, measured as the drawing measures it."""
    model, _ = planted
    env = make_env(model, kit_for(model), house(), LIBRARY)
    reserve = where_room(env, function_of(model, _pin_of(model))).splitlines()[1]
    sheets = [sheet_for(model, kind) for kind in PageKind]
    columns, rows = max(s.frame_columns for s in sheets), max(s.frame_rows for s in sheets)
    width = lambda text: text_width_g(LIBRARY.font, text, height=house().text_height)  # noqa: E731 -- one measure, both sides
    printed = (position_room(model, 1, (columns, r), d) for r in range(1, rows + 1) for d in "123456789")
    assert width(reserve) >= max(map(width, printed))


def test_the_where_reserve_picks_the_widest_row_by_text_width_not_character_count(planted, monkeypatch: pytest.MonkeyPatch) -> None:
    """TP7: of candidates "iiiiiii" (7 characters) and "WWW" (3), the reserve is "WWW": the wider print wins."""
    env = make_env(planted[0], kit_for(planted[0]), house(), LIBRARY)
    texts = {1: "iiiiii", 2: "WWW", 3: "iiiiiii"}
    monkeypatch.setattr(placement_where, "position_room", lambda _m, _n, frame, _d: texts[frame[1]])
    assert placement_where._widest_line(env, 1, (5, 3), "1") == "WWW"


@pytest.mark.parametrize(
    "features", [{}, {"crossed": True}, {"reverse": True}, {"demo": True}, *({k: False} for k in ("strip", "relay", "three_pole", "generic", "unit"))]
)
def test_the_fixtures_plant_no_unresolved_wire_row(features: dict[str, bool]) -> None:
    """R1525: the shared models build with no unresolved wire row."""
    assert not fixture_codes(**features) & {"WIRE_ROW_UNRESOLVED"}


def _gap_to_body(spot: Spot, size: Size, body: tuple[int, int]) -> int:
    """The larger of the two axis gaps between the box `spot` places (on a body at the origin) and the body; 0 when they overlap on an axis."""
    right, below = spot.corner[1] == "R", spot.corner[0] == "B"
    x = (body[0] if right else 0) + spot.dx
    y = (body[1] if below else 0) + spot.dy
    return max(-x - size.w, x - body[0], 0, -y - size.h, y - body[1], 0)


@given(
    label=st.builds(Size, st.integers(4, 60), st.integers(4, 24)),
    body=st.tuples(st.integers(4, 80), st.integers(4, 80)),
    knobs=st.tuples(st.sampled_from([2, 4, 8]), st.sampled_from([4, 8, 12])),
    order=st.permutations(["TL", "BL", "TR", "BR"]),
    far_rung=st.booleans(),
)
def test_every_spot_of_the_ladder_stands_within_one_label_gap_of_the_body(label, body, knobs, order, far_rung) -> None:
    """R4182 (KI-1015): a tag stands within one `label_gap` of its body, a strip rung of R4008 within one label height more; no spot is further."""
    grid, gap = knobs
    options = dataclasses.replace(house().options, wiring_grid=grid, label_gap=gap, corner_order=tuple(order))
    reach = max(gap, grid, label.h if far_rung else 0)
    for spot in _ladder(label, options, Size(*body), far_rung=far_rung, beside_upright=True):
        size = turned_size(label) if spot.turned else label
        assert _gap_to_body(spot, size, body) <= reach, spot


@pytest.mark.rule("LABEL-LADDER")
@pytest.mark.parametrize(("far_rung", "off"), [(False, 4), (True, 0)], ids=["device", "strip-terminal"])
def test_a_devices_turned_tag_stands_4_g_left_of_its_body(*, far_rung: bool, off: int) -> None:
    """R6742.3: a device's turned tag stands 4 G off the body, as its level rungs do; a strip terminal's touches it."""
    label = Size(20, 8)
    ladder = _ladder(label, house().options, Size(16, 40), far_rung=far_rung, beside_upright=False)
    assert {spot.dx + turned_size(label).w for spot in ladder if spot.turned and not spot.column} == {-off}
