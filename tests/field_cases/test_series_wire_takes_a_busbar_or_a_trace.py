"""Field case: a series joins by a busbar or a trace, and a link never bypasses a fuse.
The bug: a bolted path or board copper had only `d.detail.busbar(a, b)`, one call per pair, off every series.
Fixed by SERIES-CONDUCTOR (R3827, R3837): `d.series(..., wire=fr.BUSBAR)` and `fr.TRACE` (ConductorKind.TRACE)."""

from typing import Any

import fransys as fr
import pytest
from _expected_codes import expect_codes
from fransys.colours import BK

from fransys_model.derive import net_of
from fransys_model.vocab import ConductorKind
from fransys_model.vocab.tables import conductors


def _branch(kind: ConductorKind) -> tuple[fr.BuildResult, Any]:
    """A string source, a 160 A fuse and a 150 A contactor, every hop one link, then a terminal; the return is a wire."""
    d = fr.design("demo_parts")
    g1 = d.device("G1", "DEMO-STRING-864V")
    f1 = d.device("F1", "DEMO-FUSE-DC-160")
    k1 = d.device("K1", "DEMO-CONTACTOR-DC")
    x1 = d.terminal_strip("X1", "DEMO-TB-2.5", 2, external=True)
    dc = d.dc_supply("HV", g1.string)
    d.series(dc.plus, f1, k1, x1, wire=kind)
    d.series(dc.minus, x1, wire=(BK, 1.5))
    result = fr.build(d)
    expect_codes(result, "RATING_CURRENT_BELOW_BRANCH")  # the 160 A fuse bounds the 150 A pole through the links
    return result, f1.element


@pytest.mark.parametrize("kind", [fr.BUSBAR, fr.TRACE])
def test_a_series_of_links_makes_no_wire_and_the_branch_current_still_bounds_the_pole(kind: ConductorKind) -> None:
    result, _ = _branch(kind)
    kinds = [c.kind for c in conductors(result.model).values()]
    assert kinds.count(kind) == 3  # dc.plus to X1 is three hops, one link each
    assert set(kinds) == {ConductorKind.WIRE, kind}  # the return is the only wire; a trace series writes no busbar
    codes = [f.code for f in fr.check(result)]
    assert "CONNECTION_NOT_DRAWN" not in codes
    assert codes.count("RATING_CURRENT_BELOW_BRANCH") == 1
    bounds = {b for c in fr.derive.current_chains(result.model) for p in c.positions for b in p.bounds}
    assert {(b.value, b.role.value) for b in bounds} == {(160, "protection")}


def test_a_link_closes_its_pin_net_and_never_the_fuse() -> None:
    result, fuse = _branch(fr.TRACE)
    assert net_of(result.model, fuse["1"].id) != net_of(result.model, fuse["2"].id)
