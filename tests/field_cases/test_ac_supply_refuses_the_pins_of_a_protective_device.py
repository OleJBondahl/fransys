"""Field case: a 230 V ac_supply is declared on the pins of a breaker that feeds a second breaker.
The bug: the call was accepted, so the breaker's pins became a second source and the branch started on rails no source feeds.
Fixed by author-0055 (API-FRICTION-2 R4), ac_supply refuses a pin of a protective function and names the branch rule."""

import fransys as fr
import pytest
from fransys.colours import BK
from fransys_author import AuthorError

from fransys_model.vocab.tables import conductors, nodes


def test_a_breakers_pins_are_refused_with_the_branch_rule() -> None:
    d = fr.design("demo_parts")
    f4 = d.device("F4", "DEMO-MCB-3P")
    with pytest.raises(AuthorError, match=r"a fused branch is not a supply") as raised:
        d.ac_supply("BRANCH", 230, f4.element["1"], f4.element["3"], f4.element["5"])
    assert "F4" in str(raised.value)
    assert "second series" in str(raised.value)


def test_the_neutral_pin_of_a_breaker_is_refused_too() -> None:
    d = fr.design("demo_parts")
    x0 = d.terminal_strip("X1", "DEMO-TB-2.5", 4)
    f4 = d.device("F4", "DEMO-MCB-3P")
    with pytest.raises(AuthorError, match=r"a fused branch is not a supply"):
        d.ac_supply("BRANCH", 230, x0[1], n=f4.element["2"])


def test_a_terminal_strip_still_declares_a_supply() -> None:
    d = fr.design("demo_parts")
    x0 = d.terminal_strip("X1", "DEMO-TB-2.5", 4)
    ac = d.ac_supply("MAINS", 230, x0[1], n=x0[2])
    f4 = d.device("F4", "DEMO-MCB-2P")
    fr.series(ac.L1, f4.main["1"], wire=(BK, 1.5))
    model = fr.build(d).model
    assert {n.name for n in nodes(model).values()} == {"L1", "N"}
    assert len(conductors(model)) == 1


def test_a_power_supplys_input_still_declares_a_supply() -> None:
    d = fr.design("demo_parts")
    psu = d.device("G1", "DEMO-PSU-24")
    d.ac_supply("MAINS", 230, psu.input["L"], n=psu.input["N"])
    assert {n.name for n in nodes(fr.build(d).model).values()} == {"L1", "N"}
