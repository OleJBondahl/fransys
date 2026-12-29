"""Vocabulary: typed accessors over `Model.tables` (kernel-model.md 5.5 and derive.md).

`kernel.Model.tables` stays generic (`kind -> id -> record`); every function here is a
thin, typed view over one kind, so callers never spell a kind string. Each returns the
model's own table, so nothing is copied, and an empty table when the model holds none of
that kind.
"""

import functools
from typing import Any, Protocol, cast

from fransys_model.kernel import Id, Record, SchemaError, namespace_of

from .aspects import AspectNode, Placement
from .connectivity import Conductor, Junction, Mate, Node, RailGroup
from .core import Function, Item, Terminal, Unit, UnitRelease
from .document import Document
from .parallel_loop import ParallelLoop
from .project import Project
from .revision import Revision
from .supply_system import SupplySystem
from .templates import FunctionTemplate, InternalLink, Part, PartLibrary, TerminalTemplate
from .units import Boundary, UnusedBoundary, UnusedTerminal


class HasTables(Protocol):
    """Anything that holds `tables`: a frozen `Model`, or a `Draft.tables()` view of a draft."""

    @property
    def tables(self) -> frozendict[str, frozendict[Id[Any], Record]]:
        """The records as `kind -> id -> record`."""
        ...


_NO_RECORDS: frozendict[Id[Any], Any] = frozendict()


def kind_of(record_type: object) -> str:
    """The kind `record_type` is registered under.

    Raises `SchemaError` when `record_type` is not a `@record` class.
    """
    if isinstance(record_type, type):
        return _kind_of_class(record_type)
    msg = f"{record_type!r} is not a @record class"
    raise SchemaError(msg, kind=repr(record_type))


# kept: SIMPLIFY-MEASURE's hit counter has not measured it yet (R5082)
@functools.cache
def _kind_of_class(record_type: type) -> str:
    """One class's kind: `@record` sets `__kind__` once, so the answer per class never changes."""
    kind = vars(record_type).get("__kind__")
    if kind is None:
        msg = f"{record_type.__qualname__} is not a @record class"
        raise SchemaError(msg, kind=record_type.__qualname__)
    return cast("str", kind)  # vars() values are Any; `@record` sets `__kind__` to a str


def table_of[R](model: HasTables, record_type: type[R]) -> frozendict[Id[R], R]:
    """The model's table of `record_type`, or an empty one."""
    return cast("frozendict[Id[R], R]", model.tables.get(kind_of(record_type), _NO_RECORDS))


def parts(model: HasTables) -> frozendict[Id[Part], Part]:
    """Return every `Part` in `model`, by id."""
    return table_of(model, Part)


def part_libraries(model: HasTables) -> frozendict[Id[PartLibrary], PartLibrary]:
    """Return every `PartLibrary` in `model`, by id."""
    return table_of(model, PartLibrary)


def function_templates(model: HasTables) -> frozendict[Id[FunctionTemplate], FunctionTemplate]:
    """Return every `FunctionTemplate` in `model`, by id."""
    return table_of(model, FunctionTemplate)


def port_templates(model: HasTables) -> frozendict[Id[TerminalTemplate], TerminalTemplate]:
    """Return every `TerminalTemplate` in `model`, by id."""
    return table_of(model, TerminalTemplate)


def internal_links(model: HasTables) -> frozendict[Id[InternalLink], InternalLink]:
    """Return every `InternalLink` in `model`, by id."""
    return table_of(model, InternalLink)


def items(model: HasTables) -> frozendict[Id[Item], Item]:
    """Return every `Item` in `model`, by id.

    Args:
        model: The model to read.

    Returns:
        Every `Item` in `model`, keyed by id; the model's own table, so nothing is
        copied. Empty when the model holds none.
    """
    return table_of(model, Item)


def functions(model: HasTables) -> frozendict[Id[Function], Function]:
    """Return every `Function` in `model`, by id.

    Args:
        model: The model to read.

    Returns:
        Every `Function` in `model`, keyed by id; the model's own table, so nothing is
        copied. Empty when the model holds none.
    """
    return table_of(model, Function)


def terminals(model: HasTables) -> frozendict[Id[Terminal], Terminal]:
    """Return every `Terminal` in `model`, by id.

    Args:
        model: The model to read.

    Returns:
        Every `Terminal` in `model`, keyed by id; the model's own table, so nothing is
        copied. Empty when the model holds none.
    """
    return table_of(model, Terminal)


def nodes(model: HasTables) -> frozendict[Id[Node], Node]:
    """Return every `Node` in `model`, by id.

    Args:
        model: The model to read.

    Returns:
        Every `Node` in `model`, keyed by id; the model's own table, so nothing is
        copied. Empty when the model holds none.
    """
    return table_of(model, Node)


def conductors(model: HasTables) -> frozendict[Id[Conductor], Conductor]:
    """Return every `Conductor` in `model`, by id.

    Args:
        model: The model to read.

    Returns:
        Every `Conductor` in `model`, keyed by id; the model's own table, so nothing is
        copied. Empty when the model holds none.
    """
    return table_of(model, Conductor)


def junctions(model: HasTables) -> frozendict[Id[Junction], Junction]:
    """Return every `Junction` in `model`, by id."""
    return table_of(model, Junction)


def mates(model: HasTables) -> frozendict[Id[Mate], Mate]:
    """Return every `Mate` in `model`, by id."""
    return table_of(model, Mate)


def parallel_loops(model: HasTables) -> frozendict[Id[ParallelLoop], ParallelLoop]:
    """Return every `ParallelLoop` in `model`, by id."""
    return table_of(model, ParallelLoop)


def rail_groups(model: HasTables) -> frozendict[Id[RailGroup], RailGroup]:
    """Return every `RailGroup` in `model`, by id."""
    return table_of(model, RailGroup)


def units(model: HasTables) -> frozendict[Id[Unit], Unit]:
    """Return every `Unit` in `model`, by id.

    Args:
        model: The model to read.

    Returns:
        Every `Unit` in `model`, keyed by id; the model's own table, so nothing is
        copied. Empty when the model holds none.
    """
    return table_of(model, Unit)


def unit_releases(model: HasTables) -> frozendict[Id[UnitRelease], UnitRelease]:
    """Return every `UnitRelease` in `model`, by id.

    Args:
        model: The model to read.

    Returns:
        Every `UnitRelease` in `model`, keyed by id; the model's own table, so nothing is
        copied. Empty when the model holds none.
    """
    return table_of(model, UnitRelease)


def boundaries(model: HasTables) -> frozendict[Id[Boundary], Boundary]:
    """Return every `Boundary` in `model`, by id.

    Args:
        model: The model to read.

    Returns:
        Every `Boundary` in `model`, keyed by id; the model's own table, so nothing is
        copied. Empty when the model holds none.
    """
    return table_of(model, Boundary)


def supply_systems(model: HasTables) -> frozendict[Id[SupplySystem], SupplySystem]:
    """Return every `SupplySystem` in `model`, by id.

    Args:
        model: The model to read.

    Returns:
        Every `SupplySystem` in `model`, keyed by id; the model's own table, so nothing
        is copied. Empty when the model holds none.
    """
    return table_of(model, SupplySystem)


def supply_of_potential(model: HasTables, potential: str) -> SupplySystem | None:
    """The supply declaring `potential` as a rail (smallest `(name, key)` if two), else `None`."""
    declaring = [supply for supply in supply_systems(model).values() if potential in supply.rails]
    return min(declaring, key=lambda supply: (supply.name, supply.key)) if declaring else None


def unused_boundaries(model: HasTables) -> frozendict[Id[UnusedBoundary], UnusedBoundary]:
    """Return every `UnusedBoundary` in `model`, by id."""
    return table_of(model, UnusedBoundary)


def unused_ports(model: HasTables) -> frozendict[Id[UnusedTerminal], UnusedTerminal]:
    """Return every `UnusedTerminal` in `model`, by id."""
    return table_of(model, UnusedTerminal)


def aspect_nodes(model: HasTables) -> frozendict[Id[AspectNode], AspectNode]:
    """Return every `AspectNode` in `model`, by id.

    Args:
        model: The model to read.

    Returns:
        Every `AspectNode` in `model`, keyed by id; the model's own table, so nothing is
        copied. Empty when the model holds none.
    """
    return table_of(model, AspectNode)


def placements(model: HasTables) -> frozendict[Id[Placement], Placement]:
    """Return every `Placement` in `model`, by id.

    Args:
        model: The model to read.

    Returns:
        Every `Placement` in `model`, keyed by id; the model's own table, so nothing is
        copied. Empty when the model holds none.
    """
    return table_of(model, Placement)


def documents(model: HasTables) -> frozendict[Id[Document], Document]:
    """Return every `Document` in `model`, by id."""
    return table_of(model, Document)


def projects(model: HasTables) -> frozendict[Id[Project], Project]:
    """Return the `Project` in `model`, by id; empty or one entry (`Project` is a singleton)."""
    return table_of(model, Project)


def revisions(model: HasTables) -> frozendict[Id[Revision], Revision]:
    """Return every `Revision` in `model`, by id."""
    return table_of(model, Revision)


def facets_of[F](model: HasTables, facet_type: type[F]) -> frozendict[Id[F], F]:
    """Return every facet of `facet_type` in `model`, keyed by the facet's own id.

    Not by its `subject`: a subject may carry several facets of different kinds, and
    `supply` allows several of the same kind (design/facets.md).

    Raises:
        SchemaError: `facet_type` is not a `@record` class of the `facet` namespace.
    """
    kind = kind_of(facet_type)
    if namespace_of(kind) != "facet":
        msg = f"{facet_type.__qualname__} is not a facet: kind {kind} is not in the facet namespace"
        raise SchemaError(msg, kind=kind)
    return table_of(model, facet_type)


def facet_subject(facet: Record) -> Id[Any]:
    """Return the id `facet` describes: the value of the field its kind declared as `subject`.

    Raises:
        SchemaError: `facet` is a record of a kind that declares no subject, so not a facet.
    """
    field = vars(type(facet)).get("__subject__")
    if field is None:
        msg = f"{type(facet).__qualname__} declares no subject, so it is not a facet"
        raise SchemaError(msg, kind=facet.id.kind, record_id=facet.id)
    return getattr(facet, field)
