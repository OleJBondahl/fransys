"""The kit draws every PLC channel, connector and pole group of the study instances (el-0014).

Each instance is rebuilt from its named test's builder and goes through `fransys_el.build`: it
returns, and every connector is a generic box. The skid of P7.2 is checked in
"""
# CONNECTION_NOT_DRAWN 10 per default-salt build set (MATES-DISABLED): mated, harness or board-unit input, refused for now (R1216).

from collections import Counter
from functools import cache
from typing import TYPE_CHECKING

import pytest
from _drawn_built import built_of
from conventions_fixtures import house
from fransys_el import build_fitted, lay_out_drawn
from fransys_el.symbol_kit import drawn_functions
from kit_instance_checks import built, check_channels, check_connectors, check_gangs, laid_out
from kit_instances import INSTANCES

from electrical_symbols import GENERIC_BOX_KEY, LIBRARY
from fransys_model.derive import connected_ports, function_ports, function_role, port_marking

if TYPE_CHECKING:
    from fransys_el.placement_kit import SymbolKit

    from fransys_model.kernel import Model


@cache
def _kit(name: str) -> tuple[Model, SymbolKit]:
    model = INSTANCES[name]()
    return model, built(model)


@pytest.mark.rule("CONNECTOR-BOX")
@pytest.mark.parametrize("name", INSTANCES)
def test_the_instance_builds_and_every_connector_is_a_generic_box(name: str) -> None:
    check_connectors(*_kit(name))


@pytest.mark.parametrize("name", INSTANCES)
def test_every_plc_channel_is_a_pick_or_a_member_of_one(name: str) -> None:
    check_channels(*_kit(name))


@pytest.mark.parametrize("name", INSTANCES)
def test_the_gang_leads_hold_the_gang_members(name: str) -> None:
    check_gangs(*_kit(name))


@pytest.mark.parametrize("name", INSTANCES)
def test_the_instance_lays_out_with_its_boxes_in_its_scopes_and_tables(name: str) -> None:
    assert laid_out(*_kit(name)) > 0


def test_the_instances_between_them_hold_connectors_and_channels() -> None:
    """The checks are not vacuous: the set holds connectors, channels and one pin-free card."""
    connectors = {name: check_connectors(*_kit(name)) for name in INSTANCES}
    channels = {name: check_channels(*_kit(name)) for name in INSTANCES}
    assert connectors["w06"] > 0
    assert connectors["w09"] > 0
    assert channels["p02"] > 0
    assert channels["w03"] > 0


def test_a_wired_connector_pin_prints_its_number_in_its_box(monkeypatch: pytest.MonkeyPatch) -> None:
    """B6: each wired connector pin's marking is a text of a generic-box symbol on the page (`drawn_slots`)."""
    model, kit = _kit("w09")
    wired = connected_ports(model)
    expected = Counter(
        port_marking(model, p) for f in drawn_functions(model) if function_role(model, f).pin_group for p in function_ports(model, f) if p in wired
    )
    built = built_of(model, kit, monkeypatch)
    printed = Counter(
        text
        for drawing in built.drawings.values()
        for symbol in drawing.symbols
        if symbol.key == GENERIC_BOX_KEY
        for slot, text in symbol.slots
        if slot.startswith("marking.") and text
    )
    assert sum(expected.values()) > 0
    assert not expected - printed


@pytest.mark.rule("CONNECTOR-BOX")
@pytest.mark.parametrize("name", INSTANCES)
def test_a_connector_box_with_its_head_lines_draws_no_wire_through_its_body_and_hides_no_text(name: str) -> None:
    """B5: every pin on N and head lines in the box's keepout: no wire through a body, no hidden or off-page text (OVERLAP: KI-1681)."""
    model, kit = _kit(name)
    conventions = house()
    kit, _, sets = build_fitted(model, kit, conventions, LIBRARY)
    _, findings, *_ = lay_out_drawn(model, kit, sets, conventions, LIBRARY)
    assert {f.code for f in findings} & {"WIRE_THROUGH_BODY", "TEXT_HIDES_TEXT", "OUT_OF_PAGE"} == set()
