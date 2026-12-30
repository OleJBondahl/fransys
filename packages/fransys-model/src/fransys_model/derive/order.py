"""The one module of reader-order keys: natural designation order, bom lines, lists (model-0189).

Reached as `fransys_model.derive.order.<name>`; `derive/__init__.py` re-exports only the names
`derive.__all__` already held. A key over a printed designation needs the model, so it lives here,
above `vocab`; the text key itself is the kernel's `natural_key` (NUMBER-SORT K7).
"""

from typing import TYPE_CHECKING, Any, Protocol, cast

from fransys_model.derive.designation import item_designation, port_designation
from fransys_model.derive.designation_label import terminal_of
from fransys_model.derive.document_sets import set_context
from fransys_model.derive.facts.children import child_items
from fransys_model.derive.facts.item_of_port import item_of_port
from fransys_model.derive.facts.item_predicates import is_plc_module
from fransys_model.derive.facts.roles import is_internal_port
from fransys_model.derive.facts.subjects import subject_kind
from fransys_model.derive.facts.unit_index import item_unit
from fransys_model.derive.instance_tag import instance_name, instance_tags
from fransys_model.derive.lookups import item_location, position_rank
from fransys_model.derive.order_authoring import functions_by_authoring_key
from fransys_model.derive.order_ladder import designation_key, function_order_text, ladder_key, pin_rungs
from fransys_model.derive.placement_reads import port_name
from fransys_model.kernel import (
    DIGEST_CACHE_SIZE,
    AuthoringKey,
    Finding,
    Id,
    Model,
    NaturalKey,
    SchemaError,
    digest_cached,
    natural_key,
)
from fransys_model.layout import DrawingSet, FrameCell, GroupSheet, ItemOrder, OrderHint, Page, layout_of, page_slice
from fransys_model.vocab.enums import SubjectKind
from fransys_model.vocab.tables import aspect_nodes, conductors, items, mates, terminals
from fransys_model.vocab.tables import units as units_table
lazy from fransys_model.derive.rows_drawn import ConductorEnd, MateEnd
lazy from fransys_model.derive.rows_series_parallel import SeriesRowPart
lazy from fransys_model.vocab.aspects import AspectNode
lazy from fransys_model.vocab.connectivity import Conductor
lazy from fransys_model.vocab.core import Function, Item, Terminal, Unit

if TYPE_CHECKING:
    from collections.abc import Iterable, Mapping, Sequence

    from _typeshed import SupportsRichComparison

    from fransys_model.derive.rows_baseline import BaselineEnd, Change
    from fransys_model.derive.rows_item_boxes import BoxCandidate
    from fransys_model.vocab.facets.terminal import TerminalFacet


__all__ = [
    "NaturalKey",
    "bom_sort_key",
    "box_lead",
    "change_key",
    "cores_in_lane_order",
    "deepest_node",
    "designation_key",
    "drawn_on_page",
    "finding_order_key",
    "findings_in_order",
    "first_seen",
    "function_order_text",
    "functions_by_authoring_key",
    "functions_in_order",
    "in_designation_order",
    "in_place_order",
    "ladder_key",
    "location_key",
    "locations_in_order",
    "natural_key",
    "order_hint_key",
    "parallel_order",
    "pin_rungs",
    "placement_key",
    "plc_channel_key",
    "plc_channel_tie",
    "plc_module_key",
    "plc_module_ranks",
    "plc_rack_key",
    "plc_racks",
    "port_designation_key",
    "port_tie_key",
    "reading_ranks",
    "series_part_key",
    "stub_far_order",
    "terminal_first",
    "throw_key",
    "unit_designation_key",
    "units_in_order",
]


class _Placed(Protocol):
    """A record with a place on a page."""

    @property
    def x(self) -> int: ...

    @property
    def y(self) -> int: ...


def change_key(change: Change) -> tuple[NaturalKey, str, str, NaturalKey, NaturalKey, tuple[str, ...], str]:
    """A baseline diff row's place: its subject in natural order, its field, then the rest of the row.

    The rest makes the key total: two keyed wires can print the same ends (R6262).
    """
    return (
        natural_key(change.subject),
        change.field,
        change.change,
        natural_key(change.before),
        natural_key(change.after),
        change.parts,
        change.detail,
    )


def box_lead(group: Sequence[BoxCandidate]) -> BoxCandidate:
    """A generic box's lead function: the candidate of the lowest key (R6262)."""
    lowest = min(c.key for c in group)
    return next(c for c in group if c.key == lowest)


def deepest_node(depth: Mapping[int, int], nodes: Iterable[int]) -> int | None:
    """The deepest of `nodes`, the larger node on a tie; `None` for none (R6262)."""
    return max(((depth[n], n) for n in nodes), default=(0, None))[1]


def first_seen[T](values: Iterable[T]) -> tuple[T, ...]:
    """`values` without repeats, each where it first appears (R6262)."""
    return tuple(dict.fromkeys(values))


def conductors_by_line(model: Model, found: Iterable[Id[Conductor]]) -> tuple[Id[Conductor], ...]:
    """`found` by the source line that made each, ties in id order: the order an engineer wrote them in."""
    return tuple(sorted(sorted(found), key=lambda c: (model.origins[c].file, model.origins[c].line)))


def terminal_first[T](ends: Sequence[T], terminals: Sequence[T]) -> list[T]:
    """`ends` with the first of its `terminals` moved to the front, the rest in their order (model-0235)."""
    return [*terminals[:1], *(one for one in ends if one not in terminals[:1])]


def functions_in_order(model: Model, keys: Iterable[Id[Function] | Id[Terminal]]) -> tuple[Id[Function] | Id[Terminal], ...]:
    """Function keys (or a pin view's port) in `ladder_key` order."""
    return tuple(sorted(keys, key=lambda key: ladder_key(model, key)))


def _port_place(model: Model, port: Id[Terminal]) -> tuple[Id[Unit] | None, Id[AspectNode] | None]:
    """Where a port's device is: its unit and its `+` location."""
    item = item_of_port(model, port)
    return item_unit(model, item), item_location(model, item)


def parallel_order(
    model: Model, ports: Iterable[Id[Terminal]], *, comes_from: Id[Terminal] | None = None, goes_to: Id[Terminal] | None = None
) -> tuple[Id[Terminal], ...]:
    """A parallel group's ports in wiring order: one place together, then designation.

    The place of `comes_from` is first and the place of `goes_to` last; the other places follow
    their first designation. A port listed twice stands once.
    """
    ranked = cast("tuple[Id[Terminal], ...]", functions_in_order(model, dict.fromkeys(ports)))
    start, end = (None if port is None else _port_place(model, port) for port in (comes_from, goes_to))
    seen: dict[object, int] = {}
    for port in ranked:
        seen.setdefault(_port_place(model, port), len(seen))
    turn = {place: (0 if place == start else 2 if place == end else 1, at) for place, at in seen.items()}
    return tuple(sorted(ranked, key=lambda port: turn[_port_place(model, port)]))


type _Block = tuple[Id[Unit] | None, Id[Item]]


def _block_key(model: Model, pair: _Block, *, cabled: bool) -> tuple[object, ...]:
    unit, subject = pair
    name = () if cabled else designation_key(model, subject)
    reading = (unit_designation_key(model, unit), units_table(model)[unit].key) if unit else ((), ())
    return (unit is not None, *reading, not cabled, name, items(model)[subject].key)


def blocks_in_print_order(model: Model, pairs: Iterable[_Block], *, cabled: set[_Block]) -> tuple[_Block, ...]:
    """Harness blocks in print order: absolute then units'; cable blocks by authoring key, then wire-only ones by designation."""
    return tuple(sorted(pairs, key=lambda pair: _block_key(model, pair, cabled=pair in cabled)))


def location_key(model: Model, node: Id[AspectNode]) -> tuple[NaturalKey, str]:
    """A `+` location's drawing-set order: its label in natural order, then the label (PAGE-02)."""
    label = aspect_nodes(model)[node].label.text
    return natural_key(label), label


def locations_in_order(model: Model, nodes: Iterable[Id[AspectNode]]) -> tuple[Id[AspectNode], ...]:
    """`nodes` in the order the drawing sets of a unit follow: by `location_key`, then the authoring key."""
    return tuple(sorted(nodes, key=lambda node: (location_key(model, node), aspect_nodes(model)[node].key)))


def unit_designation_key(model: Model, unit: Id[Unit]) -> NaturalKey:
    """A unit's drawing-set order: its instance designation, naturally (`-U2` before `-U10`)."""
    return natural_key(instance_name(instance_tags(model, unit, None)))


def units_in_order(model: Model, units: Iterable[Id[Unit]]) -> tuple[Id[Unit], ...]:
    """`units` as their drawing sets follow the top level: by `unit_designation_key`, then the authoring key."""
    return tuple(sorted(units, key=lambda unit: (unit_designation_key(model, unit), units_table(model)[unit].key)))


def throw_key(model: Model, port: Id[Terminal]) -> NaturalKey:
    """A throw's place at its common: its marking in natural order (`B2` before `B10`); one function's port names are distinct."""
    return natural_key(port_name(model, port))


def port_designation_key(model: Model, port: Id[Terminal], *, unit: Id[Unit] | None = None) -> NaturalKey:
    """`natural_key` of `port`'s printed designation: the one spelling of "ports by designation"."""
    return natural_key(port_designation(model, port, unit=unit))


def _pin_order[K: AuthoringKey](pin: tuple[str, str, K]) -> tuple[NaturalKey, NaturalKey, K]:
    designation, name, key = pin
    return natural_key(designation), natural_key(name), key


def _first_pin_order[K: AuthoringKey](
    net: tuple[tuple[str, ...], list[tuple[str, str, K]]],
) -> tuple[NaturalKey, NaturalKey, K]:
    _, pins = net
    first, *_ = pins
    return _pin_order(first)


def nets_in_order[K: AuthoringKey](
    nets: Iterable[tuple[Iterable[str], Iterable[tuple[str, str, K]]]],
) -> list[tuple[tuple[str, ...], list[tuple[str, str, K]]]]:
    """Nets of `(names, (designation, pin, key) pins)` as the nets list numbers them: by each net's first pin.

    Each name once and every list in natural order; the authoring key settles equal texts.
    """
    held = [(tuple(sorted(sorted(set(names)), key=natural_key)), sorted(pins, key=_pin_order)) for names, pins in nets]
    return sorted(held, key=_first_pin_order)


def port_groups_in_order(model: Model, groups: Iterable[Iterable[Id[Terminal]]]) -> tuple[tuple[Id[Terminal], ...], ...]:
    """Terminal groups in authored order: each group's ports, then the groups, by the ports' authoring keys; no Id orders them."""
    inner = (tuple(sorted(g, key=lambda p: terminals(model)[p].key)) for g in groups)
    return tuple(sorted(inner, key=lambda g: tuple(terminals(model)[p].key for p in g)))


def port_tie_key(model: Model, port: Id[Terminal]) -> tuple[NaturalKey, bool, str, AuthoringKey]:
    """One total order of ports, with no Id: printed designation, internal side first, port name, authoring key."""
    record = terminals(model)[port]
    return port_designation_key(model, port), not is_internal_port(model, port), record.name, record.key


def first_terminal_port(model: Model, terminal_ports: Iterable[Id[Terminal]]) -> Id[Terminal]:
    """The port a terminal function's tag names: the internal side first, then the port name."""
    return min(terminal_ports, key=lambda port: port_tie_key(model, port)[1:])


def in_designation_order(model: Model, listed: Iterable[Id[Item]]) -> tuple[Id[Item], ...]:
    """`listed` sorted by `natural_key` of its designation (`-X2` before `-X10`), then the authoring key."""
    return tuple(sorted(listed, key=lambda item: (designation_key(model, item), items(model)[item].key)))


def terminals_in_order(model: Model, facets: Mapping[Id[Item], TerminalFacet]) -> tuple[Id[Item], ...]:
    """The terminals of `facets` in a strip's order: group in natural order, index, then authoring key."""
    return tuple(sorted(facets, key=lambda t: (natural_key(facets[t].group), facets[t].index, items(model)[t].key)))


def bom_sort_key(model: Model, item: Id[Item]) -> tuple[NaturalKey, str, int]:
    """Sort key for one item within a `bom_lines` line's `designations`.

    A terminal with a parent sorts `(its strip's item_designation, its own group, its own
    index)`: by strip, then group, then index. `group`/`index` come straight off the
    `TerminalFacet`, never re-parsed from rendered text, so `"L1:10"` sorts after `"L1:2"`. Any
    other item sorts `(natural_key(its own item_designation), "", 0)`: digit runs by value
    (`-K2`, `-K10`).

    Raises:
        SchemaError: as `item_designation`.
    """
    record = items(model).get(item)
    t = terminal_of(model, item)
    if record is not None and record.parent is not None and t is not None:
        return (designation_key(model, record.parent), t.group, t.index)
    return (designation_key(model, item), "", 0)


def plc_racks(model: Model) -> frozenset[Id[Item]]:
    """The racks: every item with a `PLC_MODULE` child (`is_plc_module`)."""
    return frozenset(one.parent for one in items(model).values() if one.parent is not None and is_plc_module(model, one))


type ChannelTie = tuple[int, NaturalKey, AuthoringKey]
type ModuleKey = tuple[tuple[int, int], NaturalKey, tuple[str, ...]]


def plc_module_key(module: Item) -> ModuleKey:
    """Sort key of a PLC module in its rack: `position=`, else its own tag in natural order.

    The tag is the module's own designation without any block prefix, so renaming a function
    block never moves it (model-0259). The authoring key only breaks a tie.
    """
    return position_rank(module), natural_key("" if module.tag is None else module.tag.text), module.key


@digest_cached(DIGEST_CACHE_SIZE)
def plc_module_ranks(model: Model) -> frozendict[Id[Item], int]:
    """Each PLC module's place in the one order of modules: its rack, then `plc_module_key`.

    Ranks run from 0 over every module of every rack. The layout core iterates by them (R468).
    """
    known = items(model)
    modules = []
    for rack in sorted(plc_racks(model), key=lambda r: plc_rack_key(known[r])):
        found = [i for i in child_items(model, rack) if is_plc_module(model, known[i])]
        modules.extend(sorted(found, key=lambda i: plc_module_key(known[i])))
    return frozendict(zip(modules, range(len(modules)), strict=True))


plc_rack_key = plc_module_key  # a rack sorts like a module: `position=`, else its own tag, no block prefix (model-0259)


def plc_channel_tie(number: int, function: Function) -> ChannelTie:
    """Sort key of a channel within a module: its number, then the part's own function name.

    DI 1 and DO 1 share number 1; the template name (`di_1`, `do_1`) is the part's, so no id,
    which hashes the block tag, decides the tie. The function's authoring key only breaks a repeat.
    """
    return number, natural_key(function.name), function.key


def plc_channel_key(
    model: Model, racks: frozenset[Id[Item]], item: Id[Item], number: int, function: Function
) -> tuple[int, ModuleKey | NaturalKey, int, ModuleKey, ChannelTie]:
    """Sort key of a PLC channel: the one order of the PLC list's tables and rows (model-0194).

    Racks by designation; in a rack its own channels, then each module by `plc_module_key`;
    channels by `plc_channel_tie`. Last come the channels on an item in no rack, by item
    designation. `racks` is `plc_racks(model)`.
    """
    record = items(model)[item]
    tail = plc_channel_tie(number, function)
    if item in racks:
        return (0, plc_rack_key(record), 0, ((0, 0), natural_key(""), ()), tail)
    if record.parent in racks and is_plc_module(model, record):
        return (0, plc_rack_key(items(model)[record.parent]), 1, plc_module_key(record), tail)
    return (1, designation_key(model, item), 0, ((0, 0), natural_key(""), ()), tail)


def reading_ranks[K](points: Mapping[K, tuple[int, int]]) -> dict[K, int]:
    """Each key's reading rank from 0 over its `(y, x)`; a tie goes by arrival."""
    keys = sorted(points, key=lambda one: points[one])
    return {key: rank for rank, key in enumerate(keys)}


def in_place_order[T](found: Iterable[tuple[int, int, T]]) -> tuple[T, ...]:
    """The `(y, x, thing)` triples' things top-down, left to right; a tie keeps arrival order.

    The draw order of a page's elements: no id, which follows the instance path, decides it
    (NUMBER-SORT), so a rename leaves the bytes of a drawing unchanged.
    """
    return tuple(thing for _, _, thing in sorted(found, key=lambda one: one[:2]))


def series_part_key(part: SeriesRowPart) -> NaturalKey:
    """A part of a parallel by its first symbol key, in natural order (SERIES-PARALLEL SP2)."""
    while not isinstance(part, str):
        part = part.parts[0]
    return natural_key(part)


def _local_designation(model: Model, record: object, unit: Id[Unit] | None) -> NaturalKey:
    """`natural_key` of the designation `record` prints in `unit`'s own document, else of `""`.

    A record that names no `port`, or an item that prints none, keys as the empty text.
    """
    try:
        if (port := getattr(record, "port", None)) is not None:
            return port_designation_key(model, port, unit=unit)
    except SchemaError:  # an item that prints no designation: the numbering finding names it
        pass
    return natural_key("")


def drawn_on_page[R: _Placed](model: Model, record_type: type[R], page: Page) -> tuple[R, ...]:
    """The page's `record_type` records in drawn order: top-down, left to right, then designation.

    A tie breaks on the designation as printed within the unit, then on the order it came in.
    """
    unit = set_context(layout_of(model, DrawingSet)[page.drawing_set])
    return tuple(
        sorted(
            page_slice(model, record_type, page),
            key=lambda one: (one.y, one.x, _local_designation(model, one, unit)),
        )
    )


def _printed(model: Model, subject: Id[Any]) -> str | None:
    """The subject's printed designation, or `None` for a kind that prints none or cannot."""
    try:
        if subject_kind(subject) is SubjectKind.ITEM:
            return item_designation(model, subject)
        if subject_kind(subject) is SubjectKind.PORT:
            return port_designation(model, subject)
    except SchemaError:  # an unnumbered item or strip: the numbering finding names it
        return None
    return None


def finding_order_key(model: Model, finding: Finding) -> tuple[int, NaturalKey | tuple[()]]:
    """Sort key of one finding within its code: natural order of its first printing subject.

    Subjects are stored in `Id` order, so the first one may be a facet that prints nothing; the
    key reads the first subject that prints a designation. A finding with none sorts after those
    that do.
    """
    text = next((one for s in finding.subjects if (one := _printed(model, s)) is not None), None)
    return (1, ()) if text is None else (0, natural_key(text))


def findings_in_order(model: Model, findings: Iterable[Finding]) -> list[Finding]:
    """`findings` in print order: `finding_order_key`, then the message."""
    return sorted(findings, key=lambda f: (finding_order_key(model, f), f.message))


def placement_key(model: Model, page: Id[Page], cell: FrameCell) -> tuple[int, int, int, str]:
    """A placement's place in a list: its drawing set, its page number, then its frame cell (column, row) (R1571)."""
    placed = layout_of(model, Page)[page]
    return layout_of(model, DrawingSet)[placed.drawing_set].number, placed.number, cell.column, cell.row


def stub_far_order(model: Model, ends: Iterable[ConductorEnd | MateEnd]) -> list[ConductorEnd | MateEnd]:
    """A stub's ends in print order: a conductor end before a mate end (S3), the far and near ports' printed designations, then the key (R1581).

    The first end is the one a pin names its carrier by: `far_port` reads it.
    """
    return sorted(
        ends, key=lambda e: (isinstance(e, MateEnd), port_designation_key(model, e.far), port_designation_key(model, e.port), _end_key(model, e))
    )


def _end_key(model: Model, end: ConductorEnd | MateEnd) -> tuple[str, ...]:
    """A conductor end's own key, a mate end's mate id."""
    return mates(model)[end.mate].key if isinstance(end, MateEnd) else conductors(model)[end.conductor].key


def mate_ends_in_order(pairs: Iterable[Sequence[BaselineEnd]]) -> list[list[BaselineEnd]]:
    """A listing's mates: each one's two ends by text, then the mates by those texts, naturally (R7462)."""
    ordered = (sorted(pair, key=lambda end: end.text) for pair in pairs)
    return sorted(ordered, key=lambda pair: [natural_key(end.text) for end in pair])


def cores_in_lane_order(model: Model, index: Mapping[Id[Conductor], int], found: Iterable[Id[Conductor]]) -> list[Id[Conductor]]:
    """A line's conductors by core index (a wire past the cores has none and goes first), then the ladder."""
    return sorted(found, key=lambda c: (index.get(c, 0), ladder_key(model, c)))


def order_hint_key(hint: OrderHint | ItemOrder | GroupSheet) -> AuthoringKey:
    """An order hint's or sheet's place in a list: its authoring key (model-0366)."""
    return hint.key


def far_end_key[P: SupportsRichComparison, K](top_places: tuple[P, ...], core_key: K) -> tuple[bool, P | tuple[()], K]:
    """A cable end's pin or row key: by the first top place its cores land on, else by core key.

    A top-row pin has no top place, so it runs in core order; a far-end pin follows the top
    pins its cores land on, so no lead crosses (CABLE-DRAWING, designer R3986).
    """
    return (not top_places, min(top_places, default=()), core_key)
