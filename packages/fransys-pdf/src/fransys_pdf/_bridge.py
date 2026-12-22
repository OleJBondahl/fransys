"""The terminal list's Bridge column: bridge lanes of placed Bridge mark images (pdf-0049).

render draws the `line` and the `tick` (render-0021); pdf places them in a row's cell and draws no
line of its own. `%` of the cell height is the row's own because the cell is `breakable: false`.
"""

from dataclasses import dataclass
from typing import TYPE_CHECKING

from fransys_model.derive import BRIDGE_PIECES, bridge_lane_count, bridge_piece_key

from ._typst import literal
from .errors import PdfError

if TYPE_CHECKING:
    from collections.abc import Mapping

    from fransys_model.derive import BridgeLanes, BridgePieceRow


@dataclass(frozen=True, slots=True)
class _BridgeMark:
    """One row's mark in one lane: half-lines `top`/`bottom` (both: through), `tick`."""

    top: bool
    bottom: bool
    tick: bool


def bridge_geometry(groups: tuple[int | None, ...], lanes: BridgeLanes) -> tuple[tuple[_BridgeMark | None, ...], ...]:
    """One entry per row, a mark (or `None`) per lane; an empty tuple with no group."""
    rows: list[list[_BridgeMark | None]] = [[None] * bridge_lane_count(lanes) for _ in groups]
    for span in lanes.lanes:
        for index in range(span.first, span.last + 1):
            rows[index][span.lane] = _BridgeMark(
                top=index != span.first,
                bottom=index != span.last,
                tick=groups[index] == span.group,
            )
    return tuple(tuple(row) for row in rows)


def bridge_lane_x_mm(lane_count: int, gap_mm: float, column_mm: float) -> tuple[float, ...]:
    """Each lane's x offset (mm): centred in the Bridge column of `column_mm`, `gap_mm` (a line's width) apart."""
    centre = column_mm / 2
    offset = (lane_count - 1) / 2
    return tuple(centre + (index - offset) * gap_mm for index in range(lane_count))


def piece_of(pieces: Mapping[str, BridgePieceRow] | None, piece: str) -> BridgePieceRow:
    """The Bridge mark `piece` render drew; a missing one is a caller error, never a blank."""
    key = bridge_piece_key(piece)
    if pieces is None or key not in pieces:
        msg = f"no Bridge mark piece {key!r}: pass `fransys_render.bridge_pieces()` as `bridges` to `fransys_pdf.source`"
        raise PdfError(msg)
    return pieces[key]


def _image(piece: BridgePieceRow, extent: str) -> str:
    return f'image(bytes({literal(piece.svg)}), format: "svg", {extent}, fit: "stretch")'


def _place(dx_mm: float, dy: str, image: str) -> str:
    return f"#place(top+left, dx: {dx_mm:g}mm, dy: {dy}, {image})\n"


def _bridge_mark_typst(mark: _BridgeMark | None, x_mm: float, line: BridgePieceRow, tick: BridgePieceRow) -> str:
    """One lane's marks for one row as placed images; line `y` and height are % of the cell."""
    if mark is None:
        return ""
    parts = []
    if mark.top or mark.bottom:
        top, bottom = (0 if mark.top else 50), (100 if mark.bottom else 50)
        extent = f"width: {line.width_mm:g}mm, height: {bottom - top}%"
        parts.append(_place(x_mm - line.width_mm / 2, f"{top}%", _image(line, extent)))
    if mark.tick:
        extent = f"width: {tick.width_mm:g}mm, height: {tick.height_mm:g}mm"
        dy = f"50% - {tick.height_mm / 2:g}mm"
        parts.append(_place(x_mm - tick.width_mm / 2, dy, _image(tick, extent)))
    return "".join(parts)


def bridge_cell_typst(row_marks: tuple[_BridgeMark | None, ...], pieces: Mapping[str, BridgePieceRow] | None, column_mm: float) -> str:
    """One row's Bridge cell (pdf-0007, 0049): `breakable: false` scopes `%` to the row."""
    if not row_marks:
        return 'table.cell(inset: 0pt, text(""))'
    line, tick = (piece_of(pieces, piece) for piece in BRIDGE_PIECES)
    xs = bridge_lane_x_mm(len(row_marks), line.width_mm, column_mm)
    content = "".join(_bridge_mark_typst(mark, x, line, tick) for mark, x in zip(row_marks, xs, strict=True))
    return f"table.cell(inset: 0pt, breakable: false)[{content}]"
