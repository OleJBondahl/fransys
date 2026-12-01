"""`derive.pole_prefix`: the one printed prefix of each pole of a repeated symbol."""

import pytest

from fransys_model.derive.drawing_text import pole_prefix


@pytest.mark.parametrize(("index", "count", "want"), [(0, 1, ""), (0, 0, ""), (0, 2, "1."), (1, 3, "2.")])
def test_pole_prefix(index: int, count: int, want: str) -> None:
    """One pole or none prints bare; poles of several are numbered from one."""
    assert pole_prefix(index, count) == want
