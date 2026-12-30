"""A `layout.link_marker` record read into the marker symbol it is drawn as (CORE-TEXTS C)."""

from typing import TYPE_CHECKING, cast

from electrical_symbols import (
    MARKER_FACING,
    MARKER_SLOT,
    MARKER_TURN_FACING,
    MARKER_TURNED,
    marker_symbol,
)
from fransys_layout.core import Box
from fransys_layout.drawing import DrawnSymbol
from fransys_layout.symbols import library_symbol, marker_rule
from fransys_model.derive import marker_line_targets
from fransys_model.derive.drawing_text import marker_text, reference_slot
from fransys_model.kernel import render_id
from fransys_model.layout import LinkMarker

from .drawn_identity import net_identity
from .placement_markers import ARROW
from .placement_views import marker_boxes

if TYPE_CHECKING:
    from electrical_symbols import Library
    from fransys_layout.core import Orientation
    from fransys_model.kernel import Id, Model
    from fransys_model.layout import Side
    from fransys_model.vocab import Document

__all__ = ["drawn_marker"]


def drawn_marker(model: Model, record: LinkMarker, library: Library, tints: tuple[str, ...], document: Id[Document] | None) -> DrawnSymbol:
    """The marker symbol of `record`'s kind, turned to its facing, with its derive text as `document` prints it."""
    slot = reference_slot(model, record)
    side = cast("Side", record.facing).name  # a link marker always stores its facing
    along = side in MARKER_TURN_FACING  # over or under a pin: the turned symbol, text along the wire
    key = MARKER_TURNED if along else marker_symbol(record.key[3])
    orient = cast("Orientation", "M" * record.mirrored + (MARKER_TURN_FACING if along else MARKER_FACING)[side])
    text = marker_text(model, document, record)
    own = marker_boxes(library, text)[cast("Orientation", MARKER_FACING[side])]  # keyed by the record's core orientation
    arrow = record.key[3] == ARROW
    size = (own.w, own.h + record.span)  # the printed text and the lanes it reaches over (R7214); the record's is the room
    slot = None if arrow and record.span else slot  # several lanes: several nets, no one tint
    stretch, body = marker_rule(library_symbol(library, key), orient, size, library, along=along)
    net = net_identity(model, record.port)
    targets = " ".join(render_id(end.id) for end in marker_line_targets(model, document, record) if isinstance(end, LinkMarker))
    return DrawnSymbol(
        id=render_id(record.id),
        key=key,
        x=record.x,
        y=record.y,
        orient=orient,
        slots=((MARKER_SLOT, text),),
        stretch=stretch,
        tint=None if slot is None else tints[slot],
        outline=Box(record.x + body.x, record.y + body.y, body.w, body.h),
        ports=(record.port.value,),
        net=net.net,
        kind="marker",
        data=(*net.data, *((("target", targets),) if targets else ())),
    )
