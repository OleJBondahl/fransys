"""A unit's interface strip seen from a container: `fr.series` reaches it.

The one place that decides it (decision author-0023); the series and the wire both call it.
"""

from itertools import islice
from typing import TYPE_CHECKING, cast
lazy from collections import Counter
lazy from collections.abc import Iterator

from fransys_author._draft_view import DraftView
from fransys_author.errors import AuthorError
from fransys_model.derive import unused_functions, wired_inside_outside
from fransys_model.vocab import Conductor

if TYPE_CHECKING:
    from fransys_author.design import Scope
    from fransys_author.handles import TerminalBlock
    from fransys_author.surface._ledger import Ledger
    from fransys_author.surface._strip import TerminalStrip
    from fransys_model.kernel import Id, Record
    from fransys_model.vocab import Function, Terminal


def is_unit_strip(strip: TerminalStrip | TerminalBlock, design: Ledger | None) -> bool:
    """True when `strip` (or one of its terminals) was made inside a unit, not `design`'s own."""
    return design is not None and strip._scope is not None and strip._scope is not design._engine


def _unit_name(strip: TerminalStrip) -> str:
    return "/".join(cast("Scope", strip._scope)._prefix)


def _boundary_reading(design: Ledger) -> tuple[Counter[Id[Terminal]], Counter[Id[Terminal]], set[Id[Function]]]:
    """Conductors at each port from inside the unit and from outside it, and the functions declared unused.

    Kept per design (R7482): a draft only adds, and no record the count reads ever changes.
    """
    draft = design._engine._design._draft
    inside, outside, tables = design._counted
    # `origins()` keeps the order of adding, so the records past those held are the new ones
    added = [cast("Record", draft.record_of(i)) for i in islice(draft.origins(), sum(map(len, tables.values())), None)]
    for record in added:
        tables.setdefault(record.id.kind, {})[record.id] = record
    if new := {r.id: r for r in added if isinstance(r, Conductor)}:
        view = DraftView(tables | {next(iter(new.values())).id.kind: new})  # every record, but only the new conductors
        for kept, more in zip((inside, outside), wired_inside_outside(view), strict=True):
            kept.update(more)
    return inside, outside, set(unused_functions(DraftView(tables)))


def free_sides(strip: TerminalStrip, design: Ledger | None, sides: tuple[str, ...]) -> Iterator[tuple[int, tuple[str, ...]]]:
    """Each terminal the fill took, with its sides that have a unit left: used is the larger of what the fill took and what is wired there."""
    wired = _boundary_reading(design)[:2] if design is not None else ()  # a cable made by hand has no design
    for n, filled in strip._fills.items():
        t = strip._made[n]
        yield n, tuple(s for s in sides if max(filled[s], sum(at[getattr(t, s).id] for at in wired)) < t._units[s])


def _places(strip: TerminalStrip, n: int, terminal: TerminalBlock, inside: Counter[Id[Terminal]], outside: Counter[Id[Terminal]]) -> int:
    """How many more conductors a container may land on `terminal`, number `n` of `strip`."""
    port = terminal.outer.id
    units = terminal._units["outer"] if strip._ties_terminals else 1
    free = units - inside[port] if units > 1 else 1  # one unit keeps the conductor the container carries on from
    return max(free - max(strip._outside[n], outside[port]), 0)


def _reach(strip: TerminalStrip, design: Ledger, count: int) -> tuple[TerminalBlock, ...]:
    """The next `count` boundary terminals of `strip` for a container (author-0040).

    In order, a terminal wired inside and free outside, never one declared unused; `_outside` holds
    the numbers taken but not yet wired. A bridged run lists a terminal once per free clamping unit.
    """
    inside, outside, unused = _boundary_reading(design)
    open_ = [
        (n, terminal)
        for n, terminal in sorted(strip._made.items())
        if not terminal._fixed and terminal.function.id not in unused
        for _ in range(_places(strip, n, terminal, inside, outside))
    ]
    wired = [n for n, t in open_ if t.inner.id in inside or t.outer.id in inside]
    free = wired + [n for n, _ in open_ if n not in wired]
    if len(free) < count:
        unit = _unit_name(strip)
        msg = f"{strip._tag} of unit {unit} has {len(free)} free boundary terminals, {count} needed: a container never adds a terminal to a unit"
        raise AuthorError(msg)
    numbers = free[:count]
    strip._outside.update(numbers)
    return tuple(strip._made[n] for n in numbers)


def take(strip: TerminalStrip, design: Ledger | None, count: int) -> tuple[TerminalBlock, ...]:
    """The next `count` terminals a series or a wire takes from `strip` as seen from `design`."""
    if design is not None and is_unit_strip(strip, design):
        return _reach(strip, design, count)
    return strip._take(design, count)


def take_pe(strip: TerminalStrip, design: Ledger | None) -> TerminalBlock:
    """The PE terminal a PE conductor takes from `strip`: the unit's PE run, else a new one."""
    if design is None or not is_unit_strip(strip, design):
        return strip._take_pe()
    run = strip._pe_run
    if run is None:
        unit = _unit_name(strip)
        msg = f"{strip._tag} of unit {unit} has no PE run: the unit makes one with run('PE', n)"
        raise AuthorError(msg)
    return _reach(run, design, 1)[0]
