"""Field case: a supply declared with its N or 0 V, and that pin bonded to PE.
The bug: NODE_SHORTED "one physical net joins the declared nets N, PE", no page. Fixed by R5570; R6718 removed the short check."""

import fransys as fr
import pytest
from _drawn_pages import drawn_pages
from _model_build_cover import cabinet_document, error_messages


def _design(kind: str) -> tuple[fr.Design, fr.Draft]:
    d = fr.design("demo_parts", location="CAB")
    d.revision(1, date="2026-12-17", text="First issue", created="XX")
    cab = d.location("CAB", "Cabinet")
    d.project(title="Bond", number="B-1", customer="Example Co", revision=1, author="XX")
    x = d.terminal_strip("X1", "DEMO-TB-2.5", 4, pe="DEMO-TB-PE-2.5")
    pe = x.run("PE", 1)[1]
    fr.earth(pe)
    if kind == "ac":
        back = d.ac_supply("400V", 230, x[1], x[2], x[3], n=x[4]).N
    else:
        psu = d.device("T1", "DEMO-PSU-24")
        back = d.dc_supply("24VDC", psu).minus
    fr.series(back, pe, wire=2.5)
    return d, cabinet_document(cab)


@pytest.mark.parametrize(("kind", "net"), [("ac", "X1/terminal/4"), ("dc", "T1/fn/output")])
def test_n_or_0v_bonded_to_pe_builds_and_draws(kind: str, net: str) -> None:
    result = fr.build(*_design(kind))
    assert error_messages(result) == []
    assert any(net in w.net for d in drawn_pages(result.model).values() for w in d.wires)
