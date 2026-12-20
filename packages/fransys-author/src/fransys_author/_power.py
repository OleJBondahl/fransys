"""Which series are power paths, computed once over the final design (S3, designer R4593)."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Sequence

    from fransys_model.kernel import Id
    from fransys_model.vocab import Terminal

type PortId = Id[Terminal]


@dataclass(frozen=True, slots=True)
class SeriesPower:
    """What a series says of power: on a whole supply, the ports it starts on, the ports it reaches."""

    whole_supply: bool
    start: frozenset[PortId]
    reached: frozenset[PortId]


def closed(powered: set[PortId], bridged: Sequence[frozenset[PortId]]) -> set[PortId]:
    """`powered` and every port of a bridge that holds one: a port bridged to a powered port is powered."""
    result = set(powered)
    grown = True
    while grown:
        grown = False
        for group in bridged:
            if group & result and not group <= result:
                result |= group
                grown = True
    return result


def power_paths(series: Sequence[SeriesPower], bridged: Sequence[frozenset[PortId]]) -> frozenset[SeriesPower]:
    """The series that are power paths: on a whole supply, or starting on a port a power path reached."""
    powered: set[PortId] = set()
    found: set[SeriesPower] = set()
    grown = True
    while grown:
        grown = False
        live = closed(powered, bridged)
        for one in series:
            if one not in found and (one.whole_supply or one.start & live):
                found.add(one)
                powered |= one.reached
                grown = True
    return frozenset(found)
