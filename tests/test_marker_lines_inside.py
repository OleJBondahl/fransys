"""Every line a reference marker prints lies inside the marker's drawn outline (R7507: the box and the SVG step the same)."""

import re

import pytest
import symdef

from electrical_symbols import LIBRARY, MARKER_TURNED
from fransys_layout.symbols import fitted_marker

FONT_MM = 2.4691  # the 1.8 mm label capital in the library font
CAP = LIBRARY.font.cap_height / LIBRARY.font.units_per_em
DESCENT = LIBRARY.font.descent / LIBRARY.font.units_per_em
ENTRIES = {"one-line": "→ +L1-H1:2 p2:1A", "two-line": "→ +L1-H1:2\np2:1A"}


def _overshoot(key: str, orient: str, entry: str, count: int) -> float:
    """Return how far in mm the worst line's ink leaves the outline of a marker of `count` printed lines."""
    text = "\n".join((ENTRIES[entry].split("\n") * count)[:count])
    symbol = symdef.orient(fitted_marker(LIBRARY.get(key), "ref", text, LIBRARY), symdef.Orientation[orient])
    module, texts = LIBRARY.grid.module_mm, {"ref": text}
    svg = symdef.to_fragment_mm(symbol, module_mm=module, font_family="DejaVu Sans", font_mm=FONT_MM, library=LIBRARY, texts=texts)
    points = [tuple(map(float, p.split(","))) for found in re.findall(r'points="([^"]+)"', svg) for p in found.split()]
    (x0, x1), (y0, y1) = [(min(axis), max(axis)) for axis in zip(*points, strict=True)]
    worst = 0.0
    for tag in re.findall(r"<text [^>]*>", svg):
        a = dict(re.findall(r'([\w-]+)="([^"]*)"', tag))
        x, y, em, width = (float(a[name]) for name in ("x", "y", "font-size", "textLength"))
        near, far = {"start": (0, width), "middle": (-width / 2, width / 2), "end": (-width, 0)}[a["text-anchor"]]
        if "rotate(-90" in a.get("transform", ""):
            left, top, right, bottom = x - CAP * em, y - far, x + DESCENT * em, y - near
        else:
            left, top, right, bottom = x + near, y - CAP * em, x + far, y + DESCENT * em
        worst = max(worst, x0 - left, right - x1, y0 - top, bottom - y1)
    return float(worst)


@pytest.mark.parametrize("entry", ENTRIES)
@pytest.mark.parametrize("orient", ["R0", "R180", "MR0", "MR180"])
@pytest.mark.parametrize("key", ["reference-marker", MARKER_TURNED])
def test_no_line_leaves_the_marker(key: str, orient: str, entry: str) -> None:
    assert [n for n in range(1, 33) if _overshoot(key, orient, entry, n) > 1e-3] == []
