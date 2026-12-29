"""Values in, SVG out, no knowledge of the caller.

`svg` draws a `Drawing` with a symdef `Library` and a `Style`; it imports no model.
"""

from decimal import Decimal
from typing import TYPE_CHECKING

import symdef
from symdef import Weight, from_divisions, group_mm, sheet_svg

from electrical_symbols import drawn_symbol
from fransys_layout.symbols import repeated, symdef_orientation

from ._drawn_text import text_tag
from ._numbers import printed_font_mm

if TYPE_CHECKING:
    from fransys_layout.core import Orientation
    from fransys_layout.drawing import (
        Drawing,
        DrawnOutline,
        DrawnSymbol,
        DrawnWire,
        Style,
    )

__all__ = ["DrawError", "svg"]


class DrawError(ValueError):
    """A drawing `svg` cannot draw: the message names the thing and the fix.

    `svg` raises it for a record it cannot draw: an unknown es key, a stretch the symbol lacks,
    a bad marker side, outline points that are not a rectangle, or a symbol with bad
    `offsets`, `poles` or `leads`. The facade's `build` turns it into one `DRAW_PROBLEM` ERROR
    per drawing set, so a consumer sees a finding and never this exception.
    """


#: A frame's points: two distinct x and y; two opposite corners or all four.
_BOX_SIDES = (2, 2)
_BOX_POINTS = (2, 4)


def _mm(grid: int, style: Style, divisions: int) -> Decimal:
    """`grid` G as mm, in `Decimal`."""
    return Decimal(grid) * Decimal(str(style.module_mm)) / Decimal(divisions)


def _label_font(library: symdef.Library, style: Style) -> tuple[str, Decimal]:
    """The label's family and its font size in mm (to 0.0001)."""
    return style.label_family, printed_font_mm(library, Decimal(str(style.label_height_mm)))


def _fragment(
    symbol: symdef.Symbol,
    library: symdef.Library,
    style: Style,
    placed: DrawnSymbol | None = None,
    wire: DrawnWire | None = None,
) -> str:
    """The toolkit's SVG body of `symbol` with the style's pens, dash and font; `placed` adds its tint, mute and slot texts, `wire` its identity."""
    family, size = _label_font(library, style)
    return symdef.to_fragment_mm(
        symbol,
        module_mm=style.module_mm,
        weights_mm={Weight.NORMAL: style.line_thin_mm, Weight.THICK: style.line_thick_mm},
        dash_mm=_symbol_dash(style),
        dash_dot_mm=_outline_dash(style),
        font_family=family,
        font_mm=float(size),
        library=library,
        required_slots=library.required_slots,
        tint=placed.tint if placed else None,
        muted=style.muted_colour if placed and placed.muted else None,
        texts=(dict(placed.slots) or None) if placed else None,
        ident=wire.id if wire else "",
        classes=wire.kind if wire else "",
        data=wire.data if wire else (),
        title=wire.title if wire else "",
    )


def _symbol_dash(style: Style) -> tuple[float, float]:
    """The `symbol` dash of the style as a (dash, gap) pair."""
    dash, gap = dict(style.dashes)["symbol"]
    return dash, gap


def _outline_dash(style: Style) -> tuple[float, float, float, float]:
    """The `outline` dash of the style as symdef's (dash, gap, dot, gap) four."""
    dash, gap, dot, dot_gap = dict(style.dashes)["outline"]
    return dash, gap, dot, dot_gap


def _stretched(symbol: symdef.Symbol, drawn: DrawnSymbol, grid: symdef.Grid) -> symdef.Symbol:
    """`symbol` stretched x then y; the port `offsets` (G) apply on the one stretch axis.

    A symbol with `texts` takes its offsets in `drawn_symbol`, which builds it at them.
    """
    lengths = dict(drawn.stretch)
    offsets = {} if drawn.texts else {p: from_divisions(grid, at) for p, at in drawn.offsets}
    if offsets and len(lengths) != 1:
        msg = (
            f"symbol {drawn.id!r} has offsets but {len(lengths)} stretch axes: offsets name"
            " the coordinate along the one stretch axis; send exactly one"
        )
        raise DrawError(msg)
    for axis in ("x", "y"):
        if axis in lengths:
            length = from_divisions(grid, lengths[axis])
            symbol = symdef.stretch(symbol, axis, length, offsets=offsets or None)
    return symbol


def turn(symbol: symdef.Symbol, orient: Orientation) -> symdef.Symbol:
    """`symbol` turned to the orientation named `orient`: the one place render turns a symbol."""
    return symdef.orient(symbol, symdef_orientation(orient))


def _built(drawn: DrawnSymbol, library: symdef.Library) -> symdef.Symbol:
    """The `drawn_symbol` stretched, with the bound leads of `drawn.leads` only, then turned."""
    if drawn.n > 1:
        msg = f"symbol {drawn.id!r} has {drawn.n} rows: a table's rows are its `texts`; send n=1"
        raise DrawError(msg)
    made = drawn_symbol(
        drawn.key,
        drawn.texts,
        library=library,
        offsets=dict(drawn.offsets),
        sides=dict(drawn.sides),
        turn=drawn.turn,
    )
    repeated_symbol = repeated(made, drawn.poles, library)
    symbol = _stretched(repeated_symbol, drawn, library.grid)
    try:
        symbol = symdef.leads(symbol, drawn.leads)
    except symdef.UnknownNameError as error:
        msg = f"symbol {drawn.id!r} ({drawn.key!r}, {drawn.poles} poles): {error}; fix the record's `leads` or `poles`"
        raise DrawError(msg) from error
    return turn(symbol, drawn.orient)


def _symbol(drawn: DrawnSymbol, library: symdef.Library, style: Style) -> str:
    """`<g>` of one symbol, translated to its position."""
    body = _fragment(
        _built(drawn, library),
        library,
        style,
        drawn,
    )
    return _placed(body, (drawn.x, drawn.y), style, library.grid, drawn)


def _placed(body: str, at: tuple[int, int], style: Style, grid: symdef.Grid, drawn: DrawnSymbol | DrawnOutline) -> str:
    """`body` in a `<g>` translated to `at` in G, carrying `drawn`'s id, class, data and title."""
    x, y = (float(_mm(n, style, grid.divisions_per_module)) for n in at)
    return group_mm(body, (x, y), ident=drawn.id, classes=drawn.kind, data=drawn.data, title=drawn.title)


def _library_symbol(key: str, what: str, id_: str, library: symdef.Library) -> symdef.Symbol:
    """The library symbol `key` of a drawn `what`, or a DrawError naming the record and the key."""
    try:
        return library.get(key)
    except symdef.UnknownSymbolError as error:
        msg = f"{what} {id_!r}: {error}; fix the es key {key!r}"
        raise DrawError(msg) from error


def _outline(outline: DrawnOutline, library: symdef.Library, style: Style) -> str:
    """The frame symbol `outline.key` stretched to the box of its points, then its label."""
    symbol = _library_symbol(outline.key, "outline", outline.id, library)
    xs, ys = {x for x, _ in outline.points}, {y for _, y in outline.points}
    if (len(xs), len(ys)) != _BOX_SIDES or len(set(outline.points)) not in _BOX_POINTS:
        msg = (
            f"outline {outline.id!r} has points {outline.points}: a frame symbol draws a"
            " rectangle; send its four corners (closed or not) or two opposite ones"
        )
        raise DrawError(msg)
    try:
        for axis, extent in (("x", xs), ("y", ys)):
            symbol = symdef.stretch(symbol, axis, from_divisions(library.grid, max(extent) - min(extent)))
    except symdef.SymdefError as error:
        msg = f"outline {outline.id!r} ({outline.key!r}): {error}; use a frame es key"
        raise DrawError(msg) from error
    body = _fragment(symbol, library, style)
    placed = _placed(body, (min(xs), min(ys)), style, library.grid, outline)
    return placed + (text_tag(outline.label, library, style) if outline.label else "")


def _wire(wire: DrawnWire, library: symdef.Library, style: Style) -> str:
    """The library wire style through the wire's points, in absolute mm."""
    points = [(from_divisions(library.grid, x), from_divisions(library.grid, y)) for x, y in wire.points]
    try:
        drawn = symdef.wire(library, wire.style, points, lanes=wire.lanes)
    except (symdef.InvalidValueError, symdef.UnknownNameError) as error:
        msg = f"wire {wire.id!r} ({wire.lanes} lanes) cannot be drawn: {error}"
        raise DrawError(msg) from error
    return _fragment(drawn, library, style, wire=wire)


def svg(
    drawing: Drawing,
    library: symdef.Library,
    style: Style,
    *,
    sheet_mm: tuple[int, int, int, int] | None = None,
) -> str:
    """The `<svg>` text of `drawing`: every symbol, every wire, then every text.

    `sheet_mm` is (width, height, content_x, content_y) of the paper: the SVG is then the whole
    sheet with the drawing at the content box, as `diagram_sheets` draws it (render-0027).
    Without it the SVG is the drawing's area alone.
    """
    parts = [_outline(outline, library, style) for outline in drawing.outlines]
    parts += [_symbol(sym, library, style) for sym in drawing.symbols]
    parts += [_wire(wire, library, style) for wire in drawing.wires]
    parts += [text_tag(text, library, style) for text in drawing.texts]
    body = "".join(parts)
    if sheet_mm is None:
        divisions = library.grid.divisions_per_module
        return sheet_svg(float(_mm(drawing.area.w, style, divisions)), float(_mm(drawing.area.h, style, divisions)), body, margin_mm=0)
    width, height, x, y = sheet_mm
    return sheet_svg(width, height, group_mm(body, (x, y)), margin_mm=0)
