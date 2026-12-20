"""Terminals, conductors and ports: the queries that read a strip and its wiring.

See design/derive-queries.md.

Results are `tuple`s (or one `frozendict`), sorted by an explicit key so insertion order into
`model` never shows through (CLAUDE.md invariant 7).
"""

from fransys_model.derive.facts.item_of_port import item_of_port
from fransys_model.kernel import Id, Model, UnionFind
from fransys_model.vocab.enums import TerminalBoundary
from fransys_model.vocab.facets.terminal import TerminalFacet
from fransys_model.vocab.roles import LINK_ROLES
from fransys_model.vocab.tables import conductors, facets_of, internal_links, items, terminals
lazy from fransys_model.vocab.aspects import AspectNode
lazy from fransys_model.vocab.connectivity import Conductor
lazy from fransys_model.vocab.core import Item, Terminal, Unit

from .designation import unit_list_context
from .facts.children import child_items
from .facts.closure import physical_nets
from .facts.conductor_facts import is_bridge
from .facts.part_pins import link_kind
from .facts.roles import port_boundary
from .far_ends import far_ends
from .indexes import build_indexes
from .lookups import conductors_by_role, require, scope_context
from .open_core_ends import open_ends_at
from .order import terminals_in_order
from .report_scope import terminal_strips, unit_strips
from .rows import TerminalRow
from .texts.context import PrintContext
from .texts.terminal_text import terminal_text

_GROUP_TERMINALS = 2  # a group needs two terminals
_SIDES = (TerminalBoundary.INTERNAL, TerminalBoundary.EXTERNAL)


def _bridged_runs(model: Model, rows: list[Id[Item]]) -> dict[Id[Item], int]:
    """Number the terminals `rows` (in row order) that `bridge` conductors bridge, from 1."""
    sets = _bridge_sets(model, rows)
    size: dict[Id[Item], int] = {}
    for terminal in rows:
        size[sets.find(terminal)] = size.get(sets.find(terminal), 0) + 1
    number: dict[Id[Item], int] = {}
    numbered: dict[Id[Item], int] = {}
    for terminal in rows:
        root = sets.find(terminal)
        if size[root] < _GROUP_TERMINALS:
            continue
        numbered.setdefault(root, len(numbered) + 1)
        number[terminal] = numbered[root]
    return number


def _bridge_sets(model: Model, rows: list[Id[Item]]) -> UnionFind[Id[Item]]:
    """The terminals `rows`, unioned across every bridge conductor whose two ends are both in `rows`."""
    members = set(rows)
    sets = UnionFind(rows)
    for conductor in conductors(model).values():
        if not is_bridge(model, conductor.id):
            continue
        ends = (item_of_port(model, conductor.a), item_of_port(model, conductor.b))
        if ends[0] in members and ends[1] in members:
            sets.union(ends[0], ends[1])
    return sets


def _near_ports(model: Model, terminal: Id[Item], role: TerminalBoundary) -> set[Id[Terminal]]:
    """`terminal`'s ports of `role`."""
    idx = build_indexes(model)
    return {
        port
        for function in idx.functions_by_item.get(terminal, ())
        for port in idx.ports_by_function.get(function, ())
        if port_boundary(model, port) is role
    }


def terminal_rows(
    model: Model,
    strip: Id[Item] | None = None,
    *,
    unit: Id[Unit] | None = None,
    context: Id[AspectNode] | None = None,
    design: bool = False,
) -> tuple[TerminalRow, ...]:
    """One `TerminalRow` per terminal of `strip`, or of every strip of the scope with `strip=None`.

    Strips are `terminal_strips`, or the `unit_strips` of `unit`; the terminals of a strip are in
    `order.terminals_in_order`.

    Args:
        model: The model to read.
        strip: The terminal strip item whose rows are built; `None` is every strip of the scope.
        unit: The unit whose own document prints the list, keyword-only; `None` for none.
        context: The location node the list prints for, keyword-only; ignored once `unit` has one.
        design: True for a unit design set: an end outside `unit` prints empty (`end_outside_nested_unit`).

    Raises:
        SchemaError: `strip` is not an item of `model`, or a far end's item has no designation.
    """
    if strip is None:
        strips = terminal_strips(model) if unit is None else unit_strips(model, unit)
        scoped = ((each, scope_context(model, each, unit, context)) for each in strips)
        return tuple(row for each, where in scoped for row in terminal_rows(model, each, unit=unit, context=where, design=design))
    require(items(model).get(strip), "item", strip)
    ctx = PrintContext(reading=unit, location=unit_list_context(model, unit, context), design=design)
    facets = {facet.subject: facet for facet in facets_of(model, TerminalFacet).values()}
    children = list(terminals_in_order(model, {child: facets[child] for child in child_items(model, strip) if child in facets}))
    groups = _bridged_runs(model, children)
    return tuple(_terminal_row(model, facets[child], groups.get(child), ctx) for child in children)


def _role_ends(model: Model, terminal: Id[Item], role: TerminalBoundary, ctx: PrintContext) -> tuple[tuple[Id[Conductor], ...], tuple[str, ...]]:
    """The landed conductors and the far-end texts on `role`'s side of `terminal`, open core ends included."""
    by_role = conductors_by_role(model, build_indexes(model), terminal)
    wired = tuple(c for c in by_role.get(role, ()) if not is_bridge(model, c))
    landed, ends = far_ends(model, _near_ports(model, terminal, role), wired, ctx)
    return landed, (*ends, *open_ends_at(model, terminal, role, unit=ctx.reading))


def _terminal_row(model: Model, facet: TerminalFacet, bridged_run: int | None, ctx: PrintContext) -> TerminalRow:
    """The `TerminalRow` of the terminal `facet` describes."""
    terminal = facet.subject
    own = {terminals(model)[port].template for role in _SIDES for port in _near_ports(model, terminal, role)}
    internal, internal_ends = _role_ends(model, terminal, TerminalBoundary.INTERNAL, ctx)
    external, external_ends = _role_ends(model, terminal, TerminalBoundary.EXTERNAL, ctx)
    kind = link_kind(internal_links(model).values(), own)
    return TerminalRow(
        terminal=terminal,
        designation=terminal_text(model, terminal, PrintContext(reading=ctx.reading)),
        group=facet.group,
        index=facet.index,
        internal=internal,
        external=external,
        internal_ends=internal_ends,
        external_ends=external_ends,
        bridged_run=bridged_run,
        feed_through=kind is not None and LINK_ROLES[kind].joins_net,
    )


def unconnected_ports(model: Model) -> tuple[Id[Terminal], ...]:
    """Every port whose physical net is a singleton, in id order (`physical_nets` is sorted).

    A conductor, a `conductive` link or a `Mate` reaching a port connects it; a declared
    `Node` does not, deliberately unlike `FUNCTION_HALF_CONNECTED`, which is about authoring intent.

    Args:
        model: The model to read.

    Returns:
        Every port with no other port on its physical net, sorted.
    """
    return tuple(net.ports[0] for net in physical_nets(model) if len(net.ports) == 1)
