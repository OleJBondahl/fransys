"""Field case: a relay holds itself and a second coil through its own contact, fed from a start terminal.
The second coil was put under the contact's turned column, on its head, and the build gave no page (R7546)."""

from typing import NamedTuple

import fransys as fr
from _drawn_facts import symbol_subjects
from _model_build_cover import unit_document
from fransys.colours import BU

from fransys_model.layout import Page, layout_of


class _Io(NamedTuple):
    pass


@fr.unit("demo-hold", revision=1, interface_version=1, date="2026-01-01", text="first", by="AB")
def _hold(u: fr.Design) -> _Io:
    k1, k2 = u.device("K1", "DEMO-RLY-2CO-24"), u.device("K2", "DEMO-RLY-2CO-24")
    x1, x2, x3 = (u.device(name, "DEMO-CONN-4P").x1 for name in ("X1", "X2", "X3"))
    start = u.terminal_strip("X11", "DEMO-TB-2.5-TWIN").run("GO0", bridged=True)
    fr.series(k1.co_2[21], x3[2], wire=(BU, 0.5))
    fr.series(k1.coil.A2, x1[3], wire=(BU, 0.5))
    fr.series(k2.coil.A2, x1[3], wire=(BU, 0.5))
    fr.series(k2.coil.A1, k1.coil.A1, x2[3], start, k1.co_2[24], wire=(BU, 0.5))
    return _Io()


def test_a_holding_relay_with_a_second_coil_draws_both_coils_level_on_one_page() -> None:
    design = fr.design("demo_parts")
    result = fr.build(design, unit_document(design.add(_hold, "U1")))
    assert [f.code for f in fr.check(result) if f.severity is fr.Severity.ERROR] == []
    assert len(layout_of(result.model, Page)) == 1
    coils = [s for s in symbol_subjects(result.model) if s.key == "operating-device"]  # at R0 its `in` is on top
    assert [(s.tag, s.orient, s.slots["marking.in"]) for s in coils] == [("U1-K1", "R0", "A1"), ("U1-K2", "R0", "A1")]
    assert coils[0].y == coils[1].y
