"""Characterisation of fransys_el's symbol rules: generic rows, protection, port binding, gangs, hide_pe boxes."""

import fransys as fr
import pytest
from _factory import built
from _model_build_cover import unit_document
from fransys_el import symbol_kit
from fransys_el.kit_keys import box_ports
from fransys_el.symbol_bind import Shape, Target, port_of
from fransys_el.symbol_rules import Facts, default_row
from test_box_hide_pe import _box
from test_relay_contacts_on_a_breakers_poles_draw_as_one_symbol import gang_design

from electrical_symbols import GENERIC_BOX_KEY, LIBRARY
from fransys_model.derive import pole_gangs, port_name, protection_symbols, schematic_functions

_PAIR = Target({"a", "b"}, {"t": "b"}, 2)


@pytest.mark.rule("G02-SYMBOL-DATA")
@pytest.mark.parametrize(
    ("kind", "state", "symbol"),
    [
        pytest.param("generic", "operated", "make-contact", marks=pytest.mark.rule("GENERIC-SWITCH-SYMBOLS"), id="GENERIC-SWITCH-SYMBOLS"),
        ("generic", "rest", "break-contact"),
        ("generic", None, None),
        ("protection", None, "circuit-breaker"),
    ],
)
def test_generic_rows_follow_state_then_plc_and_protection_default(kind, state, symbol) -> None:
    """A generic function is a make contact when operated, a break contact at rest, a box with neither state."""
    assert getattr(default_row(Facts(kind, state, None, None, None)), "symbol", None) == symbol


@pytest.mark.rule("G02-SYMBOL-DATA")
@pytest.mark.parametrize(
    "kind",
    [pytest.param("fuse", marks=pytest.mark.rule("PROTECTION-FIRST-SYMBOL"), id="PROTECTION-FIRST-SYMBOL")],
)
def test_protection_type_symbols_come_before_the_table(kind) -> None:
    """A protection type with protection_symbols takes the first of them."""
    assert protection_symbols(kind)[0] == kind == default_row(Facts("protection", None, kind, None, None)).symbol  # ty: ignore[missing-union-attribute]  # the known fuse row exists


@pytest.mark.rule("G02-SYMBOL-DATA")
@pytest.mark.parametrize(
    ("name", "mapping", "target", "bound"),
    [
        pytest.param("x", {"x": "a"}, _PAIR, "a", marks=pytest.mark.rule("PORT-BINDING-PATHS"), id="PORT-BINDING-PATHS"),
        ("a", {}, _PAIR, "a"),
        ("x", {}, Target({"s"}, {}, 1), "s"),
        ("t", {}, _PAIR, "b"),
    ],
)
def test_port_of_binds_by_map_name_single_port_then_through(name, mapping, target, bound) -> None:
    """port_of: the port map, the same name, the single port, then the pole pair's through port."""
    assert port_of(name, Shape(1, (), {}), mapping, target) == bound


@pytest.mark.rule("G02-SYMBOL-DATA")
@pytest.mark.parametrize(
    "designed",
    [pytest.param(gang_design, marks=pytest.mark.rule("GANG-LEAD-BOXED"), id="GANG-LEAD-BOXED")],
)
def test_a_gang_lead_holds_its_later_members_which_have_no_pick_of_their_own(designed) -> None:
    """The lead of a pole gang is picked and holds the rest; the later members are not drawn alone."""
    d, cab = designed()
    model = built(d, unit_document(cab)).model
    kit = symbol_kit(model, LIBRARY)
    gang = pole_gangs(model, frozenset(schematic_functions(model)))[0]
    assert gang.lead in kit
    assert kit[gang.lead].members == gang.members[1:]
    assert not set(gang.members[1:]) & kit.keys()


@pytest.mark.rule("G08-POWER")
@pytest.mark.parametrize(
    ("hide", "listed"),
    [pytest.param("true", False, marks=pytest.mark.rule("BOX-HIDE-PE"), id="BOX-HIDE-PE"), ("false", True)],
)
def test_box_ports_leave_the_pe_pin_off_only_under_hide_pe(hide, listed, tmp_path) -> None:
    """The generic box lists its PE pin under hide_pe=false and not under hide_pe=true."""
    (tmp_path / "s.toml").write_text(f"[export]\nhide_pe = {hide}\n")
    d, cab = _box("pe")
    m = built(d, unit_document(cab), settings=fr.settings(tmp_path / "s.toml"), fresh=True).model
    kit = symbol_kit(m, LIBRARY)
    names = {port_name(m, p) for k, v in kit.items() if v.key == GENERIC_BOX_KEY for p in box_ports(m, k)}
    assert ("PE" in names) is listed
