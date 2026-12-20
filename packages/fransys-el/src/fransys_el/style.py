"""`style(library)`: the pens, dashes, sizes and grid the drawn values use (el-0004, SW5).

Every number is read from its one home (`print_sizes`, the build's `Library`) and
converted to a float only here. Only the label text size is listed: it is the one `svg` draws
with; a larger role joins with the switch that draws it.
"""

from typing import TYPE_CHECKING

from fransys_layout.drawing import Style

if TYPE_CHECKING:
    from electrical_symbols import Library

__all__ = ["style"]


def _dashes(library: Library) -> tuple[tuple[str, tuple[float, ...]], ...]:
    """The library's `[dash]` runs the drawn values name: `long`, the outline's `dash_dot`, the symbol's `dashed`."""
    names = (("long", "long"), ("outline", "dash_dot"), ("symbol", "dashed"))
    return tuple((name, tuple(float(mm) for mm in library.dash[table])) for name, table in names)


def style(library: Library, *, muted: str) -> Style:
    """The `Style` of `library`: its font heights, wires, module and divisions; `muted` is the `[look]` colour of a not-installed thing."""
    font = library.font
    dashes = _dashes(library)
    pens = {weight.name: float(mm) for weight, mm in library.lines.items()}
    return Style(
        label_height_mm=float(font.heights["smallest"]),
        label_family=font.family,
        dashes=dashes,
        line_thin_mm=pens["NORMAL"],
        line_thick_mm=pens["THICK"],
        line_rule_mm=pens["RULE"],
        muted_colour=muted,
        module_mm=float(library.grid.module_mm),
        wiring_grid=int(library.grid.wire_pitch),
        g_per_module=library.grid.divisions_per_module,
    )
