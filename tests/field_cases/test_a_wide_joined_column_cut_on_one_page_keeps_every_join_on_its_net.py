"""Field case: a push button feeding 39 relay coils whose A1 pins are chained to each other.
The bug (KI-1605): a width cut leaves a parted joint whose pieces share a page with no reference: 4 CONNECTION_NOT_ACCOUNTED.
Fixed by cut_tall: a parted joint whose pieces share a page gets a TAG pair on its net (REFERENCE-PAIR, CUT-WIDE-JOINT)."""

from itertools import pairwise

import fransys as fr
from _model_build_cover import cabinet_document
from fransys import colours

_COILS = 39
_WIRE = (colours.BU, 0.5)


def test_a_wide_joined_column_cut_on_one_page_keeps_every_join_on_its_net() -> None:
    """Every conductor of the chained A1 and A2 pins is accounted for, and no tag stands on a wire of its pin (R6537)."""
    d = fr.design("demo_parts", location="CAB")
    d.project(title="Marker", number="P-1", customer="Example Co", revision=1, author="OJB")
    d.revision(1, date="2026-10-02", text="First issue", created="XX")
    cab = d.location("CAB", "Cabinet")
    with d.group("G", "Group"):
        s1 = d.device("S1", "DEMO-PB-NO")
        relays = [d.device(f"K{n}", "DEMO-RLY-2CO-24") for n in range(1, _COILS + 1)]
    live = d.terminal_strip("X1", "DEMO-TB-2.5", 2, bridged=True, rail=fr.L_PLUS)
    zero = d.terminal_strip("X2", "DEMO-TB-2.5", 1)
    d.dc_supply("S", plus=live[1], minus=zero[1], voltage=24)
    fr.series(live[1].inner, s1.sw.A, wire=_WIRE)
    fr.series(s1.sw.B, relays[0].coil.A2, wire=_WIRE)
    for pin in ("A2", "A1"):
        for a, b in pairwise(getattr(r.coil, pin) for r in relays):
            fr.series(a, b, wire=_WIRE)
    built = fr.build(d, cabinet_document(cab))
    found = [f.code for f in fr.check(built) if f.code in ("CONNECTION_NOT_ACCOUNTED", "WIRE_OVER_REFERENCE")]
    assert not found, f"{len(found)} {sorted(set(found))}"
