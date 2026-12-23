"""Characterisation of the cut, marker and annex rules of `fransys_el` as they are today."""

from dataclasses import replace

import fransys as fr
import pytest
from _factory import built
from conventions_fixtures import TINTS, house
from fransys_el import build, lay_out_drawn, symbol_kit
from fransys_el.placement_annexes import _ladder
from fransys_el.placement_env import make_env
from fransys_el.placement_ids import pin_ports as kit_pins
from fransys_el.placement_markers import marker_boxes_value, tag_boxes_value
from fransys_el.placement_nets import _net, net_ports, nets_of
from fransys_el.placement_options import options
from fransys_el.placement_syms import syms_of
from fransys_el.read_markers import drawn_marker
from fransys_el.restrict import _joined
from fransys_el.scopes import DrawingScope, bare_pins, cut_lines, home_unit, pin_ports
from kit_instances import INSTANCES
from placement_fixtures import demo_model, kit_for
from ring_cases import box_kit, channels_model

from electrical_symbols import LIBRARY, MARKER_TURNED
from fransys_layout.core import Net, PinRef, Size
from fransys_model.derive import port_function
from fransys_model.layout import LinkMarker, Side, layout_of


def _scope(*ids: str) -> DrawingScope:
    return DrawingScope(None, None, frozenset(ids))


def test_a_net_joined_through_a_shared_terminal_needs_no_stub_while_all_its_ends_lie_in_the_joined_sets() -> None:
    """Sets AB and BC share B, so the net on A, B, C is joined; set AB alone leaves C out."""
    net = Net("n", tuple(PinRef(s, "1") for s in "ABC"))
    assert _joined(net, 0, [_scope("A", "B"), _scope("B", "C")]) is True
    assert _joined(net, 0, [_scope("A", "B"), _scope("A")]) is False
    assert _joined(net, 2, [_scope("A", "B"), _scope("B", "C"), _scope("C")]) is None


def test_a_pin_no_conductor_leaves_or_an_idle_terminal_is_bare() -> None:
    """An unused contact's pins and an unwired strip terminal are bare; the wired coil pins and wired terminal are not."""
    d = fr.design("demo_parts", location="CAB")
    strip = d.terminal_strip("X1", "DEMO-TB-2.5", 2)
    coil = d.device("K1", "DEMO-RLY-2CO-24").coil
    for pin, side in (("A1", strip[1].outer), ("A2", strip[1].inner)):
        fr.series(getattr(coil, pin), side, wire=("BU", 0.5))
    model = built(d).model
    bare = {(p.sym.split()[0], p.pin) for p in bare_pins(model, symbol_kit(model, LIBRARY))}
    assert {("K1", "com"), ("2", "n")} <= bare
    assert {("K1", "in"), ("K1", "out"), ("1", "s")}.isdisjoint(bare)


@pytest.mark.rule("G12-UNIT-SCOPE")
@pytest.mark.parametrize(
    "instance",
    [pytest.param("w07", marks=pytest.mark.rule("UNIT-CUT-STUB-TEXT"), id="UNIT-CUT-STUB-TEXT")],
)
def test_a_cut_pins_line_is_its_harness_and_function_text(instance) -> None:
    """Each pin of a harnessed connector leaves by `harness/function`, the function being the pin's own."""
    model = INSTANCES[instance]()
    kit = symbol_kit(model, LIBRARY)
    lines, ports = cut_lines(model, kit), pin_ports(model, kit)
    assert lines
    assert all(line.split("/")[1] == port_function(model, ports[pin][0]).value for pin, line in lines.items())  # ty: ignore[missing-union-attribute]  # port_function may be None, a test fixture always has one


@pytest.mark.rule("G01-CONNECTED")
@pytest.mark.parametrize(
    "count",
    [pytest.param(1, marks=pytest.mark.rule("LONE-PIN-NO-NET"), id="LONE-PIN-NO-NET")],
)
def test_a_lone_port_is_no_net(count) -> None:
    """`_net` gives None for fewer than two ports, neither a Net nor a Skipped."""
    model = demo_model()
    env = make_env(model, kit_for(model), house(), LIBRARY)
    syms = syms_of(env)
    port, unit_of = net_ports(model)[nets_of(env, syms)[0][0].id], {s.id: home_unit(model, lead) for lead, s in zip(env.ids, syms, strict=False)}
    assert _net(env, [port] * count, unit_of) is None


@pytest.mark.rule("G06-WIRES")
@pytest.mark.parametrize(
    ("kind", "widest"),
    [pytest.param("arrow", True, marks=pytest.mark.rule("ARROW-MARKER-WIDEST"), id="ARROW-MARKER-WIDEST"), ("stub", False)],
)
def test_an_arrow_kind_takes_the_wide_boxes_and_any_other_kind_the_fitted_boxes(kind, widest) -> None:
    """An arrow is as wide as a tag line, the widest; a stub takes the box of its own text at its pin."""
    kit = box_kit(model := channels_model(8))
    boxes = marker_boxes_value(model, kit, (None, LIBRARY), pins := list(kit_pins(model, kit)), [])[0]
    assert (boxes[None, kind] == tag_boxes_value(model, kit, (None, LIBRARY))[1][1]) is widest
    assert any(boxes.get((p, kind), boxes[None, kind]) != boxes[None, kind] for p in pins) is not widest


@pytest.mark.rule("G06-WIRES")
@pytest.mark.parametrize(
    ("facing", "turned"),
    [pytest.param(Side.S, True, marks=pytest.mark.rule("MARKER-TURNED-ON-PIN"), id="MARKER-TURNED-ON-PIN"), (Side.E, False)],
)
def test_an_arrows_symbol_height_is_the_records_and_a_tags_its_own_while_a_facing_over_a_pin_is_turned(facing, turned) -> None:
    """The arrow holds the lanes its flat edge covers (max of own and record height); over or under a pin the turned symbol is drawn."""
    model = channels_model(8)
    kit, conventions = box_kit(model), house()
    laid = lay_out_drawn(model, kit, build(model, kit, conventions, LIBRARY)[0], conventions, LIBRARY)[0]
    rec = next(r for r in layout_of(laid, LinkMarker).values() if r.key[3] == "tag")

    def drawn(kind: str, side: Side):
        return drawn_marker(laid, replace(rec, key=(*rec.key[:3], kind, *rec.key[4:]), facing=side, height=99), LIBRARY, TINTS)

    assert drawn("arrow", Side.E).outline.h == 99
    assert drawn("tag", Side.E).outline.h < 99
    assert (drawn("tag", facing).key == MARKER_TURNED) is turned


@pytest.mark.rule("G10-TEXT")
@pytest.mark.parametrize(
    ("over_a_step", "adds"),
    [pytest.param(1, True, marks=pytest.mark.rule("LABEL-FAR-RUNG-HEIGHT"), id="LABEL-FAR-RUNG-HEIGHT"), (0, False)],
)
def test_a_far_rung_adds_one_rung_per_corner_only_when_the_label_is_taller_than_a_step(over_a_step, adds) -> None:
    """`_ladder` grows by `len(corner_order)` with `far_rung` for a label above the wiring grid, and not at or below it."""
    opts = options(house(), LIBRARY)

    step, ladder = opts.wiring_grid, lambda h, *, far: len(_ladder(Size(20, h), opts, 40, far_rung=far, beside_upright=False))
    extra = len(opts.corner_order) if adds else 0
    assert ladder(step + over_a_step, far=True) == 2 * len(opts.corner_order) + 3 + extra  # corners, turned pair, centred


@pytest.mark.rule("G10-TEXT")
@pytest.mark.parametrize("name", [pytest.param("Pump running", marks=pytest.mark.rule("DEVICE-CAPTION"), id="DEVICE-CAPTION")])
def test_the_lines_a_device_caption_adds_find_room(tmp_path, name: str) -> None:
    """DEVICE-CAPTION: with the option on, a tag's description and figure lines are drawn and clear of every other text."""
    from _drawn_pages import drawn_pages
    from _model_build_cover import unit_document

    (tmp_path / "s.toml").write_text("[export]\ndevice_caption = true\n")
    d = fr.design("demo_parts", location="CAB")
    x = d.terminal_strip("X1", "DEMO-TB-2.5", 2)
    d.dc_supply("S", plus=x[1], minus=x[2], voltage=24)
    fr.series(x[1], d.device("H1", "DEMO-LAMP-24", description=name).lamp, x[2], wire=("BU", 0.5))
    result = fr.build(d, unit_document(d.location("CAB", "Cabinet")), settings=fr.settings(tmp_path / "s.toml"))
    assert not {f.code for f in result.findings} & {"OVERLAP", "LABEL_NO_ROOM", "OUT_OF_PAGE"}
    assert any(f"{name}\n24 V DC" in t.text for drawing in drawn_pages(result.model).values() for t in drawing.texts)
