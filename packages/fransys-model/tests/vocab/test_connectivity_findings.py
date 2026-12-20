"""Every finding code of `check_connectivity`, firing and not firing."""

from typing import TYPE_CHECKING

import pytest
from plant import Plant

from fransys_model.checks.connectivity import (
    FUNCTION_HALF_CONNECTED,
    NODE_SHORTED,
    NODE_UNREALISED,
    check_connectivity,
)
from fransys_model.derive import net_of
from fransys_model.elecdef import LinkKind
from fransys_model.kernel import Finding, Id, Severity, make_id
from fransys_model.vocab.connectivity import Node
from fransys_model.vocab.enums import FunctionKind, NetClass
from fransys_model.vocab.finding_ref import ref
from fransys_model.vocab.tables import terminals

if TYPE_CHECKING:
    from fransys_model.vocab.core import Terminal


def _of(plant: Plant, code: str) -> list[Finding]:
    return [f for f in check_connectivity(plant.model()) if f.code == code]


# ---- NODE_UNREALISED -----------------------------------------------------------------------


def _two_piece_net(net_class: NetClass) -> Plant:
    plant = Plant()
    a, b = plant.pin("a", "f", "1"), plant.pin("b", "f", "1")
    plant.add(
        Node(
            id=make_id(Node, ("n",)),
            key=("n",),
            name=None,
            net_class=net_class,
            ports=(a, b),
            potential=None,
        )
    )
    return plant


def test_a_pe_net_in_two_physical_nets_is_not_unrealised() -> None:
    assert _of(_two_piece_net(NetClass.PE), NODE_UNREALISED) == []


def test_a_non_pe_net_in_two_physical_nets_is_unrealised() -> None:
    assert len(_of(_two_piece_net(NetClass.GENERIC), NODE_UNREALISED)) == 1


# ---- board realisation --------------------------------------------------------------------


def _net_over(plant: Plant, *ports: Id[Terminal]) -> None:
    plant.net("n", ports)


@pytest.mark.rule("NET-DECLARED")
def test_a_declared_net_joins_nothing_when_unwired() -> None:
    """Catches a declared net that merges its ports into one physical net."""
    plant = Plant()
    a, b = plant.pin("a", "f", "1"), plant.pin("b", "f", "1")
    _net_over(plant, a, b)
    model = plant.model()
    assert net_of(model, a) != net_of(model, b)
    assert len(_of(plant, NODE_UNREALISED)) == 1


@pytest.mark.rule("NET-DECLARED")
def test_a_declared_net_realised_by_a_wire_gives_no_finding() -> None:
    """Catches a wired net that still warns."""
    plant = Plant()
    a, b = plant.pin("a", "f", "1"), plant.pin("b", "f", "1")
    _net_over(plant, a, b)
    plant.wire(a, b, key="w")
    assert _of(plant, NODE_UNREALISED) == []


@pytest.mark.rule("NET-DECLARED")
def test_a_declared_net_realised_by_a_link_gives_no_finding() -> None:
    """Catches a net whose two ports a conductive link joins still warning."""
    plant = Plant()
    part, template, first, second = plant.relay_part()
    plant.link(first, second, LinkKind.CONDUCTIVE)
    function = plant.function(plant.item("g", part=part.id), "fn", template=template.id)
    one = plant.port(function, "1", template=first.id)
    two = plant.port(function, "2", template=second.id)
    _net_over(plant, one, two)
    assert _of(plant, NODE_UNREALISED) == []


@pytest.mark.rule("NET-DECLARED")
def test_a_declared_net_realised_by_a_board_gives_no_finding() -> None:
    """Catches a net on the items of one board still warning."""
    plant = Plant()
    unit = plant.unit("u1")  # a board is its unit's only root (a shared-unit board is refused, R2484)
    board = plant.item("board", part=plant.board_part(), unit=unit)
    a = plant.port(plant.function(plant.item("a", parent=board, unit=unit), "f"), "1")
    b = plant.port(plant.function(plant.item("b", parent=board, unit=unit), "f"), "1")
    _net_over(plant, a, b)
    assert _of(plant, NODE_UNREALISED) == []


@pytest.mark.rule("NET-DECLARED")
def test_a_partly_wired_declared_net_still_warns() -> None:
    """Catches a wire between two of three ports counted as realising the net."""
    plant = Plant()
    a, b, c = (plant.pin(name, "f", "1") for name in "abc")
    _net_over(plant, a, b, c)
    plant.wire(a, b, key="w")
    assert len(_of(plant, NODE_UNREALISED)) == 1


# ---- NODE_SHORTED and NODE_POTENTIAL_CONFLICT -----------------------------------------------


# ---- FUNCTION_HALF_CONNECTED --------------------------------------------------------------


def _two_port(plant: Plant, key: str, kind: FunctionKind) -> tuple[Id[Terminal], Id[Terminal]]:
    function = plant.function(plant.item(key), "f", kind=kind)
    return plant.port(function, "A1"), plant.port(function, "A2")


def _half_wired(kind: FunctionKind) -> list[Finding]:
    plant = Plant()
    a1, _ = _two_port(plant, "x", kind)
    plant.wire(a1, plant.pin("other", "f", "1"), key="w")
    return _of(plant, FUNCTION_HALF_CONNECTED)


def test_a_coil_wired_at_one_port_names_the_open_port() -> None:
    plant = Plant()
    a1, a2 = _two_port(plant, "k1", FunctionKind.COIL)
    plant.wire(a1, plant.pin("other", "f", "1"), key="w")
    (finding,) = _of(plant, FUNCTION_HALF_CONNECTED)
    assert finding.severity is Severity.ERROR
    assert finding.subjects == (a2,)
    assert finding.message.endswith(f"open at {ref(terminals(plant.model())[a2])}")


def test_a_terminal_wired_at_one_port_gives_no_finding() -> None:
    # MUTATION: `_half_connected` drops the `_THROUGH_KINDS` test
    assert _half_wired(FunctionKind.TERMINAL) == []
    assert _half_wired(FunctionKind.PLC_CHANNEL) == []
    assert _half_wired(FunctionKind.CONNECTOR) == []


def test_a_function_wired_at_both_ports_or_neither_gives_no_finding() -> None:
    plant = Plant()
    a1, a2 = _two_port(plant, "k1", FunctionKind.COIL)
    _two_port(plant, "k2", FunctionKind.LOAD)
    other = plant.pin("other", "f", "1")
    plant.wire(a1, other, key="w1")
    plant.wire(a2, other, key="w2")
    assert _of(plant, FUNCTION_HALF_CONNECTED) == []


def test_a_declared_net_counts_as_a_connection() -> None:
    plant = Plant()
    a1, _ = _two_port(plant, "k1", FunctionKind.SWITCH)
    plant.net("n", (a1, plant.pin("other", "f", "1")))
    assert len(_of(plant, FUNCTION_HALF_CONNECTED)) == 1


# ---- CONDUCTOR_ON_UNINSTALLED -------------------------------------------------------------


# ---- the shape of the result --------------------------------------------------------------


def _wired_pair(name_a: str | None, name_b: str | None) -> Plant:
    plant = Plant()
    a, b, c, d = (plant.pin(name, "f", "1") for name in "abcd")
    plant.net("net-a", (a, b), name=name_a)
    plant.net("net-b", (c, d), name=name_b)
    plant.wire(a, c, key="bridge")
    return plant


def test_two_unnamed_declared_nets_joined_are_still_shorted() -> None:
    assert len(_of(_wired_pair(None, None), NODE_SHORTED)) == 1
    assert len(_of(_wired_pair("BUS", None), NODE_SHORTED)) == 1


def test_two_differently_named_supplies_on_one_physical_net_are_shorted_naming_both() -> None:
    """R1973: a printed name is never dropped; two names on one physical net are NODE_SHORTED, one shared name is one intent."""
    (found,) = _of(_wired_pair("24V", "P24"), NODE_SHORTED)
    assert found.severity is Severity.ERROR
    assert "24V" in found.message
    assert "P24" in found.message
    assert _of(_wired_pair("24V", "24V"), NODE_SHORTED) == []


def test_a_bond_to_pe_is_no_short_but_two_live_nets_with_pe_still_are() -> None:
    plant = Plant()
    a, b, c, d, e, f = (plant.pin(name, "f", "1") for name in "abcdef")
    plant.net("n", (a, b), name="N")
    plant.net("pe", (c, d), name="PE", net_class=NetClass.PE)
    plant.wire(a, c, key="bond")
    assert _of(plant, NODE_SHORTED) == []
    plant.net("l", (e, f), name="L1")
    plant.wire(a, e, key="meet")
    assert len(_of(plant, NODE_SHORTED)) == 1
