"""Terminals, conductors and ports: the queries that read a strip and its wiring.

See design/derive-queries.md.

Results are `tuple`s (or one `frozendict`), sorted by an explicit key so insertion order into
`model` never shows through (CLAUDE.md invariant 7).
"""

from fransys_model.derive.facts.item_of_port import item_of_port
from fransys_model.kernel import Id, Model, UnionFind
from fransys_model.vocab.enums import PortBoundary
from fransys_model.vocab.facets.terminal import TerminalFacet
from fransys_model.vocab.tables import conductors, facets_of, items
lazy from fransys_model.vocab.aspects import AspectNode
lazy from fransys_model.vocab.core import Item, Port, Unit

from .designation import unit_list_context
from .facts.children import child_items
from .facts.closure import physical_nets
from .facts.conductor_facts import is_bridge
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


def _jumper_groups(model: Model, rows: list[Id[Item]]) -> dict[Id[Item], int]:
    """Number the terminals `rows` (in row order) that `jumper` conductors bridge, from 1."""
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


def _near_ports(model: Model, terminal: Id[Item], role: PortBoundary) -> set[Id[Port]]:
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
) -> tuple[TerminalRow, ...]:
    """One `TerminalRow` per terminal of `strip`, or of every strip of the scope with `strip=None`.

    Strips are `terminal_strips`, or the `unit_strips` of `unit`; the terminals of a strip are in
    `order.terminals_in_order`.

    Args:
        model: The model to read.
        strip: The terminal strip item whose rows are built; `None` is every strip of the scope.
        unit: The unit whose own document prints the list, keyword-only; `None` for none.
        context: The location node the list prints for, keyword-only; ignored once `unit` has one.

    Raises:
        SchemaError: `strip` is not an item of `model`, or a far end's item has no designation.
    """
    if strip is None:
        strips = terminal_strips(model) if unit is None else unit_strips(model, unit)
        return tuple(row for each in strips for row in terminal_rows(model, each, unit=unit, context=scope_context(model, each, unit, context)))
    require(items(model).get(strip), "item", strip)
    context = unit_list_context(model, unit, context)
    idx = build_indexes(model)
    facets = {facet.subject: facet for facet in facets_of(model, TerminalFacet).values()}
    children = list(terminals_in_order(model, {child: facets[child] for child in child_items(model, strip) if child in facets}))
    groups = _jumper_groups(model, children)
    rows = []
    for child in children:
        by_role = conductors_by_role(model, idx, child)
        ends = {
            role: far_ends(
                model,
                _near_ports(model, child, role),
                tuple(c for c in by_role.get(role, ()) if not is_bridge(model, c)),
                unit=unit,
                context=context,
            )
            for role in (PortBoundary.INTERNAL, PortBoundary.EXTERNAL)
        }
        internal, internal_ends = ends[PortBoundary.INTERNAL]
        external, external_ends = ends[PortBoundary.EXTERNAL]
        rows.append(
            TerminalRow(
                terminal=child,
                designation=terminal_text(model, child, PrintContext(reading=unit)),
                group=facets[child].group,
                index=facets[child].index,
                internal=internal,
                external=external,
                internal_ends=(
                    *internal_ends,
                    *open_ends_at(model, child, PortBoundary.INTERNAL, unit=unit),
                ),
                external_ends=(
                    *external_ends,
                    *open_ends_at(model, child, PortBoundary.EXTERNAL, unit=unit),
                ),
                jumper_group=groups.get(child),
            )
        )
    return tuple(rows)


def unconnected_ports(model: Model) -> tuple[Id[Port], ...]:
    """Every port whose physical net is a singleton, in id order (`physical_nets` is sorted).

    A conductor, a `conductive` link or a `Mate` reaching a port connects it; a declared
    `Net` does not, deliberately unlike `FUNCTION_HALF_CONNECTED`, which is about authoring intent.

    Args:
        model: The model to read.

    Returns:
        Every port with no other port on its physical net, sorted.
    """
    return tuple(net.ports[0] for net in physical_nets(model) if len(net.ports) == 1)
