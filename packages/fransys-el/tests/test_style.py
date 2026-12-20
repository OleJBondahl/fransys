"""`STYLE` holds every constant render reads from the model and the symbols today (el-0004)."""

from fransys_el import style
from symdef import Weight

from electrical_symbols import G_PER_MODULE, LIBRARY, WIRING_GRID

STYLE = style(LIBRARY, muted="grey")


def _dash(name: str) -> tuple[float, ...]:
    return dict(STYLE.dashes)[name]


def test_the_pens_and_dashes_equal_the_library_tables():
    assert (STYLE.line_thin_mm, STYLE.line_thick_mm, STYLE.line_rule_mm) == (0.25, 0.5, 0.18)
    assert (LIBRARY.lines[Weight.NORMAL], LIBRARY.lines[Weight.THICK], LIBRARY.lines[Weight.RULE]) == (0.25, 0.5, 0.18)
    assert _dash("long") == (4.0, 1.0)
    assert _dash("outline") == (4.0, 1.0, 0.25, 1.0)
    assert _dash("symbol") == (1.25, 0.625)


def test_the_grid_and_the_font_equal_their_homes():
    assert STYLE.wiring_grid == WIRING_GRID
    assert STYLE.g_per_module == G_PER_MODULE
    assert STYLE.module_mm == 2.5
    assert LIBRARY.font is not None
    assert (STYLE.label_height_mm, STYLE.label_family) == (
        float(LIBRARY.font.heights["smallest"]),
        LIBRARY.font.family,
    )
