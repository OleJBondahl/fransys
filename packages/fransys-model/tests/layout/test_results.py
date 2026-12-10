"""Derived layout kinds, cross-record rules."""

from layout_examples import (
    function_id,
)

from fransys_model.kernel import (
    Draft,
    Id,
    Model,
    Origin,
    Record,
    freeze,
)
from fransys_model.vocab import Aspect, ConductorKind, PortBoundary
from fransys_model.vocab.aspects import AspectNode
from fransys_model.vocab.connectivity import Conductor
from fransys_model.vocab.core import Port

_LOW_PORT: Id[Port] = Id[Port](kind="port", value="1" * 32)
_HIGH_PORT: Id[Port] = Id[Port](kind="port", value="2" * 32)
_CONDUCTOR: Id[Conductor] = Id[Conductor](kind="conductor", value="3" * 32)


def _freeze(records: tuple[Record, ...]) -> Model:
    draft = Draft()
    origin = Origin(file="test_results.py", line=1, note="fixture")
    draft.extend(records, origin=origin)
    return freeze(draft)


def _ports() -> tuple[Port, Port]:
    return (
        Port(
            id=_LOW_PORT,
            key=("examples", "pump1", "contactor", "fn", "main", "port", "1"),
            function=function_id("c"),
            template=None,
            name="1",
            boundary=PortBoundary.GENERIC,
        ),
        Port(
            id=_HIGH_PORT,
            key=("examples", "pump1", "contactor", "fn", "main", "port", "2"),
            function=function_id("c"),
            template=None,
            name="2",
            boundary=PortBoundary.GENERIC,
        ),
    )


def _conductor() -> Conductor:
    return Conductor(
        id=_CONDUCTOR,
        key=("examples", "pump1", "wire", "1"),
        a=_LOW_PORT,
        b=_HIGH_PORT,
        kind=ConductorKind.WIRE,
        carrier=None,
    )


def _other_group() -> AspectNode:
    return AspectNode(
        id=Id(kind="aspect_node", value="4" * 32),
        key=("examples", "function", "pump2"),
        aspect=Aspect.FUNCTION,
        parent=None,
        label="PUMP2",
        description="Invented pump 2",
    )
