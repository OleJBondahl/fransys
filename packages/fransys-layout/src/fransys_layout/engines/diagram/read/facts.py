"""One reading's `DiagramFacts`: boxes in text order, lines in line order, the A2 sheet in G."""

from dataclasses import replace
from functools import partial
from typing import Any

from fransys_layout.engines.overview.sheet_values import DiagramFacts, PlaceRoom, PlaceTitle
from fransys_layout.engines.overview.sizes import marker_reach, measured_box, measured_line
from fransys_layout.geometry import WIRING_GRID
from fransys_layout.symbols import frame_extent, outline_room, text_room_on, text_width_g
from fransys_model.derive import box_place_chain, location_place_title
from fransys_model.derive.block_diagram import box_lines, box_order, box_places, diagram_lines
from fransys_model.layout import sheet_for, tuning_of
from fransys_model.vocab import PageKind
lazy from fransys_layout.symbols import SymbolLibrary
lazy from fransys_model.kernel import Id, Model


def _room(library: SymbolLibrary) -> PlaceRoom:
    """The unit-outline symbol's room, as the facts carry it."""
    room = outline_room(library)
    return PlaceRoom(
        margin=room.margin,
        title_x=room.label.x,
        title_y=room.label.y,
        title_height=room.label.h,
        least_width=room.least.w,
        least_height=room.least.h,
    )


def diagram_reading(model: Model, unit: Id[Any] | None, library: SymbolLibrary) -> DiagramFacts | None:
    """The facts of `unit`'s diagram, or `None` when the reading has no line (no page)."""
    lines = diagram_lines(model, unit)
    if not lines:
        return None
    tuning, sheet = tuning_of(model), sheet_for(model, PageKind.BLOCK_DIAGRAM)
    height = text_room_on(model, sheet, library)
    measure = partial(text_width_g, library.font, height=height)
    marker_w = marker_reach(library)
    width, depth = frame_extent(library, sheet)
    reached = {box for line in lines for box in (line.a, line.b)}
    boxes = sorted(reached, key=lambda box: box_order(model, box, unit))
    own = box_place_chain(model, unit) if unit is not None else ()
    places = box_places({box: box_place_chain(model, box) for box in boxes}, own)
    above = {node: parent for box in boxes for node, parent in zip(places[box], (None, *places[box]), strict=False)}
    titles = tuple(PlaceTitle(frame=n, text=(t := location_place_title(model, n, up)), width=measure(t)) for n, up in above.items())
    return DiagramFacts(
        frames=titles,
        room=_room(library) if titles else None,
        scope=unit,
        boxes=tuple(
            replace(measured_box(box, box_lines(model, box, unit, framed=bool(places[box])), measure, dashed=False), places=places[box])
            for box in boxes
        ),
        lines=tuple(
            replace(measured_line((ln.cable, ln.a, ln.b), ln.designation, (ln.tab_a, ln.tab_b), measure, marker_w), cores=ln.cores) for ln in lines
        ),
        text_height=height,
        turn_penalty=tuning.route_turn_penalty,
        crossing_penalty=tuning.route_crossing_penalty,
        row_gap=tuning.overview_row_gap * WIRING_GRID,
        track_pitch=tuning.overview_track_pitch * WIRING_GRID,
        page_pad=tuning.page_pad * WIRING_GRID,
        width=width,
        height=depth,
        nest_same=True,
    )
