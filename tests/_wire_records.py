"""The wire records of a design, shared by the fransys and fransys_author tests (it imports only the model)."""

from typing import Any

from fransys_model.derive import derive_parallel_loops
from fransys_model.kernel import Draft, freeze, merge
from fransys_model.vocab import Conductor, WireFacet


def wire_records(d: Any) -> list[Any]:
    """Every wire record of the design, in the order it was written."""
    return [r for r in d.draft().records() if isinstance(r, Conductor | WireFacet)]


def built_wires(library: Draft, d: Any) -> set[Any]:
    """Every wire record of the design once its parallel loops are written."""
    model = derive_parallel_loops(freeze(merge(library, d.draft())))[0]
    return {r for kind in ("conductor", "facet.wire") for r in model.tables.get(kind, {}).values()}
