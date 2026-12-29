"""The equivalence helper: two scripts, one model digest, and the first differing records."""

from collections.abc import Callable
from decimal import Decimal
from itertools import islice

import pytest

from fransys_model.derive import derive_parallel_loops, resolve_wire_rows, wire_marking
from fransys_model.kernel import Draft, Model, Origin, Record, evolve, freeze, make_id, merge
from fransys_model.layout import WiringForm
from fransys_model.vocab.facets.wire import WireFacet
from fransys_model.vocab.facets.wire_row_hint import WiringTable
from fransys_model.vocab.tables import facets_of, table_of

Script = Callable[[Draft], Draft]
_SHOWN = 8


def _by_key(draft: Draft) -> dict[tuple[str, tuple[str, ...]], Record]:
    return {(type(r).__name__, r.key): r for r in draft.records()}


def first_differences(a: Draft, b: Draft) -> list[str]:
    """Up to a few lines naming records only in `a`, only in `b`, or changed between them."""
    ra, rb = _by_key(a), _by_key(b)
    lines = [f"only in A: {k[0]} {'/'.join(k[1])}" for k in ra if k not in rb]
    lines += [f"only in B: {k[0]} {'/'.join(k[1])}" for k in rb if k not in ra]
    lines += [f"changed: {k[0]} {'/'.join(k[1])}\n  A {ra[k]!r}\n  B {rb[k]!r}" for k in ra if k in rb and ra[k] != rb[k]]
    return list(islice(lines, _SHOWN))


def _frozen(library: Draft, draft: Draft) -> Model:
    form = WiringForm(id=make_id(WiringForm, ("wiring",)), key=("wiring",), control_size_mm2=Decimal("0.5"))
    model = evolve(freeze(merge(library, draft)), put=(form,), origin=Origin(file=__file__, line=0, note="the control size"))
    return resolve_wire_rows(derive_parallel_loops(model)[0])[0]


def _tables(model: Model) -> dict[str, object]:
    """The frozen model's tables but what only the surface writes: its `WiringTable` (R5676) and its parallel loops (R4297)."""
    return {kind: table for kind, table in model.tables.items() if kind not in ("wiring_table", "parallel_loop")}


def _markings(model: Model, *, differing: bool) -> dict[object, tuple[str | None, ...]]:
    """What each wire prints, which the left-out wiring table decides; "differing" only when both models have a table (R5739)."""
    modes = ("all", "differing") if differing else ("all",)
    return {wire: tuple(wire_marking(model, wire, mode) for mode in modes) for wire in (f.subject for f in facets_of(model, WireFacet).values())}


def assert_same_model(library: Draft, first: Script, *others: Script) -> None:
    """Build each script over `library`, freeze, and assert one model."""
    base = first(library)
    model = _frozen(library, base)
    tables = _tables(model)
    for number, script in enumerate(others, start=2):
        draft = script(library)
        other = _frozen(library, draft)
        both = bool(table_of(model, WiringTable)) and bool(table_of(other, WiringTable))
        if _tables(other) != tables or _markings(other, differing=both) != _markings(model, differing=both):
            shown = "\n".join(first_differences(base, draft))
            pytest.fail(f"script {number} builds another model than script 1:\n{shown}")
