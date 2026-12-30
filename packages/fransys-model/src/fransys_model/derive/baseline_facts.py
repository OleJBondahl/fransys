"""The listing's `facts` section (R7496): every authored field of the unit's records that no other section holds.

One walk over the model's tables. A new table or field is listed until it stands in
`LISTED_ELSEWHERE_OR_UNPRINTED`; a cover, notes or logo is listed as its digest.
"""

import dataclasses
import hashlib
from enum import Enum
from typing import cast
lazy from collections.abc import Callable, Iterable, Iterator, Mapping
lazy from typing import Any

from fransys_kernel import namespace_of, natural_sorted, value_data, write_json
from fransys_model import layout
from fransys_model.derive.facts.children import unit_parent
from fransys_model.derive.facts.conductor_unit import conductor_unit
from fransys_model.derive.facts.unit_index import declared_unit, item_unit, unit_index
from fransys_model.kernel import Id
from fransys_model.vocab import aspects, connectivity, core, document, parallel_loop, project, revision, supply_system, templates
from fransys_model.vocab import units as boundary_vocab
from fransys_model.vocab.facets import (
    assigned_designation,
    assigned_unit_tag,
    cable,
    pcb,
    plc,
    reserved_designation,
    signal,
    supply,
    wire,
    wire_row_hint,
)
from fransys_model.vocab.tables import aspect_nodes, function_templates, functions, internal_links, parts, port_templates, units
from fransys_model.vocab.wiring_rows import WiringRow
lazy from fransys_model.kernel import JsonValue, Model, Record

from .baseline_diff_rows import sort_changes
from .document_unit import record_unit
from .facade_reads import mpn_text
from .order_kit import fact_key
from .rows_baseline import BaselineFact, Change, Listing
from .texts.context import PrintContext
from .texts.core_text import join_words, quantity_text
from .texts.designation_scope import common_location
from .unit_nodes import authored_under, chain_up, own_records

_PLUMBING = "id key ext subject"
_ALL = "*"
LISTED_ELSEWHERE_OR_UNPRINTED: dict[type, str] = {
    # the items, units, boundary and conductor rows print these, or the walk follows the link
    core.Item: "part parent tag position installed unit external",
    core.Function: "item template name",
    core.Terminal: "function template name source_row",
    core.Unit: "release parent tag",
    core.UnitRelease: "name version revision interface",
    project.Project: "version revision",
    document.Document: "name unit unit_name",
    connectivity.Conductor: "a b kind carrier unit block",
    connectivity.Junction: "item",
    boundary_vocab.Boundary: "unit function",
    templates.Part: "mpn library",  # a fitted contact part is no item row, so its manufacturer is listed
    templates.FunctionTemplate: "part name box_side",
    templates.InternalLink: "a b",
    # a pin's copy lists the first three; the last two are a drawing place and a check input
    templates.TerminalTemplate: "function name boundary marking pin_role source_row clamping_units",
    # the designations hold a node's place in its tree
    aspects.AspectNode: "aspect parent label",
    layout.GroupSheet: "groups unit",
    # the current picks the power symbols; the pins reach a page as their nets' potential
    supply_system.SupplySystem: "unit pins",
    supply.SupplyFacet: "note",
    # other sections: nets, mates, conductors
    connectivity.Node: _ALL,
    connectivity.Mate: _ALL,
    wire.WireFacet: _ALL,
    # where a thing stands, never what it is
    aspects.Placement: _ALL,
    # written by a pass
    assigned_designation.AssignedDesignationFacet: _ALL,
    assigned_unit_tag.AssignedUnitTagFacet: _ALL,
    plc.PlcBindingFacet: _ALL,
    # build input, listed as the records it becomes
    parallel_loop.ParallelLoop: _ALL,
    reserved_designation.ReservedDesignationFacet: _ALL,
    wire_row_hint.WireRowHint: _ALL,
    # no release document prints them
    revision.Revision: _ALL,  # every release has a new entry; the manifest holds it and `verify` compares it
    templates.PartLibrary: _ALL,
    boundary_vocab.UnusedBoundary: _ALL,
    boundary_vocab.UnusedTerminal: _ALL,
    pcb.PcbFacet: _ALL,
    pcb.FootprintFacet: _ALL,
    signal.SignalFacet: _ALL,
}
_REACHED = (templates.Part, templates.FunctionTemplate, templates.TerminalTemplate, templates.InternalLink)  # walked from the items
DIGESTED = ("cover", "notes", "logo")


def _name(model: Model, scope: tuple[str, ...], ref: Id[Any]) -> str:
    """`ref` as the unit names it: a part by its number, a pin and a function after their owner, else its key in `scope`."""
    record = model.tables[ref.kind][ref]
    if isinstance(record, templates.Part):
        return mpn_text(record.mpn)
    if isinstance(record, core.Terminal):
        return f"{_name(model, scope, record.function)}:{record.name}"
    if isinstance(record, core.Function):
        return f"{_name(model, scope, record.item)}:{record.name}"
    key = record.key
    return "/".join(key[len(scope) :] if key[: len(scope)] == scope else key)


def _text(model: Model, scope: tuple[str, ...], value: object) -> str:
    """One authored value as canonical text, `""` for none."""
    if isinstance(value, frozendict):
        value = tuple(natural_sorted(f"{key} {_text(model, scope, one)}" for key, one in value.items()))
    match value:
        case None | False:
            return ""
        case Id():
            return _name(model, scope, value)
        case tuple():
            texts = [_text(model, scope, one) for one in value]
            gap = "; " if texts and texts[0].startswith("{") else " "  # several objects: each still reads
            return gap.join(natural_sorted(texts) if value and isinstance(value[0], Id) else texts)  # id order is per build
        case supply_system.Rail():  # what the author stated, in the words a page reads (R7541); "0 V" is the zero rail
            phase = None if value.phase is None else f"{value.phase}°"
            return f"({join_words(quantity_text(value.max_v, 'V'), phase, value.mark and value.mark.marking)})"
        case str() | Enum():
            return str(value.value if isinstance(value, Enum) else value)
    return write_json(_named(model, scope, value_data(value)), compact=True)


def _named(model: Model, scope: tuple[str, ...], data: JsonValue) -> JsonValue:
    """`data` with each record id in it read as that record's name (R7514)."""
    if isinstance(data, frozendict):
        return frozendict({key: _named(model, scope, one) for key, one in data.items()})
    if isinstance(data, tuple):
        return tuple(_named(model, scope, one) for one in data)
    kind, _, value = str(data).partition(":")
    if kind and value and (ref := Id(kind=kind, value=value)) in model.tables.get(kind, ()):
        return _name(model, scope, ref)
    return data


_OWNERS: dict[type, Callable[[Model, Any], Any]] = {
    project.Project: lambda _model, _record: None,
    core.Unit: lambda model, record: unit_parent(model, record.id),
    core.Item: lambda model, record: item_unit(model, record.id),
    core.Function: lambda model, record: item_unit(model, record.item),
    core.Terminal: lambda model, record: item_unit(model, functions(model)[record.function].item),
    connectivity.Junction: lambda model, record: item_unit(model, record.item),
    connectivity.Interlock: lambda model, record: item_unit(model, record.a),
    connectivity.Conductor: conductor_unit,
    document.Document: record_unit,
    boundary_vocab.Boundary: lambda _model, record: declared_unit(record),
    supply_system.SupplySystem: lambda _model, record: declared_unit(record),
    layout.GroupSheet: lambda _model, record: declared_unit(record),
}


def _authored(model: Model, unit: Id[core.Unit] | None, record: Record) -> bool:
    """Whether `unit` (`None`: the design itself) wrote `record`."""
    if isinstance(record, core.UnitRelease):
        return unit is not None and record.id == units(model)[unit].release
    if owner := _OWNERS.get(type(record)):
        return bool(owner(model, record) == unit)
    children = unit_index(model).child_units.get(unit, ())
    return authored_under(model, unit, record.key) and not any(authored_under(model, child, record.key) for child in children)


def _part_of(model: Model, record: templates.InternalLink | templates.TerminalTemplate | templates.FunctionTemplate) -> str:
    """The subject of a template or internal link: its part."""
    if isinstance(record, templates.InternalLink):
        record = port_templates(model)[record.a]
    if isinstance(record, templates.TerminalTemplate):
        record = function_templates(model)[record.function]
    return f"part {mpn_text(parts(model)[record.part].mpn)}"


def _pin(model: Model, pin: Id[Any]) -> str:
    """A pin template as `function:pin`."""
    template = port_templates(model)[pin]
    return f"{function_templates(model)[template.function].name}:{template.name}"


def _between(model: Model, scope: tuple[str, ...], record: connectivity.Conductor | connectivity.Interlock) -> str:
    """The two ends of a wire or an interlock: an ordinal key would move every row when one is added."""
    return " - ".join(natural_sorted((_name(model, scope, record.a), _name(model, scope, record.b))))


_SUBJECTS: dict[type, Callable[[Model, tuple[str, ...], Any], str]] = {
    project.Project: lambda _model, _scope, _record: "title",
    core.UnitRelease: lambda _model, _scope, _record: "title",
    document.Document: lambda _model, _scope, record: f"document {record.name}",
    supply_system.SupplySystem: lambda _model, _scope, record: f"supply {record.name}",
    templates.Part: lambda _model, _scope, record: f"part {mpn_text(record.mpn)}",
    templates.FunctionTemplate: lambda model, _scope, record: _part_of(model, record),
    templates.TerminalTemplate: lambda model, _scope, record: _part_of(model, record),
    templates.InternalLink: lambda model, _scope, record: _part_of(model, record),
    aspects.AspectNode: lambda model, scope, record: f"node {_name(model, scope, record.id)}",
    wire_row_hint.WiringTable: lambda _model, _scope, _record: "wiring table",
    connectivity.Conductor: _between,
    connectivity.Interlock: lambda model, scope, record: f"interlock {_between(model, scope, record)}",
    connectivity.Junction: lambda model, scope, record: _name(model, scope, record.item),
    connectivity.RailGroup: lambda model, scope, record: f"rail group {min(_name(model, scope, one) for one in record.terminals)}",
    layout.GroupSheet: lambda model, scope, record: f"sheet {min(_name(model, scope, one) for one in record.groups)}",
    boundary_vocab.Boundary: lambda model, scope, record: f"boundary {_name(model, scope, record.function)}",
    core.Item: lambda model, scope, record: _name(model, scope, record.id),
    core.Function: lambda model, scope, record: _name(model, scope, record.id),
    core.Terminal: lambda model, scope, record: _name(model, scope, record.id),
}
_PREFIXES: dict[type, Callable[[Model, Any], str]] = {
    templates.FunctionTemplate: lambda _model, record: f"{record.name} ",
    templates.TerminalTemplate: lambda model, record: f"{_pin(model, record.id)} ",
    templates.InternalLink: lambda model, record: f"link {' '.join(natural_sorted((_pin(model, record.a), _pin(model, record.b))))} ",
    cable.OpenCoreFacet: lambda _model, record: f"open core {record.index} ",
}


def _value(record: Record, field: str) -> object:
    """The authored value of `record.field` as it prints."""
    value = getattr(record, field)
    if isinstance(record, wire_row_hint.WiringTable):
        return value[WiringRow.OTHER.value]  # which wires go unmarked; the other rows print as each wire's own
    if field in DIGESTED and value:
        return hashlib.sha256(value.encode("utf-8")).hexdigest()
    return value


def _rows(model: Model, scope: tuple[str, ...], record: Record, facets: Iterable[Record]) -> Iterator[tuple[str, str, str]]:
    """The `(subject, field, value)` of `record` and of each facet on it."""
    if subject_of := _SUBJECTS.get(type(record)):
        subject = subject_of(model, scope, record)
    else:
        subject = f"{record.id.kind} {_name(model, scope, record.id)}"
    for one in (record, *facets):
        left = LISTED_ELSEWHERE_OR_UNPRINTED.get(type(one), "")
        if left == _ALL:
            continue
        head = "".join(_PREFIXES[type(each)](model, each) for each in dict.fromkeys((record, one)) if type(each) in _PREFIXES)
        for field in dataclasses.fields(cast("Any", one)):
            if field.name not in f"{_PLUMBING} {left}".split():
                yield subject, head + field.name, _text(model, scope, _value(one, field.name))


def _walked(kind: str, record: Record) -> bool:
    """Whether the walk starts at `record`: no facet, no reached record, no drawing choice."""
    if namespace_of(kind) == "layout":
        return isinstance(record, layout.GroupSheet)  # the other layout records say where and how a thing is drawn
    return namespace_of(kind) != "facet" and not isinstance(record, _REACHED) and LISTED_ELSEWHERE_OR_UNPRINTED.get(type(record)) != _ALL


def _used(model: Model, records: list[Any]) -> list[Any]:
    """The parts, templates and internal links `records` use."""
    wanted = {getattr(record, name, None) for record in records for name in ("part", "template")}
    wanted |= {fit.part for record in records for fit in getattr(record, "fits", ())}
    links = [link for link in internal_links(model).values() if link.a in wanted]
    return [one for table in model.tables.values() for one in table.values() if one.id in wanted] + links


def _facets(model: Model) -> Mapping[Id[Any], list[Any]]:
    """Each record's id -> the facets on it."""
    found: dict[Id[Any], list[Any]] = {}
    for kind, table in model.tables.items():
        if namespace_of(kind) == "facet":
            for facet in cast("Iterable[Any]", table.values()):
                found.setdefault(facet.subject, []).append(facet)
    return found


def fact_rows(model: Model, unit: Id[core.Unit] | None) -> tuple[BaselineFact, ...]:
    """`unit`'s authored facts, sorted: nothing of its parent, of a nested unit's interior, or derived."""
    scope = () if unit is None else units(model)[unit].key[:-1]
    own = own_records(model, unit)
    facets = _facets(own)
    # a place that holds the whole unit is where the instance stands: no designation prints it (model-0146)
    place = set(chain_up(aspect_nodes(model), common_location(own, PrintContext(reading=unit))))
    records = [
        r for kind, table in own.tables.items() for r in table.values() if _walked(kind, r) and _authored(model, unit, r) and r.id not in place
    ]
    records += _used(model, [one for record in records for one in (record, *facets.get(record.id, ()))])
    rows = {row for record in records for row in _rows(model, scope, record, facets.get(record.id, ()))}
    return tuple(BaselineFact(subject=s, field=f, value=v) for s, f, v in sorted(rows, key=fact_key) if v)


def _joined(rows: tuple[BaselineFact, ...]) -> dict[tuple[str, str], str]:
    """Each `(subject, field)` -> its values, joined in the listing's order."""
    found: dict[tuple[str, str], str] = {}
    for row in rows:
        key = (row.subject, row.field)
        found[key] = f"{found[key]}; {row.value}" if key in found else row.value
    return found


def _reading(subject: str, names: Mapping[str, str]) -> str:
    """`subject` as the note names it (R7514): each item key as its designation, a key path as words."""
    kind, _, path = subject.partition(" ")
    if kind in ("part", "document", "supply"):
        return subject
    if kind == "node":
        return " ".join(path.split("/"))
    if kind == "sheet":
        return " ".join((kind, *path.split("/")[1:]))
    lead = next((word for word in ("boundary ", "interlock ", "rail group ") if subject.startswith(word)), "")
    ends = (end.partition(":") for end in subject.removeprefix(lead).split(" - "))
    # an accessory has no designation: its key stays
    return lead + " - ".join((names.get(key) or key) + colon + rest.replace("_", " ") for key, colon, rest in ends)


def fact_changes(a: Listing, b: Listing) -> list[Change]:
    """The `facts` rows of a diff: one `changed` row per `(subject, field)` whose value moved.

    An added or removed item, or part, is its `items` row alone; a document only one side declares
    is another printing of the unit, not a change in it.
    """
    before, after = _joined(a.facts), _joined(b.facts)
    names = {row.key: row.designation for row in (*a.items, *b.items) if row.key is not None}
    gone = {row.key for row in a.items} ^ {row.key for row in b.items}
    gone |= {s for s in {s for s, _ in before} ^ {s for s, _ in after} if s.startswith(("part ", "document "))}
    return sort_changes(
        [
            Change(
                section="facts",
                change="changed",
                subject=subject,
                field=field,
                before=before.get((subject, field), ""),
                after=after.get((subject, field), "none"),
                parts=(_reading(subject, names),),
                detail="",
            )
            for subject, field in before.keys() | after.keys()
            if before.get((subject, field)) != after.get((subject, field)) and subject.split(":")[0] not in gone
        ]
    )
