"""Field case: a strip terminal wired to relays that stand on two pages of one bank.
The bug (KI-647, WIRE-29): the terminal was drawn once and the far page carried stubs.
`core/where_wired` gives the terminal once to each page its conductors reach."""

import itertools
from typing import NamedTuple

import fransys as fr
from _drawn_pages import drawn_pages
from _model_build_cover import unit_document

_RELAYS = 60  # the bank spans two pages on the default A3 sheet (36 did when R2747 was written; page fill since holds 48 on one)


class _Io(NamedTuple):
    feed: fr.TerminalStrip


@fr.unit("demo-two-pages", revision=1, interface_version=1, date="2026-01-01", text="x", by="AB")
def _bank(u: fr.Design) -> _Io:
    feed = u.terminal_strip("X1", "DEMO-TB-2.5-TWIN", 1, interface=True)
    with u.group("R", "Relays"):
        relays = [u.device(f"K{i + 1}", "DEMO-RLY-2CO-24") for i in range(_RELAYS)]
    zero = u.terminal_strip("X2", "DEMO-TB-2.5", _RELAYS).run("0V", _RELAYS, bridged=True)
    fr.series(feed[1].inner, relays[0].coil.A1, wire=("WH", 0.75))
    fr.series(feed[1].outer, relays[-1].coil.A1, wire=("WH", 0.75))
    for a, b in itertools.pairwise(relays):
        fr.series(a.coil.A1, b.coil.A1, wire=("WH", 0.75))
    for n, relay in enumerate(relays, 1):
        fr.series(relay.coil.A2, zero[n].inner, wire=("BU", 0.75))
    return _Io(feed)


def test_a_terminal_wired_to_relays_on_two_pages_is_drawn_on_each() -> None:
    """The bank spans two pages and X1:1 feeds a relay on each: its terminal symbol stands on both."""
    d = fr.design("demo_parts")
    d.add(_bank, "U1")
    pages = drawn_pages(fr.build(d, unit_document("demo-two-pages")).model).values()
    on_pages = [{s.ports for s in page.symbols if s.key == "terminal"} for page in pages]
    assert len(on_pages) == 2
    assert on_pages[0] & on_pages[1], "no terminal symbol stands on both pages"


def test_no_far_page_of_a_terminal_is_without_its_point() -> None:
    """KI-647: X1:1.outer feeds K36 on page 2, where the terminal stands again; its where line has room beside it (R6844)."""
    d = fr.design("demo_parts")
    d.add(_bank, "U1")
    found = [f.code for f in fr.build(d, unit_document("demo-two-pages")).findings]
    assert "OVERLAP" not in found
