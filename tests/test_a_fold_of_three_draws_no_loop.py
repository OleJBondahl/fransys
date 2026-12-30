"""A fold of three loads draws each of its nets on one row, so a cross-link closes no loop (NET-DRAWS-NO-LOOP)."""

import fransys as fr
from _model_build_cover import _COVER, CABINET_PAGES


def test_three_parallel_loads_beside_a_cross_link_are_drawn_once() -> None:
    d = fr.design("demo_parts", location="CAB")
    cab = d.location("CAB", "Cabinet")
    with d.group("S", "Supply"):
        box = d.device("A1", None, terminals=("P", "M", "Q"), external=True)
    with d.group("G", "Loads"):
        e1, e2, e3, e4 = (d.device(f"E{i}", "DEMO-LAMP-24").lamp for i in (1, 2, 3, 4))
    with d.group("W", "Wiring"):
        for a, b in [
            (e1[1], e3[1]),
            (e1[1], box.Q),
            (e1[1], e2[2]),
            (e2[2], e4[1]),
            (e1[2], e4[2]),
            (e4[2], box.M),
            (box.M, e3[2]),
            (e2[1], box.P),
        ]:
            fr.series(a, b)
    result = fr.build(d, fr.document("cab", cab, pages=CABINET_PAGES, cover=_COVER))
    assert not [f for f in result.findings if f.code == "CONNECTION_DRAWN_TWICE"]
