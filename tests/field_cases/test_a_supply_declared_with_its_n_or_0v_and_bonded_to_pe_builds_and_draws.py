"""Field case: a supply declared with its N or 0 V, and that pin bonded to PE.
The bug: NODE_SHORTED "one physical net joins the declared nets N, PE", no page. Fixed by R5570: a bond to PE is no short; live nets still are."""

import fransys as fr
import pytest
from _drawn_pages import drawn_pages
from _expected_codes import expect_codes
from _model_build_cover import cabinet_document, error_messages


def _design(kind: str, *, live_short: bool = False) -> tuple[fr.Design, fr.Draft]:
    d = fr.design("demo_parts", location="CAB")
    d.revision(1, date="2026-12-17", text="First issue", created="XX")
    cab = d.location("CAB", "Cabinet")
    d.project(title="Bond", number="B-1", customer="Example Co", revision=1, author="XX")
    x = d.terminal_strip("X1", "DEMO-TB-2.5", 4, pe="DEMO-TB-PE-2.5")
    pe = x.run("PE", 1)[1]
    fr.earth(pe)
    if kind == "ac":
        mains = d.ac_supply("400V", 230, x[1], x[2], x[3], n=x[4])
        live, back = x[1], mains.N
    else:
        psu = d.device("T1", "DEMO-PSU-24")
        live, back = getattr(psu.output, "+"), d.dc_supply("24VDC", psu).minus
    fr.series(back, pe, wire=2.5)
    if live_short:
        fr.series(live, back, wire=2.5)
    return d, cabinet_document(cab)


@pytest.mark.parametrize(("kind", "net"), [("ac", "X1/terminal/4"), ("dc", "PE/1")])
def test_n_or_0v_bonded_to_pe_builds_and_draws(kind: str, net: str) -> None:
    result = fr.build(*_design(kind))
    assert error_messages(result) == []
    assert "NODE_SHORTED" not in {f.code for f in result.findings}
    assert any(net in w.net for d in drawn_pages(result.model).values() for w in d.wires)


@pytest.mark.rule("G01-CONNECTED")
@pytest.mark.parametrize("kind", [pytest.param("ac", marks=pytest.mark.rule("NODE-POTENTIAL-CONFLICT"), id="NODE-POTENTIAL-CONFLICT"), "dc"])
def test_two_live_nets_that_meet_still_fail_with_pe_bonded(kind: str) -> None:
    expect_codes(fr.build(*_design(kind, live_short=True)), "NODE_SHORTED", "NODE_POTENTIAL_CONFLICT")
