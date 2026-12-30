"""The widths and flags of one drawable block, read from the model's drawing facts."""

from dataclasses import dataclass
from functools import partial
from itertools import count
from typing import Any
lazy from collections.abc import Callable, Iterator, Mapping

from fransys_layout.engines.cable.read.values import (
    BlockFacts,
    CableFacts,
    CoreFacts,
    EndFacts,
    PinFacts,
)
from fransys_layout.geometry import WIRING_GRID
from fransys_layout.symbols import text_room_on, text_width_g
from fransys_model.derive import (
    HarnessCable,
    HarnessCore,
    end_outside_nested_unit,
    printed_designation,
)
from fransys_model.derive.cable_drawing import (
    DrawnOpen,
    block_brackets,
    block_cables,
    block_wires,
    cable_heading,
    core_texts,
    drawn_open_cores,
    drawn_pins,
    end_by_others,
    end_label,
    end_rows,
    pair_room,
    row_links,
)
from fransys_model.layout import sheet_format_of, tuning_of
lazy from fransys_layout.symbols import SymbolLibrary
lazy from fransys_model.kernel import Id, Model


@dataclass
class _Ctx:
    """What `_cores_of` shares across one block's cables: the key counter, links, open cores."""

    keys: Iterator[int]
    links: set[Id[Any]]
    opens: tuple[DrawnOpen, ...]
    measure: Callable[[str], int]


def _end(model: Model, subject: Id[Any], item: Id[Any], unit: Id[Any] | None, measure: Callable[[str], int]) -> EndFacts:
    """One end's flags, label width and drawn pins."""
    blank = end_outside_nested_unit(model, item, unit)
    label = end_label(model, item, unit, subject)
    return EndFacts(
        item=item,
        blank=blank,
        label_width=measure(label),
        label=label,
        pins=tuple(
            PinFacts(
                port=pin.port,
                landed=pin.landed,
                marking_width=measure(pin.marking),
                marking=pin.marking,
                cores=pin.cores,
            )
            for pin in drawn_pins(model, subject, item, unit)
        ),
    )


def _cores_of(cable: HarnessCable, texts: Mapping[Id[Any], str], ctx: _Ctx) -> tuple[CoreFacts, ...]:
    """One cable's cores and open cores by core number; keys run on over the whole block."""
    opens = {one.index: one for one in ctx.opens if one.cable == cable.cable}
    byindex: dict[int, HarnessCore | DrawnOpen] = {core.index: core for core in cable.cores}
    byindex |= opens
    found = []
    for index in sorted(byindex):
        core = byindex[index]
        if isinstance(core, DrawnOpen):
            found.append(
                CoreFacts(
                    key=next(ctx.keys),
                    conductor=core.core,
                    end_a=core.anchor,
                    end_b=core.anchor,
                    text_width=ctx.measure(texts[core.core]),
                    text=texts[core.core],
                    open=True,
                    landed=core.landed,
                )
            )
        else:
            found.append(
                CoreFacts(
                    key=next(ctx.keys),
                    conductor=core.conductor,
                    end_a=core.end_a,
                    end_b=core.end_b,
                    text_width=ctx.measure(texts[core.conductor]),
                    text=texts[core.conductor],
                    link=core.conductor in ctx.links,
                )
            )
    return tuple(found)


def _cables(model: Model, subject: Id[Any], unit: Id[Any] | None, measure: Callable[[str], int], keys: Iterator[int]) -> tuple[CableFacts, ...]:
    """The block's cables in print order; core keys run on over the whole block."""
    cables = block_cables(model, subject, unit)
    ctx = _Ctx(
        keys=keys,
        links=set(row_links(model, subject, unit)),
        opens=drawn_open_cores(model, cables),
        measure=measure,
    )
    texts = core_texts(model, subject, unit)
    headings = {cable.cable: cable_heading(model, cable) for cable in cables}
    return tuple(
        CableFacts(
            cable=cable.cable,
            external=end_by_others(model, cable.cable),
            heading_width=measure(headings[cable.cable]),
            heading=headings[cable.cable],
            cores=_cores_of(cable, texts, ctx),
        )
        for cable in cables
    )


def _wires(model: Model, subject: Id[Any], unit: Id[Any] | None, measure: Callable[[str], int], keys: Iterator[int]) -> tuple[CoreFacts, ...]:
    """The block's single wires in key order, their keys running on after the cables' cores."""
    links = set(row_links(model, subject, unit))
    return tuple(
        CoreFacts(
            key=next(keys),
            conductor=wire.conductor,
            end_a=wire.end_a,
            end_b=wire.end_b,
            text_width=measure(wire.text),
            text=wire.text,
            link=wire.conductor in links,
        )
        for wire in block_wires(model, subject, unit)
    )


def _harness_label(model: Model, subject: Id[Any], unit: Id[Any] | None) -> str | None:
    """The harness label, or None when the block's subject is a cable (no dashed box)."""
    first = block_cables(model, subject, unit)
    if first and first[0].cable == subject:
        return None
    return printed_designation(model, subject, unit=unit)


def block_facts(model: Model, subject: Id[Any], unit: Id[Any] | None, library: SymbolLibrary) -> BlockFacts:
    """The facts of one drawable block."""
    tuning = tuning_of(model)
    height = text_room_on(model, sheet_format_of(model, None), library)
    measure = partial(text_width_g, library.font, height=height)
    top, bottom = end_rows(model, subject, unit)
    keys = count(1)
    harness = _harness_label(model, subject, unit)
    brackets = block_brackets(model, subject, unit)
    return BlockFacts(
        subject=subject,
        scope=unit,
        text_height=height,
        turn_penalty=tuning.route_turn_penalty,
        crossing_penalty=tuning.route_crossing_penalty,
        pad=tuning.marker_padding,
        end_row=tuning.cable_end_row,
        box_least=tuning.cable_box_least,
        cables=_cables(model, subject, unit, measure, keys),
        top=tuple(_end(model, subject, item, unit, measure) for item in top),
        bottom=tuple(_end(model, subject, item, unit, measure) for item in bottom),
        harness_width=None if harness is None else measure(harness),
        harness_label=harness,
        wires=_wires(model, subject, unit, measure, keys),
        brackets=brackets,
        bracket_zone=pair_room(height, tuning.marker_padding, WIRING_GRID) if brackets else None,
        name=printed_designation(model, subject, unit=unit),
    )
