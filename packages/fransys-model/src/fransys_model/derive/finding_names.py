"""Finding messages name a thing as the drawings print it, never by key or Id (overview-0003).

A validator in `vocab` writes `ref(...)` (`vocab.finding_ref`); `name_findings` replaces each
reference with `name_of`, the one text of a thing in a message. A thing with no printed text is
named by its kind alone.
"""

import dataclasses
from typing import TYPE_CHECKING, Any

from fransys_model.derive.designation import (
    can_print_designation,
    port_designation,
    printed_designation,
)
from fransys_model.derive.document_sets import set_unit
from fransys_model.derive.drawing_text import outline_title, release_title, tag_text, wire_text
from fransys_model.derive.facts.house_settings import revision_form_of
from fransys_model.derive.facts.subjects import subject_kind
from fransys_model.derive.instance_tag import instance_name, unit_tag
from fransys_model.derive.kinds import item_kind
from fransys_model.derive.page_reference_text import page_reference_text
from fransys_model.derive.plc_channel_text import plc_channel_text
from fransys_model.derive.wire_ends import ordered_wire_ends
from fransys_model.kernel import Finding, Id, Model, Record, SchemaError
from fransys_model.layout import DrawingSet, Page, layout_of
from fransys_model.vocab.enums import SubjectKind
from fransys_model.vocab.finding_ref import REF
from fransys_model.vocab.tables import conductors, nodes, unit_releases
from fransys_model.vocab.tables import units as units_table

if TYPE_CHECKING:
    from collections.abc import Callable


__all__ = ["name_findings", "name_of", "subject_text"]


def _item(model: Model, target: Id[Any]) -> str:
    if can_print_designation(model, target):
        return printed_designation(model, target)
    return item_kind(model, target).value.replace("_", " ")


def _unit(model: Model, target: Id[Any]) -> str:
    if target not in units_table(model):
        return "unit"
    tag = unit_tag(model, target)
    return outline_title(model, target) if tag is None else f"unit {instance_name((tag,))}"


def _release(model: Model, target: Id[Any]) -> str:
    releases = unit_releases(model)
    return release_title(revision_form_of(model), releases[target]) if target in releases else "unit release"


def _net(model: Model, target: Id[Any]) -> str:
    return (nodes(model)[target].name or "net") if target in nodes(model) else "net"


def _wire(model: Model, target: Id[Any]) -> str:
    try:
        return wire_text(model, target)
    except SchemaError:  # an end that prints no designation
        return conductors(model)[target].kind.value


def _port(model: Model, target: Id[Any]) -> str:
    try:
        return port_designation(model, target)
    except SchemaError:
        return "port"


def _function(model: Model, target: Id[Any]) -> str:
    try:
        if (channel := plc_channel_text(model, target)) is not None:
            return channel
        return tag_text(model, target)
    except SchemaError:
        return "function"


def _page(model: Model, target: Id[Any]) -> str:
    pages = layout_of(model, Page)
    return page_reference_text(model, pages[target]) if target in pages else "page"


def _drawing_set(model: Model, target: Id[Any]) -> str:
    sets = layout_of(model, DrawingSet)
    if target not in sets:
        return "drawing set"
    unit = set_unit(sets[target])
    return "the top-level drawings" if unit is None else _unit(model, unit)


_NAMERS: dict[str, Callable[[Model, Id[Any]], str]] = {
    "item": _item,
    "port": _port,
    "conductor": _wire,
    "function": _function,
    "unit": _unit,
    "unit_release": _release,
    "net": _net,
    "layout.page": _page,
    "layout.drawing_set": _drawing_set,
}


def name_of(model: Model, target: Id[Record]) -> str:
    """`target` as the drawings print it: its designation, its ends or its tag; else its kind."""
    namer = _NAMERS.get(target.kind)
    return target.kind if namer is None else namer(model, target)


def subject_text(model: Model, target: Id[Record]) -> str | None:
    """A finding subject as a person reads it: `wire -K1:A1 to -X1:3`, `-Q1`, `unit U1`.

    `None` for a record kind with no printed text; the caller then shows the model key.
    """
    wire: Id[Any] = target  # the kind test below makes it a conductor id
    if subject_kind(wire) is SubjectKind.CONDUCTOR and wire in conductors(model):
        record = conductors(model)[wire]
        try:
            ends = ordered_wire_ends(model, record.a, record.b)
            return "wire " + " to ".join(port_designation(model, port) for port in ends)
        except SchemaError:  # an end that prints no designation
            return f"{record.kind.value} wire"
    return name_of(model, target) if target.kind in _NAMERS else None


def _printed(model: Model, text: str) -> str:
    return REF.sub(lambda m: name_of(model, Id(kind=m.group(1), value=m.group(2))), text)


def name_findings(model: Model, findings: tuple[Finding, ...]) -> tuple[Finding, ...]:
    """Each finding with every reference in its message and fix printed as `name_of`."""
    return tuple(dataclasses.replace(finding, message=_printed(model, finding.message), fix=_printed(model, finding.fix)) for finding in findings)
