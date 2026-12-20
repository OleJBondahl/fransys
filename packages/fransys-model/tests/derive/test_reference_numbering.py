"""Reference numbering (`derive.drawing_text`): `row_letter`,
`position_text`'s new signature, `_reference_group`'s four shapes, and `reference_number`'s
per-drawing-set count.
"""

from fransys_model.derive import marker_targets as dt

# The same house-conventions sheet as `test_drawing_text.py`: content_width_mm=400,
# content_height_mm=257, module_mm=2.5 -> 1280 grid units wide (8 columns), 822 tall (6 rows).


# --------------------------------------------------------------------------------------
# row_letter
# --------------------------------------------------------------------------------------


# --------------------------------------------------------------------------------------
# row_letter
# --------------------------------------------------------------------------------------


# --------------------------------------------------------------------------------------
# position_text
# --------------------------------------------------------------------------------------


# --------------------------------------------------------------------------------------
# _reference_group: the four persisted shapes, plus the pure-stub exclusion
# --------------------------------------------------------------------------------------


# --------------------------------------------------------------------------------------
# reference_number: reading order and the per-drawing-set restart
# --------------------------------------------------------------------------------------


def test_two_ends_in_one_cell_print_one_line() -> None:
    """The full branch (model-0139) drops a repeated position, as the count branch does."""
    assert dt.target_lines(1, ["1A", "1A"]) == ["#1-1A"]
    assert dt.target_lines(1, ["1A", "1A", "1A"]) == ["#1-1A"]
    assert dt.target_lines(1, ["1A", "2A", "2A"]) == ["#1-1A +1"]
