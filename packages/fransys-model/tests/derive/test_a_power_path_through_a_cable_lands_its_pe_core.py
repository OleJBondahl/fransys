"""Field case: a motor's power path runs through a cable whose fourth core is green-yellow, to the load's PE pin.
The bug: the core landed only with a PE terminal on the strip before the cable, else a no-PE error or GNYE_NOT_PE.
Fixed by author-0044, the far end lands on the load's PE port and the near end on the next free PE terminal or an earth."""

from typing import Any

import fransys as fr
import pytest
from fransys.colours import BK, GNYE

from fransys_model import derive as model_derive


def _build(*, strip: str | None = "pe"):
    """The motor starter's power path; `strip` is `"pe"`, `"plain"` or `None` (no strip)."""
    d = fr.design("demo_parts")
    x0 = d.terminal_strip("X2", "DEMO-TB-2.5")
    ac = d.ac_supply("400V", "230", x0[1], x0[2], x0[3], n=x0[4])
    q0, q1 = d.device("Q2", "DEMO-MCB-3P"), d.device("Q1", "DEMO-CTR-3P-24")
    f1 = d.device("F1", "DEMO-OVERLOAD-3P")
    w1 = d.cable("W1", "DEMO-CBL-4G1.5")
    m1 = d.device("M1", "DEMO-MOTOR-4KW")
    path: list[object] = [ac, q0.element, q1.main, f1.main]
    if strip is not None:
        pe: dict[str, Any] = {"pe": "DEMO-TB-PE-2.5"} if strip == "pe" else {}
        path.append(d.terminal_strip("X1", "DEMO-TB-2.5", **pe))
    fr.series(*path, w1, m1, wire=(BK, 2.5))
    return d, w1, m1, x0


def _pe_core(d) -> list[tuple[str, str, str]]:
    """The ends and the word of the GNYE core of W1, wired or open."""
    model = fr.build(d).model
    (cable,) = fr.derive.cable_items(model)
    wired = [(r.end_a_designation, r.end_b_designation, "") for r in fr.derive.cable_rows(model, cable) if r.colour == GNYE]
    opened = [(r.at_designation, "", "spare" if r.spare else "") for r in model_derive.open_core_rows(model, cable) if r.colour == GNYE]
    return wired + opened


def test_the_core_runs_from_the_strips_pe_terminal_to_the_motors_pe_pin() -> None:
    assert _pe_core(_build()[0]) == [("-M1:PE", "-X1:4", "")]


@pytest.mark.parametrize("strip", ["plain", None])
def test_a_path_without_a_pe_part_earths_the_cores_near_end(strip: str | None) -> None:
    d, *_ = _build(strip=strip)
    assert _pe_core(d) == [("-M1:PE", "", "")]
    assert not [f for f in fr.check(fr.build(d)) if "PE" in f.code or f.severity.name == "ERROR"]


def test_a_later_wire_to_the_motors_pe_pin_names_the_series() -> None:
    _, _, m1, x0 = _build()
    with pytest.raises(fr.AuthorError, match=r"M1.*fr\.series\(400V, Q2, Q1, F1, X1, W1, M1\)"):
        fr.series(m1.motor["PE"], x0[1].inner, wire=(GNYE, 2.5))


def test_a_later_core_call_for_the_pe_core_names_the_series() -> None:
    _, w1, m1, x0 = _build()
    with pytest.raises(fr.AuthorError, match=r"fr\.series\(400V, Q2, Q1, F1, X1, W1, M1\)"):
        w1.core(GNYE, m1.motor["PE"], x0[1])


def test_an_earthed_pe_core_is_not_listed_as_a_spare() -> None:
    model = fr.build(_build(strip=None)[0]).model
    (row,) = [r for r in model_derive.core_list_rows(model) if r.colour == GNYE]
    assert row.note == ""


def test_a_second_wire_onto_the_motors_pe_pin_through_a_cable_names_the_series() -> None:
    d, _, m1, x0 = _build()
    w2 = d.cable("W2", "DEMO-CBL-4G1.5")
    with pytest.raises(fr.AuthorError, match=r"M1:PE already has the protective core.*fr\.series"):
        w2.core(GNYE, m1.motor["PE"], x0[2])


def _pe_strips():
    """Two earthed PE terminals of a PE-only strip."""
    d = fr.design("demo_parts")
    pe = d.terminal_strip("PE", "DEMO-TB-PE-2.5", 2)
    fr.earth(pe[1], pe[2])
    return d, pe


def test_a_core_that_is_not_gnye_between_earthed_pe_terminals_is_refused() -> None:
    """KI-1510: the PE terminal part states `potential = "PE"`, so the PE core rule reaches its terminals."""
    d, pe = _pe_strips()
    with pytest.raises(fr.AuthorError, match="the PE core is GNYE"):
        d.cable("W1", "DEMO-CBL-4G1.5").core(BK, pe[1], pe[2])


def test_d_pair_between_two_pe_strips_joins_them_on_the_gnye_core() -> None:
    """KI-1512 (PAIR-PE-END): `d.pair` puts the protective pair on the GNYE core, as it would on a device PE pin."""
    d = fr.design("demo_parts")
    a, b = (d.terminal_strip(tag, "DEMO-TB-PE-2.5", 1) for tag in ("PA", "PB"))
    try:
        fr.pair((a[1],), d.cable("W1", "DEMO-CBL-4G1.5"), (b[1],))
    except fr.AuthorError as error:  # the gap row expects an AssertionError
        raise AssertionError(str(error)) from error
    model = fr.build(d).model
    (cable,) = fr.derive.cable_items(model)
    assert [r.colour for r in fr.derive.cable_rows(model, cable)] == [GNYE]
