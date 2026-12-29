"""The block diagram's facts: the box a cable end reaches, its lines and its findings.

Reached as `fransys_model.derive.block_diagram.<name>`, never re-exported from `derive/__init__.py`
(model-0167, as `cable_drawing` in model-0159): layout, render and pdf read it, a consumer never
does. A diagram belongs to a reading: `unit=None` is the system, a unit its own.
"""

from dataclasses import replace
from typing import Any, cast

from fransys_kernel import render_id
from fransys_model.derive.facts.item_of_port import item_of_port
from fransys_model.derive.facts.item_predicates import is_cable
from fransys_model.derive.facts.junctions import junction_at
from fransys_model.derive.facts.unit_index import item_unit
from fransys_model.derive.facts.units import is_harness, is_owned_plug, item_root, unit_own_roots
from fransys_model.kernel import Id, Model, value
from fransys_model.layout import sheet_for
from fransys_model.vocab.enums import PageKind
from fransys_model.vocab.tables import conductors, terminals
from fransys_model.vocab.tables import units as units_table
lazy from fransys_model.vocab.core import Function, Item, Terminal, Unit
lazy from fransys_model.vocab.document import Document

from .cable_drawing import end_by_others, end_label
from .cable_end_rank import cable_end_owner
from .designation import printed_designation, unit_list_context
from .document_reading import reading_unit
from .drawing_text import (
    outline_title,
    partner_position_text,
    product_location,
)
from .facts.house_settings import frame_form_of, reference_text_of
from .facts.roles import function_role
from .facts.subjects import is_unit_boundary
from .frame_labels import cell_labels
from .harness import reading_cables
from .instance_tag import instance_name, instance_tags
from .lookups import terminal_strip, unit_chain
from .order import NaturalKey, natural_key, unit_designation_key
from .order_ladder import ladder_key
from .page_reference_text import pdf_page
lazy from .rows import HarnessCable
lazy from .rows_sheet import DiagramSheet

__all__ = [
    "DIAGRAM_CABLE_ONE_BOX",
    "DIAGRAM_LOOSE_WIRE",
    "BoxEnd",
    "BoxKey",
    "DiagramFact",
    "DiagramLine",
    "box_dashed",
    "box_lines",
    "box_of",
    "box_order",
    "diagram_facts",
    "diagram_lines",
    "diagram_marker_text",
    "end_box",
]

DIAGRAM_CABLE_ONE_BOX = "DIAGRAM_CABLE_ONE_BOX"
DIAGRAM_LOOSE_WIRE = "DIAGRAM_LOOSE_WIRE"

type BoxKey = Id[Unit] | Id[Item]


@value
class BoxEnd:
    """The box one cable end reaches, and the item the end lands on inside it.

    `box` is a unit instance (`Id.kind` says so) or a root item. `landed` is the end's strip, or
    the item it lands on. `anchored` is true when that item is a
    terminal strip or a connector item, the only landings a tab names.
    """

    box: Id[Any]
    landed: Id[Item]
    anchored: bool


@value
class DiagramLine:
    """One line of a diagram: a cable between two boxes, `a` before `b` in box order.

    `designation` is the cable's, as the cable list prints it in that reading. A tab is the text at
    the line's end on that box, or `None` for none.
    """

    cable: Id[Item]
    a: Id[Any]
    b: Id[Any]
    designation: str
    tab_a: str | None
    tab_b: str | None


@value
class DiagramFact:
    """A finding of the diagram in data form: a code and its subject.

    The layout engine turns it into a `Finding`, with the severity its code carries.
    """

    code: str
    subject: Id[Any]


def _connector_of(model: Model, port: Id[Terminal]) -> Id[Function] | None:
    """The connector-kind function `port` belongs to, else `None`."""
    function = terminals(model)[port].function
    return function if function_role(model, function).pin_group else None


def box_of(model: Model, landed: Id[Item], unit: Id[Unit] | None) -> BoxKey | None:
    """The reading's box holding `landed`: a child unit instance, or the root item itself.

    A unit-held item climbs `unit_chain`, a unit-less one its `parent` chain. `None` when `landed`
    lies outside the reading or under a cable or harness.
    """
    root = item_root(model, landed)
    if is_cable(model, root) or is_harness(model, root):
        return None
    owner = item_unit(model, landed)
    chain = [] if owner is None else unit_chain(model, owner)
    if unit is None:
        return chain[-1] if chain else root
    if unit not in chain:
        return None
    at = chain.index(unit)
    return root if at == 0 else chain[at - 1]


def end_box(model: Model, port: Id[Terminal], unit: Id[Unit] | None) -> BoxEnd | None:
    """The box the end at `port` reaches in `unit`'s reading, or `None` when it reaches none.

    A plug of a cable or harness (a connector end on a direct child of it) reaches no box. The
    item then climbs to a root item, or in a unit-held case to the reading's child unit instance.
    An end outside the reading reaches none. One walk serves a cable core and a loose wire. A junction's end is its pin's (R5986).
    """
    port = junction_at(model, port)
    item = item_of_port(model, port)
    landed = cable_end_owner(model, item)
    connector = _connector_of(model, port)
    anchored = terminal_strip(model, item) is not None or connector is not None
    if connector is not None and is_owned_plug(model, item):
        return None
    box = box_of(model, landed, unit)
    return None if box is None else BoxEnd(box=box, landed=landed, anchored=anchored)


def box_order(model: Model, box: BoxKey, unit: Id[Unit] | Id[Document] | None) -> tuple[tuple[NaturalKey, ...], bool, tuple[object, ...]]:
    """Boxes in text order: by the lines a box prints, then a unit instance by its designation and key, an item by its ladder key."""
    lines = tuple(natural_key(line) for line in box_lines(model, box, unit))
    if is_unit_boundary(box):
        return lines, True, (unit_designation_key(model, cast("Id[Unit]", box)), units_table(model)[cast("Id[Unit]", box)].key)
    return lines, False, ladder_key(model, cast("Id[Item]", box))


def _cable_ends(model: Model, cable: HarnessCable, unit: Id[Unit] | None) -> dict[Id[Any], list[BoxEnd]]:
    """The ends the cores of `cable` reach, by box, the boxes in text order."""
    found: dict[Id[Any], list[BoxEnd]] = {}
    for core in cable.cores:
        for port in (core.end_a, core.end_b):
            end = end_box(model, port, unit)
            if end is not None:
                found.setdefault(end.box, []).append(end)
    return dict(sorted(found.items(), key=lambda pair: box_order(model, pair[0], unit)))


def _tab(model: Model, box: Id[Any], ends: list[BoxEnd], unit: Id[Unit] | None) -> str | None:
    """The tab at a line's end on `box`: its one strip or connector item, or `None`.

    Read in the box's own unit when line 1 holds its tag, else in the reading. `None` when the
    ends land on several items, on anything but a strip or connector, or on the box's own item.
    """
    landed = {end.landed for end in ends}
    if len(landed) != 1 or not all(end.anchored for end in ends) or box in landed:
        return None
    reading = box if is_unit_boundary(box) and instance_tags(model, box, unit) else unit
    return printed_designation(model, landed.pop(), unit=reading)


def _core_pairs(model: Model, cable: HarnessCable, unit: Id[Unit] | None) -> dict[tuple[Id[Any], Id[Any]], tuple[list[BoxEnd], list[BoxEnd]]]:
    """The box pairs the cores of `cable` join, each with the core ends on its first and second box, text order within a pair."""
    rank = {box: n for n, box in enumerate(_cable_ends(model, cable, unit))}
    pairs: dict[tuple[Id[Any], Id[Any]], tuple[list[BoxEnd], list[BoxEnd]]] = {}
    for core in cable.cores:
        first, second = (end_box(model, port, unit) for port in (core.end_a, core.end_b))
        if first is None or second is None or first.box == second.box:
            continue
        if rank[first.box] > rank[second.box]:
            first, second = second, first
        at_first, at_second = pairs.setdefault((first.box, second.box), ([], []))
        at_first.append(first)
        at_second.append(second)
    return pairs


def diagram_lines(model: Model, reading: Id[Unit] | Id[Document] | None) -> tuple[DiagramLine, ...]:
    """The lines of `reading`'s diagram, sorted; none means the reading gets no page.

    A cable draws one line for each pair of boxes its cores join, each printing the cable's own
    designation (`-W1`, layout-0259). A pair no core joins gets no line (KI-1461).
    """
    unit = reading_unit(model, reading)
    lines = [
        DiagramLine(
            cable=cable.cable,
            a=a,
            b=b,
            designation=cable.designation,
            tab_a=_tab(model, a, at_a, unit),
            tab_b=_tab(model, b, at_b, unit),
        )
        for cable in reading_cables(model, reading)
        for (a, b), (at_a, at_b) in _core_pairs(model, cable, unit).items()
    ]
    return tuple(
        sorted(
            lines,
            key=lambda line: (
                natural_key(line.designation),
                line.cable,
                render_id(line.a),
                render_id(line.b),
            ),
        )
    )


def box_lines(model: Model, box: BoxKey, reading: Id[Unit] | Id[Document] | None) -> tuple[str, ...]:
    """The text of a box in `reading`.

    A unit instance: line 1, the location its items print then its tag (`-U1`), left out when both
    are empty; line 2, `outline_title`. An item: its `end_label`, one line.
    """
    unit = reading_unit(model, reading)
    if not is_unit_boundary(box):
        return (end_label(model, cast("Id[Item]", box), unit),)
    instance = cast("Id[Unit]", box)
    tags = instance_tags(model, instance, unit)
    roots = unit_own_roots(model, instance)
    context = unit_list_context(model, unit, None)
    place = product_location(model, min(roots), context, unit=unit) if roots else ""
    head = place + (instance_name(tags) if tags else "")
    return (*((head,) if head else ()), outline_title(model, instance))


def box_dashed(model: Model, box: BoxKey) -> bool:
    """Whether the box stands for an item by others: the overview keeps it out of its field devices."""
    return not is_unit_boundary(box) and end_by_others(model, cast("Id[Item]", box))


def _cable_facts(model: Model, unit: Id[Unit] | None) -> tuple[DiagramFact, ...]:
    """`DIAGRAM_CABLE_ONE_BOX`, one per cable whose cores join no pair of boxes (R3786)."""
    return tuple(
        DiagramFact(code=DIAGRAM_CABLE_ONE_BOX, subject=cable.cable) for cable in reading_cables(model, unit) if not _core_pairs(model, cable, unit)
    )


def _loose_wires(model: Model) -> tuple[DiagramFact, ...]:
    """`DIAGRAM_LOOSE_WIRE` for a conductor with no cable whose ends reach two different boxes."""
    facts = []
    for conductor in conductors(model).values():
        if conductor.carrier is not None:
            continue
        a, b = (end_box(model, port, None) for port in (conductor.a, conductor.b))
        if a is not None and b is not None and a.box != b.box:
            facts.append(DiagramFact(code=DIAGRAM_LOOSE_WIRE, subject=conductor.id))
    return tuple(facts)


def diagram_facts(model: Model, reading: Id[Unit] | Id[Document] | None) -> tuple[DiagramFact, ...]:
    """The findings of `reading`'s diagram as facts, sorted by code and subject.

    `DIAGRAM_CABLE_ONE_BOX` for a cable of the reading;
    `DIAGRAM_LOOSE_WIRE` in the system reading only: a unit's schematic draws every wire it has.
    """
    unit = reading_unit(model, reading)
    if reading is not None and unit is None:
        return ()  # a keep document's cables are the system's, which report them
    found = (*_cable_facts(model, unit), *(_loose_wires(model) if unit is None else ()))
    return tuple(sorted(found, key=lambda fact: (fact.code, render_id(fact.subject))))  # a DiagramFact, not a Finding: keeps its key (R2711)


def diagram_marker_text(model: Model, sheet: DiagramSheet, at_sheet: int, column: int, row: str) -> str:
    """The text a cut marker on `sheet` prints: its partner's cell `column`, `row` on sheet number `at_sheet`, `p3:3B`.

    The cell is the partner marker's, read by the caller from the layout layer's `frame_cell`. Both
    sheets are pages of one PDF, so the page numbers are `pdf_page`'s (model-0436).
    """
    page = sheet_for(model, PageKind.BLOCK_DIAGRAM)
    labels = cell_labels(frame_form_of(model), page.frame_rows, column, row)
    pages = pdf_page(model, sheet), pdf_page(model, replace(sheet, number=at_sheet))
    return partner_position_text(reference_text_of(model), *pages, labels)
