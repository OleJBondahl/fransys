"""Every finding code of `check_connectivity`, firing and not firing."""

from typing import TYPE_CHECKING

import pytest
from plant import Plant

from fransys_model.checks.connectivity import (
    NODE_UNREALISED,
    check_connectivity,
)
from fransys_model.derive import net_of
from fransys_model.elecdef import LinkKind
from fransys_model.kernel import Finding, Id, make_id
from fransys_model.vocab.connectivity import Node
from fransys_model.vocab.enums import NetClass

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
