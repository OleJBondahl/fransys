"""A supply unit's pin, with no dc_supply declared, wired to a card's 24 V pin and to push-buttons on the card's inputs.
Bug: a button's column turned under the card also had to stand over the trunk feeding it, so the set was refused (R7531)."""

import fransys as fr
import pytest
from _box_stand_case import WIRE, build, quiet


def _fill(buttons: int, card: str = "DEMO-PLC-DI-4P", feed: str = "star"):
    def fill(d: fr.Design) -> None:
        psu, plc = d.device("T1", "DEMO-PSU-24"), d.device("K1", card)
        plus, minus = getattr(psu.output, "+"), getattr(psu.output, "-")
        fr.series(plus, getattr(plc.power, "24V"), wire=WIRE)
        fr.series(minus, getattr(plc.power, "0V"), wire=WIRE)
        last = plus
        for i in range(1, buttons + 1):
            fr.series(last, (switch := d.device(f"S{i}", "DEMO-PB-NO")).sw.A, wire=WIRE)
            fr.series(switch.sw.B, getattr(plc, f"di_{i}")[i], wire=WIRE)
            last = switch.sw.A if feed == "chain" else plus

    return fill


@pytest.mark.parametrize("buttons", [1, 4])
def test_buttons_fed_from_the_cards_own_supply_pin_draw_every_conductor(buttons: int) -> None:
    quiet(build(_fill(buttons)))


# R7532: nine or more rises ran along the first one's wire and dropped to the trunk again, a loop (CONNECTION_DRAWN_TWICE).
@pytest.mark.parametrize("feed", ["star", "chain"])
@pytest.mark.parametrize("buttons", [9, 16])
def test_nine_and_more_buttons_fed_from_one_supply_pin_draw_each_once(buttons: int, feed: str) -> None:
    result = build(_fill(buttons, "DEMO-PLC-DI-16P", feed))
    assert not [f for f in result.findings if f.severity.name == "ERROR"], result.findings
