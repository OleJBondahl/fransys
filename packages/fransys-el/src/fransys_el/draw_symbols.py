"""The symbols of a core layout as `Drawing` values.

Each builder returns `(page id, symbol)` pairs in the order the layout places them. The ids are
the ones the retired symbol records had (`drawn_ids`), so the order of a page is unchanged.
"""

from typing import TYPE_CHECKING

from fransys_layout.drawing import DrawnSymbol

from .drawn_identity import net_identity, outline_of
from .drawn_ids import core_symbol_id, symbol_id
from .drawn_netlist import DOT
from .placement_kit import refuse
from .placement_nets import net_ports
from .write_drawn import _leads, _offsets, _sides

if TYPE_CHECKING:
    from collections.abc import Iterator, Mapping

    from electrical_symbols import Library
    from fransys_layout.core import CoreLayout, PlacementProblem
    from fransys_model.kernel import Id, Model
    from fransys_model.layout import Page

__all__ = ["junction_dots", "placed_symbols"]

_KEY = ("layout", "core")


def placed_symbols(
    layout: CoreLayout,
    problem: PlacementProblem,
    pages: Mapping[int, Page],
    shown: Mapping[str, tuple[str, tuple[tuple[str, ...], ...], int, tuple[str, ...], bool]],
    faces: Mapping[str, tuple[Mapping[str, str], str, tuple[tuple[str, str], ...], str]],
) -> Iterator[tuple[Id[Page], DrawnSymbol]]:
    """One symbol per placed symbol: its key, texts, poles (`shown`), box, pins and face (slots, class, data, title)."""
    syms = {s.id: s for s in problem.symbols}
    wired = {at for at, _ in layout.wired}
    for page in layout.placement.pages:
        here = {pin for number, pin in wired if number == page.page}
        for p in page.placed:
            if p.sym not in shown:
                refuse(
                    f"symbol {p.sym}",
                    "the kit has no pick for its function: pass the build's kit",
                    p.sym,
                )
            key, texts, poles, ports, turn = shown[p.sym]
            slots, kind, data, title = faces[p.sym]
            yield (
                pages[p.page].id,
                DrawnSymbol(
                    id=core_symbol_id(p.sym),
                    key=key,
                    x=p.x,
                    y=p.y,
                    orient=p.orient,
                    slots=tuple(slots.items()),
                    offsets=tuple(_offsets(p, syms[p.sym]).items()),
                    sides=tuple(_sides(syms[p.sym]).items()),
                    turn=turn,
                    leads=_leads(syms[p.sym], here),
                    poles=poles,
                    texts=texts,
                    outline=p.body,
                    ports=ports,
                    kind=kind,
                    data=data,
                    title=title,
                ),
            )


def junction_dots(model: Model, layout: CoreLayout, pages: Mapping[int, Page], library: Library) -> Iterator[tuple[Id[Page], DrawnSymbol]]:
    """One `junction-dot` per junction point `PageRoutes.dots` holds (layout-0335, 0395).

    Its id names no document number, so a unit's page draws in one order alone and in a parent.
    """
    for j in (d for page in layout.routes.pages for d in page.dots):
        key = (*_KEY, "drawn_junction", j.net, str(j.page), str(j.x), str(j.y))
        box = outline_of(DOT, "R0", j.x, j.y, library)
        data = net_identity(model, net_ports(model)[j.net]).data
        yield pages[j.page].id, DrawnSymbol(id=symbol_id(*key), key=DOT, x=j.x, y=j.y, orient="R0", outline=box, kind="junction", data=data)
