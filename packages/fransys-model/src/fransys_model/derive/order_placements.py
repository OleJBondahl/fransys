"""Where each function is placed: its Membership rows in reader order (model-0423), and the placements a terminal's tag names."""

from collections import defaultdict
lazy from collections.abc import Mapping

from fransys_model.derive.order import placement_key
from fransys_model.kernel import DIGEST_CACHE_SIZE, Id, Model, digest_cached
from fransys_model.layout import FrameCell, Membership, Page, Shown, layout_of
from fransys_model.vocab.tables import terminals
lazy from fransys_model.vocab.core import Function, Terminal

from .facts.roles import function_role
from .far_pins import far_pins
from .function_scopes import function_scopes
from .placement_reads import function_ports
from .stands import drawn_stands, rail_drawn_by
lazy from .document_sets import ScopeKey

__all__ = ["function_placements", "stand_pins", "where_targets"]


@digest_cached(DIGEST_CACHE_SIZE)
def function_placements(model: Model) -> Mapping[Id[Function], tuple[tuple[Id[Page], FrameCell], ...]]:
    """Each function's placements, one (page, cell) per Membership function row, ordered by `placement_key`.

    The one source of a function's other placements: a reader drops its own page and iterates the rest as given.
    """
    found: dict[Id[Function], list[tuple[Id[Page], FrameCell]]] = defaultdict(list)
    for row in layout_of(model, Membership).values():
        if row.function is not None and row.page is not None:
            found[row.function].append((row.page, row.cell))
    return frozendict({f: tuple(sorted(rows, key=lambda r: placement_key(model, *r))) for f, rows in found.items()})


@digest_cached(DIGEST_CACHE_SIZE)
def _port_placements(model: Model) -> Mapping[Id[Terminal], tuple[tuple[int, tuple[Id[Page], FrameCell]], ...]]:
    """Each drawn port's (rank, (page, cell)) rows."""
    found: dict[Id[Terminal], list[tuple[int, tuple[Id[Page], FrameCell]]]] = defaultdict(list)
    for row in layout_of(model, Membership).values():
        if row.port is not None and row.page is not None and row.shown is Shown.DRAWN:
            found[row.port].append((row.rank, (row.page, row.cell)))
    return frozendict({p: tuple(rows) for p, rows in found.items()})


def symbol_placements(model: Model, function: Id[Function], ports: tuple[Id[Terminal], ...]) -> tuple[tuple[Id[Page], FrameCell], ...]:
    """The placements of one symbol of `function`: a terminal's are its function's; a pin cell's are one per page, its first-read pin's."""
    if function_role(model, function).terminal:
        return function_placements(model).get(function, ())
    held: dict[Id[Page], tuple[tuple[int, tuple[int, int, int, str]], tuple[Id[Page], FrameCell]]] = {}
    for rank, at in (row for p in ports for row in _port_placements(model).get(p, ())):
        key = rank, placement_key(model, *at)  # equal ranks read in placement order, never in table order
        if at[0] not in held or key < held[at[0]][0]:
            held[at[0]] = key, at
    return tuple(sorted((at for _, at in held.values()), key=lambda r: placement_key(model, *r)))


def stand_pins(model: Model, function: Id[Function]) -> tuple[Id[Terminal], ...]:
    """The stand pins a rail terminal drawn as a replica reaches by its own conductors: the power symbols it stands for (R2993)."""
    ports = function_ports(model, function)
    if not rail_drawn_by(model).keys() & set(ports):
        return ()
    stood = drawn_stands(model)
    return tuple(far for _, far in far_pins(model, ports) if far in stood)


def where_targets(model: Model, function: Id[Function]) -> tuple[tuple[Id[Function], ScopeKey], ...]:
    """The placements a terminal's tags name, as (function, scope): its own in each scope, then each stand pin's function in each.

    A function is placed once per scope, so a tag names every target but its own:
    the placer reserves that many lines and the drawing prints them.
    """
    named = (function, *(terminals(model)[pin].function for pin in stand_pins(model, function)))
    return tuple(dict.fromkeys((f, scope) for f in named for scope in function_scopes(model, f)))
