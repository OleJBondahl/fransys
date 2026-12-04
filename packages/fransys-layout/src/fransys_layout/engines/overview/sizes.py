"""Every size, gap and pitch of the diagram engine, in G, each a named constant.

All are multiples of `WIRING_GRID` so boxes, tabs and tracks sit on the grid `grid_path` steps on.
"""

lazy from collections.abc import Iterable

from fransys_layout.core import grid_up
from fransys_layout.engines.overview.sheet_values import BoxFacts, Ident, LineFacts
from fransys_layout.geometry import WIRING_GRID, text_width_g
from fransys_layout.symbols import CUT_MARKER, CUT_MARKER_SLOT, fitted_marker_views, library_symbol, marker_views
lazy from fransys_layout.symbols import SymbolLibrary

G = WIRING_GRID

TEXT_PAD = G  # inside a box, left and right of its texts
TEXT_LEAD = G // 2  # the lead beside a text line: one clearance value for text
TAB_PAD = G // 2  # around a tab's text: its width is the text and twice this
LABEL_PAD = G  # either side of a line label, in its label room
ROW_GAP = 3 * G  # between two boxes of a column
TRACK_PITCH = 2 * G  # between two tracks of a channel


def attach_pitch(text_height: int) -> int:
    """The distance between two line ends on a box edge: a tab, a label and room, on the grid."""
    return grid_up(2 * text_height + G, WIRING_GRID)


def tab_height(text_height: int) -> int:
    """A tab's height: its text and its padding twice."""
    return text_height + 2 * TAB_PAD


def tab_reach(text_width: int) -> int:
    """How far a tab sticks out of its box edge, on the grid: where its line touches (its text and its padding twice)."""
    return grid_up(text_width + 2 * TAB_PAD, WIRING_GRID)


def marker_reach(library: SymbolLibrary, text: str | None = None) -> int:
    """The room a cut marker takes past its stub end once its slot holds `text` (the bare symbol when None), on the grid."""
    symbol = library_symbol(library, CUT_MARKER)
    views = fitted_marker_views(symbol, CUT_MARKER_SLOT, text, library) if text else marker_views(symbol, library)
    return grid_up(views["R0"].w, WIRING_GRID)


def stub_reach(label_width: int, marker_w: int) -> int:
    """The length of a jump stub: its marker's width, or its label's width and a lead either side."""
    return max(marker_w, grid_up(label_width + 2 * TEXT_LEAD, WIRING_GRID))


def label_room(label_width: int) -> int:
    """The room a line label takes in a channel, on the grid: its text and the padding twice."""
    return grid_up(label_width + 2 * LABEL_PAD, WIRING_GRID)


def measured_box(box: Ident, texts: Iterable[str], height: int, *, dashed: bool) -> BoxFacts:
    """A box's facts: each text line and its width at `height`."""
    lines = tuple(texts)
    return BoxFacts(box=box, texts=lines, text_widths=tuple(text_width_g(t, height=height) for t in lines), dashed=dashed)


def measured_line(ends: tuple[Ident, Ident, Ident], label: str, tabs: tuple[str | None, str | None], height: int, marker_w: int) -> LineFacts:
    """A line `(cable, a, b)`'s facts: its label and the text of each tab it has (None for no tab), each with its width, and its marker's reach."""
    tab_a, tab_b = (None if t is None else text_width_g(t, height=height) for t in tabs)
    return LineFacts(
        cable=ends[0],
        a=ends[1],
        b=ends[2],
        label=label,
        label_width=text_width_g(label, height=height),
        tab_a=tab_a,
        tab_b=tab_b,
        tab_a_text=tabs[0],
        tab_b_text=tabs[1],
        marker_w=marker_w,
    )


def tab_text(line: LineFacts, box: Ident) -> str:
    """The text of the tab `line` has on `box`: its `b` end's when both ends are the box, as the render dict was."""
    return (line.tab_b_text if line.b == box else line.tab_a_text) or ""
