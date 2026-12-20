"""Stage 5 end to end with bands, mates and trunks: the placed pins, read from the Placements."""

from __future__ import annotations

from typing import TYPE_CHECKING

from options_fixtures import core_options

from . import align_fixtures as fx
from .conftest import MARKERS
from .pipeline_fixtures import placed_of
from .place_fixtures import all_pins

if TYPE_CHECKING:
    from fransys_layout.core import Placements

GRID = core_options(
    marker_boxes=MARKERS,
).wiring_grid


def _origins(pl: Placements) -> dict[str, int]:
    return {p.sym: p.y for page in pl.pages for p in page.placed}


def test_bands_align_through_the_stages() -> None:
    """Rank 1 and rank 2 cells of the two columns stand at one y each."""
    held = placed_of(fx.two_band_columns())
    y = _origins(held)
    assert held.findings == ()
    assert y["a1"] == y["b1"]
    assert y["a2"] == y["b2"]


def test_a_band_against_a_trunk_is_dropped_through_the_stages() -> None:
    held = placed_of(fx.band_against_trunk("X1"))
    y = _origins(held)
    assert [(f.code, f.page) for f in held.findings] == [("ALIGN_DROPPED", 1)]
    assert "band" in held.findings[0].text
    assert y["h"] != y["l2"]
    assert y["u1"] == y["v1"]
    free = _origins(placed_of(fx.band_against_trunk(None)))
    assert free["u1"] != free["v1"]


def test_every_pin_stays_on_the_wiring_grid() -> None:
    for build in (fx.two_band_columns, lambda: fx.band_against_trunk("X1")):
        pins = all_pins(placed_of(build()))
        assert pins
        assert all(y % GRID == 0 for _, y in pins.values())
