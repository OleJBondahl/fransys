"""Field case: the calls that set a channel's CDP settings refuse what has no meaning (WAGO-CDP, designer R1823, R1824).
The bug: a channel both left out and named went through silently.
Fixed by R1824: an `AuthorError` at the call."""

import fransys as fr
import pytest


def test_calls_that_cannot_carry_what_they_are_given_raise_with_the_fix() -> None:
    d = fr.design("demo_parts")
    ai = d.device("A1", "DEMO-PLC-AI-4", parent=d.rack("U1"))
    relay = d.device("K1", "DEMO-RLY-2CO-24")
    with pytest.raises(fr.AuthorError, match="drop the name"):
        ai.ai_1.plc(name="x", configured=False)
    ai.ai_2.scale(fr.elecdef.Unit.PCT, raw=(0, 1), eng=("0", "1"))
    with pytest.raises(fr.AuthorError, match="drop the scale"):
        ai.ai_2.plc(configured=False)
    ai.ai_3.plc(configured=False)
    with pytest.raises(fr.AuthorError, match="drop the scale"):
        ai.ai_3.scale(fr.elecdef.Unit.PCT, raw=(0, 1), eng=("0", "1"))
    with pytest.raises(fr.AuthorError, match="has its signal already"):
        ai.ai_4.plc(fr.AI, "x")
    with pytest.raises(fr.AuthorError, match="device function"):
        relay.co_1.plc(name="x")
    with pytest.raises(fr.AuthorError, match="configured=False belongs on a module's channel"):
        relay.co_1.plc(fr.AI, "x", configured=False)
    with pytest.raises(fr.AuthorError, match=r"fr\.elecdef\.Unit\.BAR"):
        relay.co_1.scale("bar", raw=(0, 1), eng=("0", "1"))
