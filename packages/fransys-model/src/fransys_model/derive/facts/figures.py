"""Read the elecdef figures of a rating, an operating envelope and a block (R783).

The one place that turns a `Range` or `Quantity` into the `Decimal` a check compares: elecdef
decides units and conditions, this decides which end of a figure a check reads.
"""

lazy from decimal import Decimal

from fransys_model.elecdef import Block, CircuitBreaker, Current, Fuse, Quantity, Range, Unit, Utilisation


def value(item: Range, unit: Unit) -> Decimal | None:
    """The value, in `unit`, of a figure: its nom, else max, else typ; `None` for a min-only one."""
    end = item.nom or item.max or item.typ
    return None if end is None else end.to(unit).value


def figure(ranges: tuple[Range, ...], current: Current | None, unit: Unit, utilisation: Utilisation | None = None) -> Decimal | None:
    """The value, in `unit`, of the first figure stated at `current` and exactly `utilisation` (see `value`).

    No utilisation reads the figure with none; a category reads only its own figure.
    """
    return next((value(i, unit) for i in ranges if i.at.get(Current) is current and i.at.get(Utilisation) is utilisation), None)


def condition(item: Range, unit: Unit) -> Decimal | None:
    """The condition of `item.at` of `unit`'s kind, in `unit`; `None` when it has none."""
    found = item.at.get(unit.kind)
    return found.to(unit).value if isinstance(found, Quantity) else None


def breaking(block: Block | None) -> tuple[Range, ...]:
    """Every breaking figure of a block: a fuse's `breaking_capacity`, a breaker's `icn`, `icu`, `ics`."""
    if isinstance(block, Fuse):
        return block.breaking_capacity
    if isinstance(block, CircuitBreaker):
        return tuple(item for item in (block.icn, block.icu, block.ics) if item is not None)
    return ()
