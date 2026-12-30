"""The reference marker's box at each orientation: the flag beside a pin, the turned one over it.

A marker over or under a pin reads along its wire (S20 M1-M6): it is `MARKER_TURNED`, one text
height wide, so markers on neighbouring pins never share a stagger level. A marker beside a pin is
the flag with horizontal text. Both are measured here once, so every box comes from one place.
"""

from dataclasses import dataclass, field
from functools import lru_cache
from typing import TYPE_CHECKING, get_args

from electrical_symbols import MARKER_SLOT, MARKER_TURNED
from fransys_layout.core import Orientation
from fransys_layout.symbols import fitted_marker_views, library_symbol, marker_views

if TYPE_CHECKING:
    from collections.abc import Mapping

    from electrical_symbols import Library
    from fransys_layout.core import Box

__all__ = ["MARKER", "MARKER_KEYS", "MARKER_MIRRORS", "marker_boxes"]

#: The symbol whose keep-out box is the reference marker's footprint beside a pin (layout-0305).
MARKER = "reference-marker"

#: Every library key a reference marker draws with: the flag and the turned one (es-0082).
MARKER_KEYS = frozenset({MARKER, MARKER_TURNED})

# Core orientation (R90 faces south, R270 north; M is the mirrored one) -> the turned symbol's turn.
_TURNED: dict[Orientation, Orientation] = {"R90": "R0", "MR270": "MR0", "R270": "R180", "MR90": "MR180"}
#: A turned flag's orientation to its mirror: the same tip and line order, the body on the other side of the pin (R7458).
MARKER_MIRRORS: frozendict[Orientation, Orientation] = frozendict({"R90": "MR270", "R270": "MR90"})
_FLAG = tuple(o for o in get_args(Orientation) if o not in _TURNED)  # the orientations read off the flag
_ALONG = tuple(dict.fromkeys(_TURNED.values()))  # the turned symbol's orientations read


@dataclass(frozen=True, slots=True)
class _Held:
    """A library held by identity: it holds mappings and so has no hash, and a held one keeps its id its own."""

    key: int
    library: Library = field(compare=False)


# kept: removing it cost +85% CPU on corpus panel_di16p, +67% on remote_io (A/B 2026-12-10, R5082)
@lru_cache(maxsize=4096)  # the boxes depend on the frozen library and the text alone; an entry holds its library, so its id is never reused
def _measured(held: _Held, text: str | None) -> Mapping[Orientation, Box]:
    library = held.library
    flag, turned = library_symbol(library, MARKER), library_symbol(library, MARKER_TURNED)
    if text is None:
        across, along = marker_views(flag, library, _FLAG), marker_views(turned, library, _ALONG)
    else:
        across = fitted_marker_views(flag, MARKER_SLOT, text, library, _FLAG)
        along = fitted_marker_views(turned, MARKER_SLOT, text, library, _ALONG)
    return frozendict({o: along[_TURNED[o]] if o in _TURNED else across[o] for o in get_args(Orientation)})


def marker_boxes(library: Library, text: str | None = None) -> Mapping[Orientation, Box]:
    """The marker's keep-out box at every orientation once its slot holds `text`, measured once per library and text.

    `None` is the plain marker. A text that fits asks for nothing (D95).
    """
    return _measured(_Held(id(library), library), text)
