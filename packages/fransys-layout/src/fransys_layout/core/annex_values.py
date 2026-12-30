"""The annex values: a box with its candidate spots, and the box once placed (R345, R353).

They live apart from `annex` so `values` can name `Annex` without an import cycle.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Literal

if TYPE_CHECKING:
    from collections.abc import Mapping

    from .values import Box, Orientation, PinRef, Size

__all__ = ("Annex", "AnnexBox", "CableCore", "Spot")


@dataclass(frozen=True, slots=True)
class Spot:
    """A place for an annex: the box's top-left offset (dx, dy) from a corner of the owner's body.

    `corner` is the body corner the offsets count from (R353). A stack grows by the box heights
    before it: `down` adds them to y, `up` takes them off. `clear` is the distance the box keeps
    beside the wire of the pins on the body edge it stands on; 0 keeps none. `turned` is a box that reads bottom-up: it takes `Annex.turned`'s size.
    """

    name: str
    corner: Literal["TL", "TR", "BL", "BR"]
    dx: int
    dy: int
    grow: Literal["down", "up"]
    clear: int = 0
    turned: bool = False
    column: bool = False  # a turned rung in the body's own column


@dataclass(frozen=True, slots=True)
class Annex:
    """A box of `size` that stands at one of `spots` of its owner, by the owner's turn; a turned spot takes the measured `turned` size."""

    owner: str
    size: Size
    stack: str | None
    spots: Mapping[Orientation, tuple[Spot, ...]]
    turned: Size | None = None
    alone: Annex | None = None
    """The annex of a terminal that stands alone in its run: its full-form tag, sized for it (STRIP-TAG-ONCE); None for any other owner."""
    lined: Annex | None = None
    """The annex of a symbol drawn more than once, sized with one where-line under its tag (R6844); None where no symbol repeats."""


@dataclass(frozen=True, slots=True)
class AnnexBox:
    """An annex placed: its owner, page, absolute box, the spot it stands at and whether the box is turned."""

    owner: str
    page: int
    box: Box
    spot: str
    turned: bool = False


@dataclass(frozen=True, slots=True)
class CableCore:
    """A cable core between two drawn pins: the cable's id, each pin's device as a key, and the name's size per drawing set."""

    cable: str
    a: PinRef
    b: PinRef
    a_device: str
    b_device: str
    sizes: Mapping[str, Size]
