"""The text of one cable or conductor end, in its two styles (design 7.7).

A port's far end, a cable-list end and a drawn end share one function and one `PrintContext`.
"""

from dataclasses import dataclass
from typing import cast

from fransys_model.derive.designation import (
    connector_segment,
    end_outside_nested_unit,
    product_designation,
)
from fransys_model.derive.facts.item_of_port import item_of_port
from fransys_model.derive.facts.junctions import junction_at
from fransys_model.derive.location_text import far_end, product_designation_in
lazy from fransys_model.derive.texts.context import PrintContext
lazy from fransys_model.kernel import Id, Model
lazy from fransys_model.vocab.core import Function, Item, Terminal


@dataclass(frozen=True, slots=True)
class EndTextStyle:
    """Which words an end prints: a `port` id, the connector `segment`."""

    port: bool = False
    segment: bool = False


FAR_END = EndTextStyle(port=True)
LIST_END = EndTextStyle(segment=True)


def end_designation(model: Model, item: Id[Item], ctx: PrintContext) -> str:
    """The end at `item`: absolute, `""` outside `ctx.reading`'s nested unit, else local."""
    if ctx.reading is None:
        return product_designation(model, item)
    if end_outside_nested_unit(model, item, ctx.reading, design=ctx.design):
        return ""
    return product_designation_in(model, item, ctx.location, unit=ctx.reading)


def end_parts(model: Model, port: Id[Terminal], ctx: PrintContext) -> tuple[str, str]:
    """A port's far end as `(device, ":pin")`; both "" outside the reading's nested unit.

    The one split of a port end: `end_text` joins it, the core list prints the two cells.
    """
    if (at := junction_at(model, port)) != port:
        device, pin = end_parts(model, at, ctx)
        return f"\N{BULLET} {device}", pin
    if end_outside_nested_unit(model, item_of_port(model, port), ctx.reading, design=ctx.design):
        return "", ""
    return far_end(model, port, ctx.location, unit=ctx.reading)


def end_text(
    model: Model,
    end: Id[Terminal] | Id[Item],
    style: EndTextStyle,
    ctx: PrintContext,
    connector: Id[Function] | None = None,
) -> str:
    """One end as printed; `end` is a port id for a `port` style, else an item id."""
    if style.port:
        return "".join(end_parts(model, cast("Id[Terminal]", end), ctx))
    item = cast("Id[Item]", end)
    label = end_designation(model, item, ctx)
    if style.segment and connector is not None and label:
        label += connector_segment(model, connector)
    return label
