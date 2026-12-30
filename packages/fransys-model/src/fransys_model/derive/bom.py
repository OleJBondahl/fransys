"""The BOM query: `bom_lines`, its unit scope and `TOP_LEVEL`."""

from typing import TYPE_CHECKING, Any, Final, cast
lazy from collections.abc import Collection

from fransys_model.derive.facade_reads import mpn_text
from fransys_model.derive.facts.unit_index import unit_index
from fransys_model.derive.facts.units import unit_own_roots
from fransys_model.kernel import Id, Model, SchemaError
from fransys_model.vocab.enums import SubjectKind
from fransys_model.vocab.facets import SupplyFacet
from fransys_model.vocab.tables import facets_of, items, parts
from fransys_model.vocab.tables import units as units_table
lazy from fransys_model.vocab.aspects import AspectNode
lazy from fransys_model.vocab.core import Item, Unit

from .contact_lines import contact_counts
from .designation import is_own_unit_root, location_designation, printed_designation
from .designation_label import designation_holder, takes_parents_designation
from .external import external
from .facts.house_settings import lists_of, revision_form_of
from .facts.revision_label import revision_label
from .facts.strips import strip_of
from .facts.subjects import subject_kind
from .indexes import Indexes, build_indexes
from .instance_tag import instance_name, unit_tag
from .lookups import descendants, require
from .order import bom_sort_key, natural_key
from .order_groups import authoring_rung
from .release_order import release_order
from .rows import BomLine
from .structure import items_at
from .unit_release import unit_release

if TYPE_CHECKING:
    from fransys_model.kernel import NaturalKey
    from fransys_model.vocab.templates import Part

    from .release_order import ReleaseOrder


class TopLevelScope:
    """The type of `TOP_LEVEL`: a `bom_lines` scope distinct from `None` and every `Id[...]`."""

    __slots__ = ()


TOP_LEVEL: Final = TopLevelScope()
"""`bom_lines` scope: items with no unit, plus one line per top-level unit.

Distinct from `None`, which counts the whole model with no unit lines at all.
"""


def _in_scope(
    model: Model,
    idx: Indexes,
    scope: Id[Item] | Id[AspectNode] | None,
    without: frozenset[Id[Item]],
) -> frozenset[Id[Item]] | None:
    """The items a BOM scope covers less `without`, or `None` for the whole model."""
    covered = _scope_items(model, idx, scope)
    if not without:
        return covered
    return (frozenset(items(model)) if covered is None else covered) - without


def _scope_items(model: Model, idx: Indexes, scope: Id[Item] | Id[AspectNode] | None) -> frozenset[Id[Item]] | None:
    """The items a BOM scope covers, or `None` for the whole model."""
    if scope is None:
        return None
    kind = subject_kind(scope)
    if kind is SubjectKind.ITEM:
        root = cast("Id[Item]", scope)
        require(items(model).get(root), "item", root)
        return frozenset({root, *descendants(idx.children_by_item, root)})
    if kind is SubjectKind.ASPECT_NODE:
        return frozenset(items_at(model, cast("Id[AspectNode]", scope)))
    msg = "a BOM scope is an item or a location node of the model"
    raise SchemaError(msg, kind=scope.kind, record_id=scope)


def _unit_scope(model: Model, unit: Id[Unit] | None) -> tuple[frozenset[Id[Item]], tuple[Unit, ...]]:
    """Items whose `unit` is exactly `unit`, and the `Unit`s whose `parent` is `unit`.

    `unit=None` is the top level: items with no unit, and top-level units.
    """
    index = unit_index(model)
    covered = frozenset(index.own_items.get(unit, ()))
    children = tuple(units_table(model)[u] for u in index.child_units.get(unit, ()))
    return covered, children


def _instance_designations(model: Model, unit: Id[Unit]) -> list[str]:
    """One unit instance's BOM designations: a sole root's, else its locations, else its roots'.

    A location entry stands for the whole instance: roots without a location add nothing beside it.
    The roots are `derive.facts.units.unit_own_roots`, external items left out.
    """
    if (tag := unit_tag(model, unit)) is not None:
        return [instance_name((tag,))]  # The instance is named by its tag
    roots = unit_own_roots(model, unit)
    if len(roots) == 1:
        return [printed_designation(model, roots[0])]
    locations = {loc for r in roots if (loc := location_designation(model, r)) is not None}
    if locations:
        return sorted(locations, key=natural_key)
    return [printed_designation(model, r) for r in sorted(roots, key=lambda i: bom_sort_key(model, i))]


def _supplier_part_number(model: Model, part: Id[Part] | None) -> str:
    """`part`'s number at the supplier `[lists.bom] supplier` names; `""` when none is set or it has none."""
    supplier = lists_of(model).suppliers.get("bom", "")
    numbers = (f.supplier_part_number for f in facets_of(model, SupplyFacet).values() if f.subject == part and f.supplier == supplier)
    return next(numbers, "") if supplier else ""


def _unit_lines(model: Model, children: tuple[Unit, ...]) -> list[tuple[ReleaseOrder, BomLine]]:
    """One `BomLine` per `(name, version, revision)` group of `children`, with its `release_order`.

    `mpn` is the unit's `number` (its `name` when empty), `description` its `title`.
    `count` is the number of instances, even when no designation is left.
    """
    grouped: dict[tuple[str, int, int], list[Unit]] = {}
    for child in children:
        release = unit_release(model, child.id)
        grouped.setdefault((release.name, release.version, release.revision), []).append(child)
    form = revision_form_of(model)
    lines = []
    for (name, version, revision), instances in grouped.items():
        designations = [text for instance in instances for text in _instance_designations(model, instance.id)]
        first = unit_release(model, instances[0].id)
        line = BomLine(
            part=None,
            mpn=first.number or name,
            manufacturer="",
            description=first.title,
            count=len(instances),
            designations=tuple(sorted(designations, key=natural_key)),
            revision=revision_label(form, version, revision),
            supplier_part_number=_supplier_part_number(model, None),
        )
        lines.append((release_order(version, revision), line))
    return lines


def _bom_line_key(model: Model, line: BomLine, order: ReleaseOrder) -> tuple[NaturalKey, NaturalKey, ReleaseOrder, tuple[Any, ...]]:
    """`(first designation, mpn, release order, part)`: total and Id-free (OL4).

    A part line has no release: its order is `(0, 0)`, below any release; revision is not sorted on.
    A unit line has no part: its last element is `()`, below any part's authoring key.
    """
    part = () if line.part is None else authoring_rung(parts(model)[line.part].key)
    return (natural_key(line.designations[0] if line.designations else ""), natural_key(line.mpn), order, part)


def _holder_designations(model: Model, ordered: list[Id[Item]], unit: Id[Unit] | None) -> tuple[str, ...]:
    """`ordered`'s printed designations; a holder and its accessories give one text, in any order.

    The key is `designation_holder` (itself when no accessory); a key already printed is skipped.
    A holder that is `unit`'s own root prints nothing: its line stays, the cell omits it.
    """
    texts: list[str] = []
    printed: set[Id[Item]] = set()
    via_accessory: set[Id[Item]] = set()
    for item in ordered:
        key = designation_holder(model, item)
        if is_own_unit_root(model, key, unit):
            continue
        if takes_parents_designation(model, item):
            if key in printed:
                continue
            via_accessory.add(key)
        elif key in via_accessory:
            continue
        printed.add(key)
        texts.append(printed_designation(model, item, unit=unit))
    return tuple(texts)


def _part_designations(model: Model, ordered: list[Id[Item]], unit: Id[Unit] | None) -> tuple[str, ...]:
    """`ordered`'s BOM designations: each terminal's strip once (model-0454), then the others'.

    The strips lead as the items did.
    """
    strips = dict.fromkeys(s for i in ordered if (s := strip_of(model, i)) is not None)
    others = [i for i in ordered if strip_of(model, i) is None]
    return (*(printed_designation(model, s, unit=unit) for s in strips), *_holder_designations(model, others, unit))


def _contact_lines(model: Model, covered: frozenset[Id[Item]] | None, unit: Id[Unit] | None) -> list[tuple[ReleaseOrder, BomLine]]:
    """One `BomLine` per crimp contact part: `count` is its used pins, `designations` its housings.

    A housing counts when it is installed, not external and in scope, as a part line's items do.
    """
    lines: list[tuple[ReleaseOrder, BomLine]] = []
    for part_id, per_item in contact_counts(model).items():
        housings = [i for i in per_item if items(model)[i].installed and not external(model, i) and (covered is None or i in covered)]
        if housings:
            part = parts(model)[part_id]
            ordered = sorted(housings, key=lambda i: bom_sort_key(model, i))
            line = BomLine(
                part=part_id,
                mpn=mpn_text(part.mpn),
                manufacturer=mpn_text(part.manufacturer),
                description=part.description,
                count=sum(per_item[i] for i in ordered),
                designations=_part_designations(model, ordered, unit),
                revision="",
                supplier_part_number=_supplier_part_number(model, part_id),
            )
            lines.append(((0, 0), line))
    return lines


def _scope_of(
    model: Model, idx: Indexes, scope: Id[Item] | Id[AspectNode] | Id[Unit] | TopLevelScope | None, without: Collection[Id[Item] | Id[Unit]]
) -> tuple[frozenset[Id[Item]] | None, tuple[Unit, ...], Id[Unit] | None]:
    """The covered items, the nested units that get a line, and the unit whose own BOM it is."""
    if isinstance(scope, TopLevelScope):
        covered, unit_children = _unit_scope(model, None)
        return covered - frozenset(without), tuple(u for u in unit_children if u.id not in without), None
    if scope is not None and subject_kind(scope) is SubjectKind.UNIT:
        target = cast("Id[Unit]", scope)
        require(units_table(model).get(target), "unit", target)  # A unit's own BOM names its items as its own drawing does
        covered, unit_children = _unit_scope(model, target)
        return covered, unit_children, target
    return _in_scope(model, idx, cast("Id[Item] | Id[AspectNode] | None", scope), frozenset(cast("Collection[Id[Item]]", without))), (), None


def _part_lines(model: Model, idx: Indexes, covered: frozenset[Id[Item]] | None, own_unit: Id[Unit] | None) -> list[tuple[ReleaseOrder, BomLine]]:
    """One `BomLine` per part with an installed, not external, in-scope item."""
    all_parts = parts(model)
    lines: list[tuple[ReleaseOrder, BomLine]] = []
    for part_id in idx.items_by_part:
        installed = [
            i for i in idx.items_by_part[part_id] if items(model)[i].installed and not external(model, i) and (covered is None or i in covered)
        ]
        if not installed:
            continue
        part = all_parts[part_id]
        ordered = sorted(installed, key=lambda i: bom_sort_key(model, i))
        part_line = BomLine(
            part=part_id,
            mpn=mpn_text(part.mpn),
            manufacturer=mpn_text(part.manufacturer),
            description=part.description,
            count=len(installed),
            designations=_part_designations(model, ordered, own_unit),
            revision="",
            supplier_part_number=_supplier_part_number(model, part_id),
        )
        lines.append(((0, 0), part_line))
    return lines


def bom_lines(
    model: Model,
    scope: Id[Item] | Id[AspectNode] | Id[Unit] | TopLevelScope | None = None,
    *,
    without: Collection[Id[Item] | Id[Unit]] = (),
) -> tuple[BomLine, ...]:
    """One `BomLine` per `Part` of an installed, not external item, by `(mpn, revision, part)`.

    An item with no `part` has no line; a crimp contact part has one, counted per used pin.
    `designations` are `printed_designation`s; `revision` is `""` on a part line. `scope` narrows:

    - `None` (default): every installed item of the model, no unit lines.
    - `Id[Item]`: that item and its descendants; `Id[AspectNode]`: the items at or below it.
    - `Id[Unit]`: its own items and a `part=None` line per nested unit; its sole root prints none if no unit nests in it.
    - `TOP_LEVEL`: items with no unit, plus one line per top-level unit, the same way.
    - `without`: items the `None`, item, node and `TOP_LEVEL` scopes leave out, and units `TOP_LEVEL` leaves out.

    Raises:
        SchemaError: `scope` is none of the above kinds, names a unit the model does not hold,
            or a counted item has no designation.
    """
    idx = build_indexes(model)
    covered, unit_children, own_unit = _scope_of(model, idx, scope, without)
    lines = _part_lines(model, idx, covered, own_unit)
    lines.extend([*_contact_lines(model, covered, own_unit), *_unit_lines(model, unit_children)])
    keyed = sorted(((_bom_line_key(model, line, order), line) for order, line in lines), key=lambda p: p[0])
    return tuple(line for _, line in keyed)
