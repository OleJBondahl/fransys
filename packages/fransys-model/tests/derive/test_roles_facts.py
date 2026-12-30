"""Tests: the role readers refine a kind's table row by the facets the one site may read."""

import pytest
from current_plant import device
from plant import Plant
from roles_plants import every_kind_member, function_of, roles_plant

from fransys_model.derive import conductor_ends, conductor_role, function_role, link_role
from fransys_model.derive.facts.roles import port_boundary
from fransys_model.derive.kinds import item_role
from fransys_model.elecdef import LinkKind
from fransys_model.vocab.enums import ConductorKind, FunctionKind, TerminalBoundary
from fransys_model.vocab.roles import CONDUCTOR_ROLES
from fransys_model.vocab.tables import conductors, internal_links, terminals

MODEL, IDS = roles_plant()


def test_the_worked_example_a_contact_is_read_from_the_role_not_the_kind() -> None:
    """NO, NC and CO functions are contacts; the coil is not."""
    for name in ("no", "nc", "co"):
        assert function_role(MODEL, IDS[name]).contact
    assert not function_role(MODEL, IDS["coil"]).contact


def test_a_plc_channel_function_is_a_channel_because_of_its_facet() -> None:
    """A generic function whose template has a `PlcChannelFacet` is a channel."""
    assert function_of(MODEL, "channel_by_facet").kind is FunctionKind.GENERIC
    assert function_role(MODEL, IDS["channel_by_facet"]).channel
    assert not function_role(MODEL, IDS["generic"]).channel


def test_a_protection_with_a_breaking_rating_protects() -> None:
    """The planted protection has a breaking rating."""
    assert function_role(MODEL, IDS["protection"]).protects


def test_a_connector_is_a_pin_group() -> None:
    """A connector function is `pin_group`, a terminal is not."""
    assert function_role(MODEL, IDS["connector"]).pin_group
    assert not function_role(MODEL, IDS["terminal_1"]).pin_group


def test_item_roles_of_the_strip_the_bar_and_the_cable() -> None:
    """The strip, bar and cable items read their kind's flags."""
    assert item_role(MODEL, IDS["item:strip"]).strip
    assert item_role(MODEL, IDS["item:cable"]).cable
    assert not item_role(MODEL, IDS["item:generic"]).strip


def test_a_terminals_two_ports_are_internal_and_external() -> None:
    """The one reader of `Terminal.boundary` gives the stored boundary."""
    held = [p.id for p in terminals(MODEL).values() if p.function == IDS["terminal_1"]]
    assert {port_boundary(MODEL, p) for p in held} == {TerminalBoundary.INTERNAL, TerminalBoundary.EXTERNAL}


def test_every_function_kind_gets_a_role_without_a_raise() -> None:
    """Every kind occurs in the plant and each has a role."""
    seen = set()
    for name in IDS:
        if name.startswith(("item:", "port:", "net_", "conductor_")):
            continue
        function_role(MODEL, IDS[name])
        seen.add(function_of(MODEL, name).kind)
    assert seen == set(every_kind_member(FunctionKind))


def test_conductor_roles_follow_their_kind() -> None:
    """One role per planted conductor."""
    for c in conductors(MODEL).values():
        assert conductor_role(MODEL, c.id) is not None
        assert (c.kind is ConductorKind.BRIDGE) is conductor_role(MODEL, c.id).bridge


def test_a_link_rest_is_the_declared_one_else_the_functions() -> None:
    """Every link has a role; the pole and switched flags follow the kind."""
    for link in internal_links(MODEL).values():
        role = link_role(MODEL, link.id)
        assert role.switched is (link.kind is LinkKind.SWITCHED)
        if link.closed_at_rest is not None:
            assert role.closed_at_rest is link.closed_at_rest
        assert role.closed_at_rest in (None, False, True)


def test_the_wire_flag_is_the_wire_kind_alone() -> None:
    """Oracle: `ConductorRole.wire` equals `kind is WIRE` for every `ConductorKind`."""
    for kind in every_kind_member(ConductorKind):
        assert CONDUCTOR_ROLES[kind].wire is (kind is ConductorKind.WIRE)


def test_a_conductive_link_is_a_pole_from_line_to_load_not_by_kind() -> None:
    """`link_role` takes the pole from elecdef `poles`: a sided conductive link, whatever its kind."""
    for kind, sided, pole in ((FunctionKind.PROTECTION, True, True), (FunctionKind.LOAD, True, True), (FunctionKind.PROTECTION, False, False)):
        plant = Plant()
        device(plant, "F", amps="400", kind=kind, link=LinkKind.CONDUCTIVE, sided=sided)
        model = plant.model()
        (link,) = internal_links(model).values()
        assert link_role(model, link.id).pole is pole


def test_conductor_ends_are_the_authored_a_then_b_and_an_unknown_conductor_raises() -> None:
    """Each planted conductor gives `(a, b)` in that order (model-0340)."""
    assert conductors(MODEL)
    for c in conductors(MODEL).values():
        assert conductor_ends(MODEL, c.id) == (c.a, c.b)
        assert c.a != c.b
    with pytest.raises(KeyError):
        conductor_ends(MODEL, next(iter(terminals(MODEL))))  # ty: ignore[invalid-argument-type] -- a port id, no conductor
