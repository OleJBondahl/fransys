"""Field case: a multi-pole load joined by a multi-core cable to another load, one core of it the earth core (GNYE).
The bug (API-FRICTION-3 item 7): a motor (U V W PE) fed by a four-core cable from a three-pole breaker must put GNYE on the PE port.
Fixed by author-0061 (option (a), designer 2026-10-16), an earth core goes to a PE end only, else the series is refused with the fix."""

import fransys as fr
import pytest
from _field_shared import core_ends
from fransys_author import AuthorError

from fransys_model import derive as model_derive


def _no_pe_design() -> fr.Design:
    d = fr.design("demo_parts")
    q1 = d.device("Q1", "DEMO-ISO-4P")
    w1 = d.cable("W1", "DEMO-CBL-4G1.5")
    q2 = d.device("Q2", "DEMO-ISO-4P")
    fr.series(q1.main, w1, q2.main)
    return d


def _pe_design() -> fr.Design:
    d = fr.design("demo_parts")
    q1 = d.device("Q1", "DEMO-MCB-3P")
    w1 = d.cable("W1", "DEMO-CBL-4G1.5")
    m1 = d.device("M1", "DEMO-MOTOR-4KW")
    fr.series(q1.element, w1, m1.motor)
    return d


def _cores(d: fr.Design) -> list[tuple[int | None, str, str, str]]:
    return [(r.core, r.colour, *core_ends(r)) for r in model_derive.core_list_rows(fr.build(d).model)]


def test_with_no_pe_end_and_too_few_cores_the_series_is_refused() -> None:
    with pytest.raises(AuthorError) as raised:
        _no_pe_design()
    text = str(raised.value)
    assert "W1" in text
    assert "3 non-earth cores for 4 poles" in text
    assert "pick a cable with 4 non-earth cores" in text


def test_with_a_pe_end_the_earth_core_lands_on_that_pe_pin_only() -> None:
    assert _cores(_pe_design()) == [
        (1, "BN", "-M1:U", "-Q1:2"),
        (2, "BK", "-M1:V", "-Q1:4"),
        (3, "GY", "-M1:W", "-Q1:6"),
        (4, "GNYE", "-M1:PE", ""),
    ]


def test_with_a_pe_end_too_few_cores_says_free_cores_not_missing_pe() -> None:
    d = fr.design("demo_parts")
    w1 = d.cable("W1", "DEMO-CBL-4G1.5")
    fr.series(d.device("Q1", "DEMO-MCB-3P").element, w1, d.device("M1", "DEMO-MOTOR-4KW").motor)
    q2 = d.device("Q2", "DEMO-MCB-3P")
    with pytest.raises(AuthorError, match=r"W1 has 0 free cores for 3 poles") as raised:
        fr.series(q2.element, w1, d.device("M2", "DEMO-MOTOR-4KW").motor)
    assert "PE end" not in str(raised.value)
