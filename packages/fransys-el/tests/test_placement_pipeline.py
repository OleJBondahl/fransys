"""End to end: `build` output through the five landed layout stages (P1-6, el-0002).

Two models run: the demo design and a wide terminal strip. Each builds once for the module. The
distribution board of the corpus runs in `internal/tests/test_placement_pipeline_board.py`.
"""

from typing import TYPE_CHECKING

import fransys as fr
import pytest
from _factory import built
from conventions_fixtures import house
from fransys.colours import BU
from fransys_el import build
from placement_fixtures import demo_model, kit_for, placed

from electrical_symbols import LIBRARY

if TYPE_CHECKING:
    from fransys_el.placement_options import Conventions

    from fransys_layout.core import Placements
    from fransys_model.kernel import Model

WIDER = "WIDER_THAN_PAGE"


def strip_design(terminals: int) -> fr.Design:
    """A supply and one strip of `terminals` terminals, each feeding its own relay coil: valid, and wide enough to wrap its fan."""
    d = fr.design("demo_parts")
    g1 = d.device("G1", "DEMO-PSU-24")
    dc = d.dc_supply("24VDC", g1.output)
    x1 = d.terminal_strip("X1", "DEMO-TB-2.5", terminals, bridged=True)
    with d.group("FEED", "Strip feed"):
        fr.series(dc.plus, x1[1].inner, wire=(BU, 0.75))  # one feed on the bridged strip, a relay on each free point (R4289)
        back = dc.minus
        for n in range(1, terminals + 1):
            k = d.device(f"K{n}", "DEMO-RLY-2CO-24")
            fr.series(x1[n].outer, k.coil, back, wire=(BU, 0.75))
            back = k.coil["A2"]  # the return chains coil pin to coil pin: a pin takes 2 conductors (R4280)
    return d


def strip_model(terminals: int) -> Model:
    return built(strip_design(terminals)).model


@pytest.fixture(scope="module")
def demo() -> Placements:
    model = demo_model()
    return placed(model, kit_for(model), house())


@pytest.fixture(scope="module")
def wide() -> Placements:
    model = strip_model(40)
    return placed(model, kit_for(model), house())


def test_a_strip_builds_with_no_short_and_no_error() -> None:
    """R1745, R4163, KI-657: the wide strip is a valid design; its one INFO is the strip's missing part."""
    assert {f.code for f in built(strip_design(3)).findings} == {"ITEM_WITHOUT_PART"}


def test_the_demo_model_places_without_a_wider_than_page_finding(demo: Placements) -> None:
    assert demo.pages
    assert [f for f in demo.findings if f.code == WIDER] == []


def test_the_same_model_gives_the_same_placement_twice(demo: Placements) -> None:
    model = demo_model(fresh=True)
    assert placed(model, kit_for(model), house()) == demo


def strip_members(model: Model, conventions: Conventions) -> frozenset[str]:
    """The symbol ids of the one row group the problem holds: the strip's terminals."""
    prob, _ = build(model, kit_for(model), conventions, LIBRARY)
    groups = {s.row_group for s in prob.symbols if s.row_group}
    assert len(groups) == 1
    return frozenset(s.id for s in prob.symbols if s.row_group)


def test_a_wide_strip_wraps_and_levels_its_row_group_per_page_row(wide: Placements) -> None:
    """layout-0309: the 40-member strip wraps into rows, so no WIDER_THAN_PAGE.

    Its row group levels per page row (row_group_aligns), so the wrap drops nothing.
    """
    members = strip_members(strip_model(40), house())
    assert wide.findings == ()
    assert len({(p.page, pl.y) for p in wide.pages for pl in p.placed if pl.sym in members}) > 1
    assert len(wide.pages[0].rows) > 1
