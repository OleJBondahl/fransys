"""`Facts` (facts 6, 11, 12, 13): keep-whole sets, units with their boundary, mates, far ends."""

from dataclasses import replace
from typing import TYPE_CHECKING

from fransys_layout.core import Facts, Parallel, Series, Unit
from fransys_model.derive import (
    SeriesRow,
    drawn_groups,
    far_pins,
    function_ports,
    item_functions,
    item_of_port,
    keep_whole_sets,
    mate_pairs,
    only_connectors,
    port_joins,
    series_parallel,
    touching_pairs,
    unit_boundary_pins,
    unit_chain,
    unit_ids,
)
from fransys_model.kernel import natural_key, render_id
from fransys_model.layout import Side

from .kit_keys import function_of
from .placement_chains import anchored
from .placement_env import drawn_pins, pin_ref
from .placement_series import non_series_parallel_of
from .placement_sides import hung_on
from .placement_skips import FUNCTION_WITHOUT_SYMBOL, Skipped, in_order, unwired_reason, wired_elsewhere
from .symbol_kit import drawn_functions

if TYPE_CHECKING:
    from collections.abc import Iterable, Sequence

    from fransys_layout.core import PinRef, SeriesPart, Sym
    from fransys_model.derive import SeriesRowPart
    from fransys_model.kernel import Id
    from fransys_model.vocab import Function, Terminal

    from .placement_env import Env

_WHOLE_SET = 2  # one symbol is nothing to keep whole

__all__ = ["facts_of"]


def _sorted_sets(found: Iterable[frozenset[str]]) -> tuple[frozenset[str], ...]:
    """The sets with two symbols or more, once each, in natural order."""
    kept = {s for s in found if len(s) >= _WHOLE_SET}
    return tuple(sorted(kept, key=lambda s: sorted(natural_key(i) for i in s)))


def _drawn_by(env: Env) -> dict[Id[Function], set[str]]:
    """Each drawn function with its symbols: a connector's are its pins' (el-0014, el-0053)."""
    found: dict[Id[Function], set[str]] = {}
    for key, symbol in env.owner.items():
        found.setdefault(function_of(env.model, key), set()).add(symbol)
    return found


def _why(env: Env, function: Id[Function]) -> str:
    """Unwired when no pin of the function is drawn (R364), a spare when declared `unused=` (R1528), else it has no symbol (el-0053)."""
    own = function_ports(env.model, function)
    if not (own and set(own) <= env.undrawn):
        return FUNCTION_WITHOUT_SYMBOL
    return unwired_reason(env.model, function, kept_sibling=False)


def _function_sets(env: Env) -> list[frozenset[Id[Function]]]:
    """Each `keep_whole_sets` set as functions: item sets expanded to the items' functions."""
    sets = keep_whole_sets(env.model)
    of_item = item_functions(env.model)
    return [frozenset(f for i in s for f in of_item.get(i, ())) for s in (*sets.item_boxes, *sets.line_units)]


def keep_whole(env: Env) -> tuple[tuple[frozenset[str], ...], tuple[Skipped, ...]]:
    """Fact 11: each set as symbol ids (under two symbols is dropped), and the functions lost."""
    sets = _function_sets(env)
    drawn_by = _drawn_by(env)
    attempted = set(drawn_functions(env.model))  # inside a black-box board nothing is attempted
    missing = ((f, _why(env, f)) for s in sets for f in s if f in attempted and f not in drawn_by and f not in env.spare)
    lost = {Skipped("function", render_id(f), why) for f, why in missing if why == FUNCTION_WITHOUT_SYMBOL or not wired_elsewhere(env.model, f)}
    return _sorted_sets([frozenset(s for f in one for s in drawn_by.get(f, ())) for one in sets]), in_order(lost)


def units_of(env: Env) -> tuple[Unit, ...]:
    """Fact 12: each unit with its parent and its boundary pins, in natural order of id."""
    attempted = set(drawn_functions(env.model))  # a black-box board's inner function has no pin to draw
    return tuple(
        Unit(
            u.value,
            next((p.value for p in unit_chain(env.model, u)[1:2]), None),  # the parent id text, `None` at the top
            drawn_pins(env, [p for p in unit_boundary_pins(env.model, u) if function_of(env.model, p) in attempted]),
        )
        for u in unit_ids(env.model)
    )


def far_ends_of(env: Env, syms: Sequence[Sym]) -> tuple[tuple[PinRef, PinRef], ...]:
    """Fact 13: each drawn pin with the drawn pin the far end of its conductor lands on, and its join (R6875).

    Page-free: `derive.far_pins` gives the ports, once for each pair; a port with no pick, an
    undrawn connector pin, or a pin whose symbol is not placed (`syms`) is left out (R1544).
    """
    held = {frozenset((x, y)) for group in drawn_groups(env.model) for x in group for y in group}
    joins = (pair for a, b in port_joins(env.model) if frozenset((a, b)) in held for pair in ((a, b), (b, a)))
    pairs = (*far_pins(env.model, env.pins), *(p for p in joins if all(e in env.pins for e in p) and env.pins[p[0]].sym != env.pins[p[1]].sym))
    placed = {s.id for s in syms}
    drawn = ((a, b) for a, b in pairs if a in env.pins and b in env.pins)
    kept = ((env.pins[a], env.pins[b]) for a, b in drawn if not env.undrawn.intersection((a, b)))
    return tuple(dict.fromkeys((a, b) for a, b in kept if a.sym in placed and b.sym in placed))


def hangs_of(env: Env, syms: Sequence[Sym]) -> tuple[tuple[str, str], ...]:
    """Fact 15: each drawn box symbol with the box symbol it hangs on (`hung_on`)."""
    boxed = {s.id for s in syms if s.box is not None}
    found = ((env.ids[key], hung_on(env.model, env.kit, pick)) for key, pick in env.kit.items() if env.ids[key] in boxed)
    return tuple((box, env.ids[host]) for box, host in found if host is not None and env.ids[host] in boxed)


def groups_of(env: Env) -> tuple[tuple[PinRef, ...], ...]:
    """Fact 14: each group the model joins (`derive.drawn_groups`) as its drawn pins, two or more, once each."""
    found = (tuple(dict.fromkeys(env.pins[p] for p in group if p in env.pins and p not in env.undrawn)) for group in drawn_groups(env.model))
    return tuple(dict.fromkeys(g for g in found if len(g) >= _WHOLE_SET))


def _ends(env: Env, syms: Sequence[Sym]) -> dict[Id[Terminal], tuple[str, Side]]:
    """Each drawn port of `syms`: its symbol id and the side its pin leaves by at R0."""
    side = {(s.id, p.id): p.side for s in syms for p in s.pins}
    drawn = {s.id for s in syms}
    return {port: (ref.sym, Side(side[ref.sym, ref.pin].lower())) for port, ref in env.pins.items() if port not in env.undrawn and ref.sym in drawn}


def _part(part: SeriesRowPart) -> SeriesPart:
    if isinstance(part, str):
        return part
    parts = tuple(_part(p) for p in part.parts)
    return Series(parts) if isinstance(part, SeriesRow) else Parallel(parts)


def mated_refs(env: Env) -> tuple[tuple[PinRef, PinRef], ...]:
    """The two pins of each mate both of whose ends a symbol draws."""
    return tuple((pin_ref(env, a), pin_ref(env, b)) for _, a, b in mate_pairs(env.model) if not env.undrawn.intersection((a, b)))


def facts_of(env: Env, syms: Sequence[Sym]) -> tuple[Facts, tuple[Skipped, ...]]:
    """The `Facts`, and the functions the keep-whole sets lost for want of a symbol."""
    sets, skipped = keep_whole(env)
    ends = _ends(env, syms)
    found = series_parallel(env.model, ends)
    plugs = frozenset(leaf for port, (leaf, _) in ends.items() if only_connectors(env.model, item_of_port(env.model, port)))
    far_ends = far_ends_of(env, syms)
    series = (*(Series(tuple(_part(p) for p in row.parts)) for row in found.regions), *anchored(env, syms, far_ends))
    hangs = hangs_of(env, syms)
    facts = Facts(sets, units_of(env), series=series, far_ends=far_ends, groups=groups_of(env), hangs=hangs, mates=mated_refs(env), connectors=plugs)
    drawn = (pair for pair in touching_pairs(env.model) if not env.undrawn.intersection(pair))
    facts = replace(facts, touching=tuple((pin_ref(env, inner), pin_ref(env, outer)) for outer, inner in drawn))
    return facts, (*skipped, *non_series_parallel_of(env, found))
