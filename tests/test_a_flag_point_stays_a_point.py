"""A turned reference flag keeps its point on its own pin, however many lines it carries."""

import pytest

from electrical_symbols import LIBRARY, MARKER_TURNED
from fransys_layout.symbols.markers import fitted_marker


@pytest.mark.parametrize("lines", [1, 2, 3, 6])
def test_the_points_on_the_port_row_stay_at_the_port(lines: int) -> None:
    flag = fitted_marker(LIBRARY.get(MARKER_TURNED), "ref", "\n".join(["+C2-XA:1"] * lines), LIBRARY)
    points = [p for element in flag.elements for p in getattr(element, "points", ())]
    assert max((abs(p.x) for p in points if p.y == 0), default=1.0) <= 0.125  # no point on the row fails too
