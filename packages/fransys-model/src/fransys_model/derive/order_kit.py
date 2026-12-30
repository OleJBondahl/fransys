"""The orders of the chain and pin readers (KIT-FACTS): ranked picks, rows by field."""

from typing import TYPE_CHECKING
lazy from collections.abc import Iterable, Mapping

from fransys_model.kernel import natural_key
lazy from fransys_model.derive.order import functions_in_order
lazy from fransys_model.kernel import Id, Model, NaturalKey
lazy from fransys_model.vocab.core import Function

if TYPE_CHECKING:
    from _typeshed import SupportsRichComparison


__all__ = [
    "fact_key",
    "pin_items_in_order",
    "source_end",
]


def fact_key(row: tuple[str, str, str]) -> tuple[NaturalKey, str, str, str]:
    """A listing fact's `(subject, field, value)`: its subject in natural order."""
    return natural_key(row[0]), *row


def pin_items_in_order[K: SupportsRichComparison, V](pins: Mapping[K, V]) -> list[tuple[K, V]]:
    """A pin table's items by port handle."""
    return sorted(pins.items())


def source_end(model: Model, ends: Iterable[tuple[Id[Function], int]]) -> tuple[Id[Function], int]:
    """R939.3: the end of a trunk its poles are read at: the function lowest in `functions_in_order`, then end side."""
    rank = {function: place for place, function in enumerate(functions_in_order(model, {function for function, _ in ends}))}
    return min(ends, key=lambda end: (rank[end[0]], end[1]))
