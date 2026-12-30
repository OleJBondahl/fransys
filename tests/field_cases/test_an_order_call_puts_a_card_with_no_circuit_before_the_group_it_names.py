"""Field case: chain-wired input cards ordered before a lamp circuit were seated after it, and `fr.layout.order` was not drawn."""

import fransys as fr
from _model_build_cover import cabinet_document
from fransys.colours import BU


def test_the_cards_are_drawn_before_the_ordered_circuit() -> None:
    d = fr.design("demo_parts", location="CAB")
    cab = d.location("CAB", "Cabinet")
    with d.group("GA", "Cards") as cards:
        a1, a2, a3 = (d.device(f"A{k}", "DEMO-PLC-DI-4P") for k in (1, 2, 3))
        fr.series(a1.di_1, a2.di_1, wire=(BU, 0.5))
        fr.series(a2.di_2, a3.di_2, wire=(BU, 0.5))
    with d.group("GB", "Lamps") as lamps:
        x = d.terminal_strip("X1", "DEMO-TB-2.5", 2)
        fr.series(x[1].inner, d.device("H1", "DEMO-LAMP-24").lamp, x[2].inner, wire=(BU, 0.5))
    fr.layout.order(cards, lamps)
    codes = [f.code for f in fr.check(fr.build(d, cabinet_document(cab)))]
    assert "ORDER_NOT_DRAWN" not in codes
