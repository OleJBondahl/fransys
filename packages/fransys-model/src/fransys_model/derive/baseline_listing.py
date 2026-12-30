"""The listing writer: the sorted row builders and `listing`."""

from typing import TYPE_CHECKING

from fransys_kernel import decimal_text
from fransys_model.derive.facade_reads import mpn_text
from fransys_model.derive.facts.conductor_unit import conductor_unit
from fransys_model.derive.facts.unit_index import item_unit, unit_index
from fransys_model.derive.facts.units import external, is_sole_unit_root
from fransys_model.derive.indexes import build_indexes
from fransys_model.vocab.facets.wire import WireFacet
from fransys_model.vocab.tables import (
    boundaries as boundaries_table,
)
from fransys_model.vocab.tables import (
    conductors,
    facets_of,
    functions,
    items,
    mates,
    nodes,
    parts,
    terminals,
)
from fransys_model.vocab.tables import units as units_table
lazy from fransys_model.kernel import Id, Model
lazy from fransys_model.vocab.core import Item, Unit

from .baseline_designation import (
    cross_function_end,
    cross_port_end,
    function_end,
    nested_instance_name,
    net_port_end,
    unit_designation,
)
from .baseline_facts import fact_rows
from .baseline_item_order import item_order, num_key
from .baseline_keys import listing_key
from .baseline_rules import CURRENT, ListingRules
from .cable_cores import conductor_colour, cores_by_cable
from .designation import is_own_unit_root
from .facts.net_facts import net_class_name, net_potential
from .lookups import lowest_common_unit
from .order import NaturalKey, mate_ends_in_order, natural_key
from .release_identity import release_identity
from .rows_baseline import (
    BaselineBoundary,
    BaselineConductor,
    BaselineEnd,
    BaselineItem,
    BaselineMate,
    BaselineNestedUnit,
    BaselineNet,
    BaselineUnit,
    Listing,
)
from .unit_nodes import own_records
from .unit_release import unit_release

if TYPE_CHECKING:
    from fransys_model.vocab.core import Terminal


# -- sort keys (None- and non-orderable-safe, in the listing's own field order) ------------


def _opt_key(value: str | None) -> tuple[bool, NaturalKey]:
    return (value is None, natural_key(value or ""))


# -- listing(model, unit) -------------------------------------------------


def _listing_designation(model: Model, unit: Id[Unit] | None, item: Id[Item], rules: ListingRules) -> str:
    """The `designation` the `items` section prints for `item`: `""` for the item that is the whole unit."""
    whole = is_own_unit_root(model, item, unit) if rules.own_root_designation else is_sole_unit_root(model, item)
    return "" if whole else unit_designation(model, unit, item, rules)


def _item_rows(model: Model, unit: Id[Unit] | None, rules: ListingRules) -> tuple[BaselineItem, ...]:
    parts_table = parts(model)
    rows = []
    all_items = items(model)
    for item_id in unit_index(model).own_items.get(unit, ()):
        item = all_items[item_id]
        designation = _listing_designation(model, unit, item.id, rules)
        part = None if item.part is None else parts_table[item.part]
        row = BaselineItem(
            designation=designation,
            mpn="" if part is None else mpn_text(part.mpn),
            manufacturer="" if part is None else mpn_text(part.manufacturer),
            installed=item.installed,
            external=external(model, item.id),
            position=item.position,
            parent=None if item.parent is None else _listing_designation(model, unit, item.parent, rules),
            key=listing_key(model, item.id),
        )
        rows.append((row, listing_key(model, item.id)))
    rows.sort(key=item_order)
    return tuple(row for row, _ in rows)


def _end_keys(a: BaselineEnd, b: BaselineEnd) -> dict[str, str]:
    """The `a_key`, `a_pin`, `b_key`, `b_pin` keywords of a conductor or mate."""
    return {"a_key": a.key, "a_pin": a.pin, "b_key": b.key, "b_pin": b.pin}


def _nested_unit_rows(model: Model, unit: Id[Unit] | None, rules: ListingRules) -> tuple[BaselineNestedUnit, ...]:
    groups: dict[tuple[str, int, int], list[Id[Unit]]] = {}
    for record in units_table(model).values():
        if record.parent != unit:
            continue
        release = unit_release(model, record.id)
        groups.setdefault((release.name, release.version, release.revision), []).append(record.id)
    rows = []
    for (name, version, revision), nested_ids in groups.items():
        release = unit_release(model, nested_ids[0])
        instances = tuple(sorted((nested_instance_name(model, unit, nested, rules) for nested in nested_ids), key=natural_key))
        rows.append(
            BaselineNestedUnit(
                name=name,
                version=version,
                revision=revision,
                interface=release.interface,
                instances=instances,
            )
        )
    rows.sort(key=lambda r: (natural_key(r.name), r.version, r.revision, r.interface, r.instances))
    return tuple(rows)


def _boundary_rows(model: Model, unit: Id[Unit] | None, rules: ListingRules) -> tuple[BaselineBoundary, ...]:
    rows = []
    for record in boundaries_table(model).values():
        if record.unit != unit:
            continue
        fn = functions(model)[record.function]
        end = function_end(model, unit, fn, rules)
        port_names = tuple(sorted(terminals(model)[p].name for p in build_indexes(model).ports_by_function.get(record.function, ())))
        rows.append(
            BaselineBoundary(
                designation=end.text,
                ports=port_names,
                rating=None,
                operating=None,
                key=end.key,
                pin=end.pin,
            )
        )
    rows.sort(key=lambda r: (natural_key(r.designation), r.ports))
    return tuple(rows)


def _conductor_rows(model: Model, unit: Id[Unit] | None, rules: ListingRules) -> tuple[BaselineConductor, ...]:
    wire_facets = {f.subject: f for f in facets_of(model, WireFacet).values()}
    core_ids = {c.id for pairs in cores_by_cable(model).values() for c, _ in pairs}
    rows = []
    for conductor in conductors(own_records(model, unit)).values():
        if conductor_unit(model, conductor) != unit:
            continue
        a_end, b_end = sorted(
            (
                cross_port_end(model, unit, conductor.a, rules),
                cross_port_end(model, unit, conductor.b, rules),
            ),
            key=lambda end: end.text,
        )
        carrier = None if conductor.carrier is None else unit_designation(model, unit, conductor.carrier, rules)
        facet = wire_facets.get(conductor.id)
        colour = None if facet is None else facet.colour
        if conductor.id in core_ids:
            colour = conductor_colour(model, conductor.id) or None
        rows.append(
            BaselineConductor(
                kind=conductor.kind.value,
                a=a_end.text,
                b=b_end.text,
                carrier=carrier,
                colour=colour,
                cross_section_mm2=None if facet is None else decimal_text(facet.cross_section_mm2),
                length_mm=None if facet is None else facet.length_mm,
                label=None if facet is None else facet.label,
                **_end_keys(a_end, b_end),
            )
        )
    rows.sort(
        key=lambda r: (
            r.kind,
            natural_key(r.a),
            natural_key(r.b),
            _opt_key(r.carrier),
            _opt_key(r.colour),
            _opt_key(r.cross_section_mm2),
            num_key(r.length_mm),
            _opt_key(r.label),
        )
    )
    return tuple(rows)


def _mate_rows(model: Model, unit: Id[Unit] | None, rules: ListingRules) -> tuple[BaselineMate, ...]:
    """The mates whose lowest unit holding both sides is `unit`; none under rules that list no mate."""
    ends = []
    for record in mates(model).values() if rules.mates else ():
        sides = [functions(model)[side] for side in (record.a, record.b)]
        if lowest_common_unit(model, *(item_unit(model, side.item) for side in sides)) == unit:
            ends.append([cross_function_end(model, unit, side, rules) for side in sides])
    return tuple(BaselineMate(a=a.text, b=b.text, **_end_keys(a, b)) for a, b in mate_ends_in_order(ends))


def _net_unit(model: Model, port_ids: tuple[Id[Terminal], ...]) -> Id[Unit] | None:
    """The lowest unit whose subtree holds every one of `port_ids`' owning items.

    The `lowest_common_unit` rule folded pairwise over a net's N ports.
    `None` once any port's item has no unit, or two ports' units share no common ancestor.
    """
    all_functions = functions(model)
    all_ports = terminals(model)
    owner: Id[Unit] | None = None
    for index, port_id in enumerate(port_ids):
        port_unit = item_unit(model, all_functions[all_ports[port_id].function].item)
        owner = port_unit if index == 0 else lowest_common_unit(model, owner, port_unit)
        if owner is None:
            return None
    return owner


def _net_rows(model: Model, unit: Id[Unit] | None, rules: ListingRules) -> tuple[BaselineNet, ...]:
    direct_nested = frozenset(unit_index(model).child_units.get(unit, ()))
    rows = []
    for record in nodes(own_records(model, unit)).values():
        if _net_unit(model, record.ports) != unit:
            continue
        ends = sorted(
            (end for p in record.ports if (end := net_port_end(model, unit, direct_nested, p, rules)) is not None),
            key=lambda end: end.text,
        )
        rows.append(
            BaselineNet(
                name=record.name,
                net_class=net_class_name(model, record.id),
                potential=net_potential(model, record.id),
                ports=tuple(end.text for end in ends),
                port_keys=tuple(end.key for end in ends),
                port_pins=tuple(end.pin for end in ends),
            )
        )
    rows.sort(key=lambda r: (_opt_key(r.name), r.net_class, _opt_key(r.potential), r.ports))
    return tuple(rows)


def _listing_unit(model: Model, unit: Id[Unit] | None) -> BaselineUnit:
    """The `unit` key: a real unit's own release, or, for `unit=None`, the `Project`'s."""
    identity = release_identity(model, unit)
    return BaselineUnit(
        name=identity.name,
        version=identity.version,
        revision=identity.revision,
        interface=identity.interface,
    )


def listing(model: Model, unit: Id[Unit] | None, rules: ListingRules = CURRENT) -> Listing:
    """`unit`'s baseline listing: every section, sorted, designation-relative.

    `unit=None` is the system listing: `unit` comes from the model's one `Project`, `items`
    are the items of no unit, `units` the top-level units, and `boundary` is always empty (no
    `Boundary` ever names `unit=None`). Every other section reuses a real unit's helper, and
    `unit_designation`'s common location is `None` for it, so no text is truncated.

    Args:
        model: The frozen model to read.
        unit: The unit to list, or `None` for the system listing.
        rules: The listing rules to cut under (`ListingRules`); today's by default.

    Returns:
        The unit's `Listing`.
    """
    return Listing(
        unit=_listing_unit(model, unit),
        items=_item_rows(model, unit, rules),
        units=_nested_unit_rows(model, unit, rules),
        boundary=_boundary_rows(model, unit, rules),
        conductors=_conductor_rows(model, unit, rules),
        mates=_mate_rows(model, unit, rules),
        nets=_net_rows(model, unit, rules),
        facts=fact_rows(model, unit) if rules.facts else (),
    )
