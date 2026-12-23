"""Net closure: the physical nets, computed from conductors, links and mates (connectivity.md).

A fact of `derive`: the checks import it from here (EL-3).
"""

import dataclasses
from typing import TYPE_CHECKING, Final, Literal
lazy from collections.abc import Callable, Iterable, Iterator, Sequence

from fransys_model.derive.facts.contacts import link_state
from fransys_model.derive.facts.item_of_port import item_of_port
from fransys_model.derive.facts.joins import port_joins
from fransys_model.derive.facts.mates import mate_pairs
from fransys_model.derive.facts.units import enclosing_boards, is_sole_unit_root
from fransys_model.kernel import DIGEST_CACHE_SIZE, Id, Model, digest_cached, value
from fransys_model.vocab.core import Function, Terminal
from fransys_model.vocab.tables import (
    HasTables,
    conductors,
    functions,
    internal_links,
    nodes,
    supply_of_potential,
    terminals,
)
lazy from fransys_model.vocab.core import Item
lazy from fransys_model.vocab.roles_types import LinkRole
lazy from fransys_model.vocab.templates import InternalLink

from .components import components
from .net_facts import net_potential
from .roles import link_role

if TYPE_CHECKING:
    from fransys_model.vocab.templates import TerminalTemplate

# The links each closure joins, read from the link's role: the physical net joins `joins_net`; a
# rail also passes a `switched` link (every contact closed) and a `protective` one (closed in
# service), which the physical net stops at.


def _physical(role: LinkRole) -> bool:
    """Whether a link of `role` joins the physical net."""
    return role.joins_net


def _rail(role: LinkRole) -> bool:
    """Whether a rail passes a link of `role`."""
    return role.passes_rail


def any_link(_role: LinkRole) -> bool:
    """Every link."""
    return True


# What a rail needs to reach a port: the state each item on its way must be in. An empty
# condition needs nothing. A condition that names one item in two states can never hold.
type Condition = frozenset[tuple[Id[Item], Literal["rest", "operated"]]]
_ALWAYS: Final[Condition] = frozenset()


@value
class PhysicalNet:
    """One physical net: a maximal set of ports joined by real connectivity.

    Distinct from `vocab.connectivity.Node`, which is declared intent. `ports` is sorted
    by id, so two closures over the same physical wiring compare equal regardless of
    which port the union-find happened to visit first.

    Attributes:
        ports: The net's ports, sorted by id.
    """

    ports: tuple[Id[Terminal], ...]


@dataclasses.dataclass(frozen=True, slots=True)
class _Closure:
    """The nets, sorted, and each port's net, for the one digest."""

    nets: tuple[PhysicalNet, ...]
    by_port: frozendict[Id[Terminal], PhysicalNet]


@dataclasses.dataclass(frozen=True, slots=True)
class LinkGroup:
    """The ports one link of one item ties together, with the item and function it acts in.

    `function` is the function of the first port, the one `link_state` is asked about.
    Returned by `link_groups`.
    """

    link: InternalLink
    item: Id[Item]
    function: Id[Function]
    ports: tuple[Id[Terminal], ...]


def link_groups(model: HasTables, select: Callable[[LinkRole], bool] = any_link) -> Iterator[LinkGroup]:
    """Yield, per item, the ports whose templates a link whose role `select` accepts connects.

    The one home of the grouping. The scope is the item, not the function: a link is a part fact.
    Each group is one port of the first template plus the item's ports of the second.
    """
    item_of = {function.id: function.item for function in functions(model).values()}
    by_item_template: dict[tuple[Id[Item], Id[TerminalTemplate]], list[Id[Terminal]]] = {}
    by_template: dict[Id[TerminalTemplate], list[Terminal]] = {}
    for port in terminals(model).values():
        if port.template is not None:
            by_item_template.setdefault((item_of[port.function], port.template), []).append(port.id)
            by_template.setdefault(port.template, []).append(port)
    for link in internal_links(model).values():
        if not select(link_role(model, link.id)):
            continue
        for first in by_template.get(link.a, ()):
            item = item_of[first.function]
            others = by_item_template.get((item, link.b), ())
            yield LinkGroup(link, item, first.function, (first.id, *others))


def mate_joins(model: HasTables) -> Iterator[Sequence[Id[Terminal]]]:
    """Yield each header join's two ports, then each mate's pairs."""
    yield from port_joins(model)
    yield from ((a, b) for _, a, b in mate_pairs(model))


def board_of_ports(model: HasTables, net_ports: Iterable[Id[Terminal]]) -> Id[Item] | None:
    """The innermost board that is the whole content of its own unit and holds every port's item; `None` when none does.

    The one board intersection: traces join the pieces of a declared net on it, and a net across it needs no conductor.
    """
    common: list[Id[Item]] | None = None
    for port in net_ports:
        mine = [b for b in enclosing_boards(model, item_of_port(model, port)) if is_sole_unit_root(model, b)]
        common = mine if common is None else [b for b in common if b in mine]
    return common[-1] if common else None


def board_nets(model: HasTables) -> tuple[tuple[Id[Terminal], ...], ...]:
    """The traces of each declared net on a board that is the whole of its unit: what no conductor joins.

    One port of each piece its conductors join, so a net all wired has no trace.
    """
    wired = components((), ((c.a, c.b) for c in conductors(model).values()))
    piece = {port: found[0] for found in wired for port in found}
    declared = (n.ports for n in nodes(model).values() if board_of_ports(model, n.ports) is not None)
    traces = (tuple({piece.get(port, port): port for port in ports}.values()) for ports in declared)
    return tuple(trace for trace in traces if len(trace) > 1)


def required_groups(model: HasTables) -> tuple[tuple[Id[Terminal], ...], ...]:
    """The port groups the model joins: each conductor's two ends, each conductive link's ports and each mate join.

    The one list of what the physical nets are closed over; the drawing reads `drawn_groups`.
    """
    groups: list[tuple[Id[Terminal], ...]] = [(c.a, c.b) for c in conductors(model).values()]
    groups += [g.ports for g in link_groups(model, _physical)]
    groups += [tuple(m) for m in mate_joins(model)]
    groups += board_nets(model)
    return tuple(groups)


def _nets_from(groups: Iterable[Sequence[Id[Terminal]]]) -> tuple[PhysicalNet, ...]:
    """The nets of `groups`: each net's ports sorted, the nets sorted by their `ports`."""
    return tuple(
        sorted(
            (PhysicalNet(ports=tuple(sorted(group))) for group in groups),
            key=lambda net: net.ports,
        )
    )


def joined_nets(model: HasTables, groups: Iterable[Sequence[Id[Terminal]]]) -> tuple[PhysicalNet, ...]:
    """Every port of `model` unioned through `groups`: the one builder of the physical and the drawn nets."""
    return _nets_from(components(terminals(model), groups))


@digest_cached(DIGEST_CACHE_SIZE)
def _closure(model: HasTables) -> _Closure:
    joined = joined_nets(model, required_groups(model))
    return _Closure(nets=joined, by_port=frozendict({port: net for net in joined for port in net.ports}))


def physical_nets(model: HasTables) -> tuple[PhysicalNet, ...]:
    """Union-find `model`'s ports into physical nets.

    Ports join through `Conductor`s, `conductive` `InternalLink`s (per item, through each port's
    `TerminalTemplate`) and `Mate`s (equal port names). `switched` links never join, so a relay's coil
    and contact stay separate nets. A port with no connectivity or no template is its own singleton
    `PhysicalNet`. Sorted by each net's `ports`, so record order never matters; cached on
    `model.digest`.

    Args:
        model: The model to read.

    Returns:
        Every physical net, sorted by its own `ports` tuple.
    """
    return _closure(model).nets


def net_of(model: Model, port: Id[Terminal]) -> PhysicalNet | None:
    """The `PhysicalNet` containing `port`, or `None` if `port` is not a port of `model`.

    Args:
        model: The model to read.
        port: The port whose physical net is looked up.

    Returns:
        `port`'s `PhysicalNet`, or `None` when `port` is not a port of `model`.
    """
    return _closure(model).by_port.get(port)


def _joins(model: Model) -> Iterator[tuple[Sequence[Id[Terminal]], LinkGroup | None]]:
    """The port groups the rail closure joins, each with its link group (`None` for a conductor or mate)."""
    for conductor in conductors(model).values():
        yield (conductor.a, conductor.b), None
    for group in link_groups(model, _rail):
        yield group.ports, group
    for pair in mate_joins(model):
        yield pair, None


def _adjacency(model: Model) -> dict[Id[Terminal], set[Id[Terminal]]]:
    """Each port's neighbours through the rail closure's conductors, mates and links.

    Every group is made a clique, so a blocked port never cuts the rest of its group off as a hub.
    """
    edges: dict[Id[Terminal], set[Id[Terminal]]] = {}
    for members, _ in _joins(model):
        for member in members:
            edges.setdefault(member, set()).update(members)
    return edges


def _condition(model: Model, group: LinkGroup) -> Condition:
    """What a rail needs to pass `group`'s link: its item in the link's state, or nothing.

    A `both` link, a conductive link and every link that no contact state governs need nothing.
    """
    state = link_state(model, group.function, group.link.id)
    return _ALWAYS if state == "both" else frozenset({(group.item, state)})


def _conditional_adjacency(model: Model) -> dict[Id[Terminal], dict[Id[Terminal], set[Condition]]]:
    """`_adjacency` with each edge labelled by the conditions of the groups that make it.

    A link's clique carries the link's `_condition`, conductors and mates the empty one.
    Two ports tied by two groups have both labels.
    """
    edges: dict[Id[Terminal], dict[Id[Terminal], set[Condition]]] = {}
    for members, group in _joins(model):
        condition = _ALWAYS if group is None else _condition(model, group)
        for member in members:
            joined = edges.setdefault(member, {})
            for other in members:
                if other != member:
                    joined.setdefault(other, set()).add(condition)
    return edges


def _blocks(own: frozenset[Id[Terminal]], declared: frozenset[Id[Terminal]], port: Id[Terminal]) -> bool:
    """Whether a rail whose own ports are `own` may not enter `port`.

    The one place of the rule: only a net that carries another supplied rail blocks.
    `declared` holds its ports; a net with no potential, or one in no supply, is transparent.
    """
    return port in declared and port not in own


def _rail_sources(model: Model) -> dict[str, set[Id[Terminal]]]:
    """A rail's own ports: the physical nets of the nets that carry it (model-0140)."""
    known = terminals(model)
    sources: dict[str, set[Id[Terminal]]] = {}
    for net in nodes(model).values():
        potential = net_potential(model, net.id)
        if potential is not None and supply_of_potential(model, potential) is not None:
            own = sources.setdefault(potential, set())
            for port in (p for p in net.ports if p in known):
                physical = net_of(model, port)
                own.update(physical.ports if physical else (port,))
    return sources


def rail_reach(
    adjacent: dict[Id[Terminal], set[Id[Terminal]]], declared: frozenset[Id[Terminal]], own: frozenset[Id[Terminal]]
) -> frozenset[Id[Terminal]]:
    """The ports a rail whose own ports are `own` reaches through `adjacent`, never entering another rail's `declared` ports."""
    reached, todo = set(own), list(own)
    while todo:
        for neighbour in adjacent.get(todo.pop(), ()):
            if neighbour not in reached and not _blocks(own, declared, neighbour):
                reached.add(neighbour)
                todo.append(neighbour)
    return frozenset(reached)


@digest_cached(DIGEST_CACHE_SIZE)
def _rails(model: Model) -> frozendict[Id[Terminal], frozenset[str]]:
    sources = _rail_sources(model)
    declared = frozenset(port for start in sources.values() for port in start)
    adjacent = _adjacency(model)
    carried: dict[Id[Terminal], set[str]] = {}
    for rail, start in sources.items():
        for port in rail_reach(adjacent, declared, frozenset(start)):
            carried.setdefault(port, set()).add(rail)
    return frozendict({port: frozenset(rails) for port, rails in carried.items()})


def port_rails(model: Model, port: Id[Terminal]) -> frozenset[str]:
    """The rails `port` carries: the empty set for a port that carries none or is not in `model`.

    A rail is a potential some `SupplySystem` declares and a declared `Node` carries. Each spreads
    from its nets' ports through conductors, mates, `conductive` and `switched` links (contacts
    counted closed) but never enters a net carrying another rail. A changeover's common reached
    from two rails carries both. Only structure is read, never a port name. Which rails stand at
    once: `rail_pairs`. Cached on `model.digest`.

    Args:
        model: The model to read.
        port: The port whose rails are looked up.

    Returns:
        The names of the rails `port` carries.
    """
    return _rails(model).get(port, frozenset[str]())


@dataclasses.dataclass(frozen=True, slots=True)
class _RailStates:
    """For one digest, each rail at each port with its minimal conditions, and ports by function.

    `by_function` lists, sorted, only the ports that carry a rail.
    """

    at_port: frozendict[Id[Terminal], frozendict[str, frozenset[Condition]]]
    by_function: frozendict[Id[Function], tuple[Id[Terminal], ...]]


def _consistent(condition: Condition) -> bool:
    """Whether `condition` names no item in two states."""
    return len({item for item, _ in condition}) == len(condition)


def _spread(
    own: frozenset[Id[Terminal]],
    declared: frozenset[Id[Terminal]],
    edges: dict[Id[Terminal], dict[Id[Terminal], set[Condition]]],
) -> dict[Id[Terminal], list[Condition]]:
    """The minimal conditions under which a rail whose own ports are `own` reaches each port.

    Same reach and blocking as `_rails`; a path naming one item in two states is dropped.
    Per port only the minimal conditions are kept, an antichain under subset.
    """
    held: dict[Id[Terminal], list[Condition]] = {port: [_ALWAYS] for port in own}
    todo = [(port, _ALWAYS) for port in own]
    while todo:
        port, condition = todo.pop()
        for neighbour, labels in edges.get(port, {}).items():
            if _blocks(own, declared, neighbour):
                continue
            for label in labels:
                grown = condition | label
                kept = held.get(neighbour, [])
                if not _consistent(grown) or any(other <= grown for other in kept):
                    continue
                held[neighbour] = [*(other for other in kept if not grown <= other), grown]
                todo.append((neighbour, grown))
    return held


@digest_cached(DIGEST_CACHE_SIZE)
def _rail_states(model: Model) -> _RailStates:
    sources = _rail_sources(model)
    declared = frozenset(port for start in sources.values() for port in start)
    edges = _conditional_adjacency(model)
    at_port: dict[Id[Terminal], dict[str, frozenset[Condition]]] = {}
    for rail, start in sources.items():
        for port, conditions in _spread(frozenset(start), declared, edges).items():
            at_port.setdefault(port, {})[rail] = frozenset(conditions)
    known = terminals(model)
    by_function: dict[Id[Function], list[Id[Terminal]]] = {}
    for port in sorted(at_port):
        by_function.setdefault(known[port].function, []).append(port)
    return _RailStates(
        at_port=frozendict({port: frozendict(rails) for port, rails in at_port.items()}),
        by_function=frozendict({function: tuple(found) for function, found in by_function.items()}),
    )


def _agree(first: Iterable[Condition], second: Iterable[Condition]) -> bool:
    """Whether some condition of `first` and some of `second` can hold together."""
    return any(_consistent(a | b) for a in first for b in second)


def rail_pairs(model: Model, function: Id[Function]) -> frozenset[tuple[str, str]]:
    """The pairs `(low, high)` of rail names, `low < high`, that can stand across `function`.

    Two rails at two different ports of the function, whose conditions agree (no item in two
    states). A `rest` link needs its item at rest, an `operated` link operated, `both` nothing; a
    link only adds a condition, never blocks. Two rails at one port are never a pair. Known limit:
    all contacts of one item move together, so a pair may be missed (it errs towards silence).

    Args:
        model: The model to read.
        function: The function whose standing rail pairs are found.

    Returns:
        Every pair `(low, high)` of rail names that can stand across `function`; empty for a
        function with no pair, an unknown function, or no rail.
    """
    states = _rail_states(model)
    found: set[tuple[str, str]] = set()
    at = [states.at_port[port] for port in states.by_function.get(function, ())]
    for index, first in enumerate(at):
        for second in at[index + 1 :]:
            for a, conditions_a in first.items():
                for b, conditions_b in second.items():
                    pair = (a, b) if a < b else (b, a)
                    if a != b and pair not in found and _agree(conditions_a, conditions_b):
                        found.add(pair)
    return frozenset(found)


def rest_rails(model: Model, port: Id[Terminal]) -> frozenset[str]:
    """The rails `port` carries with every contact at rest: some minimal condition of the rail has no operated item.

    Sibling of `port_rails`, which counts every contact closed. A rail that needs no state
    (a conductor, a fuse) is in; one behind a normally open contact is out. Cached on `model.digest`.
    """
    states = _rail_states(model).at_port.get(port, {})
    return frozenset(rail for rail, found in states.items() if any(all(state == "rest" for _, state in c) for c in found))


def port_groups(groups: Iterable[Sequence[Id[Terminal]]]) -> tuple[PhysicalNet, ...]:
    """Union-find over caller-given `groups`: each group's own ports become one connected set.

    A caller-scoped sibling of `physical_nets`: the caller decides what is connected, no more.
    Sorted like `physical_nets`, by each group's sorted `ports`; not cached.
    """
    fixed = [tuple(group) for group in groups]
    return _nets_from(components({port for group in fixed for port in group}, fixed))
