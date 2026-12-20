"""WHERE-WIRED (R404, R407): one page one wire, a cut a reference pair, out a stub in each unit.

A conductor that crosses a unit boundary draws a stub in each unit it touches, unless the net is
drawn to its far end on the page (MARKER-FREE-SIDE, M1): the wire is the reference there.
"""

import importlib
from collections import defaultdict

import pytest

WRAPS = {  # census 2026-10-25: the 7 builds of R847
    "machine_panel": 0,  # BRIDGE-NOT-DRAWN (R1145): a bridged rail draws no cut, was 1 (RAIL-FLAG R921: was 0)
    "panel_di16p": 1,  # SUPPLY-SLOT (R1605): was 2 (BRIDGE-NOT-DRAWN R1145: was 3)
    "mcc": 0,  # PIN-CAPACITY (R4280): busbar and 24 V taps leave no fan, so its row-wrap pair is gone, was 1; CUT-CONT-D1: was 2
    # PIN-CAP (R4288, R4289): RCD feeds are one parallel from Q1; the F1 wrap at p1 rows 0-1 is gone, was 4.
    # BLOCK-SPAN-ROW R4515 (R4513, R3774, layout-0644): correct cut, 4 pages to 3; nets F1, F5, F6 wrap, was 3.
    # EARTH-NEVER-SPARE (R5044): its earth-joined PE terminals draw, one ARROW wrap falls, was 4.
    # R4001: was 5; KI-1130 (R2646): was 2; R1730: ARROW wraps of f:U1-F1, cuts 4 and 16
    "distribution_board": 3,
    # PIN-CAP (R4288, R4289): same corpus change, one more ARROW wrap of f:U1-F1 (p4 rows 1-2), was 9.
    # SEAT-BARE-CIRCUIT (R5143, looks): PE strip columns stand after the block of their strip; two more ARROW wraps on p1, was 9.
    # R4001: was 10; KI-1130 (R2646): was 5; R1800 (KI-705, looks): ARROW wraps of f:U1-F1, f:U1-F9; was 10 before AD0
    # WIDEN-TALLEST (R5453): correct block heights move the cut, two ARROW wraps fall, was 11.
    "distribution_board_large": 9,
    "skid_v48_m6": 0,  # KI-283-DEMO-FLAG (R6062, looks): X12 rail flag repages, the -X1 wrap is a cross-page pair, was 1; R5150: was 0; R4289: was 3
    "demo-skid": 0,  # PIN-CAP-P1 (R4289): was 1
}
SIZES = {"machine_panel": {"channels": 32}}


def _solved(name: str) -> list[tuple[object, object]]:
    """(problem, CoreLayout) of every core solve the case's build makes."""
    run = importlib.import_module("placement_corpus.run")
    return [(problem, layout) for problem, _, layout in run.observed(name, **SIZES.get(name, {})).caught("solves")]


@pytest.fixture(
    scope="module",
    params=[pytest.param(n, marks=pytest.mark.private_input) for n in WRAPS],  # R462
)
def solved(request: pytest.FixtureRequest):
    return request.param, _solved(request.param)


@pytest.mark.rule("WHERE-WIRED")
def test_a_crossing_net_has_a_stub_in_every_unit_it_touches(solved) -> None:
    name, runs = solved
    missing = []
    for problem, layout in runs:
        unit_of = {s.id: s.unit for s in problem.symbols}
        stubbed = defaultdict(set)
        for ref in layout.references:
            if ref.kind.value == "stub":
                stubbed[ref.net].update(unit_of[e.pin.sym] for e in ref.ends if e.pin)
        for net in problem.nets:
            units = {unit_of[p.sym] for p in net.pins}
            if net.crosses_unit and len(units) > 1:
                missing += [(net.id[:8], u) for u in units - stubbed[net.id]]
    assert missing == [], name


@pytest.mark.rule("REFERENCE-PAIR")
def test_a_same_page_reference_is_a_row_wrap_or_a_card_halves_tag(solved) -> None:
    """Only an arrow pair between two bands (a row wrap), a tag pair of one box's halves and a lone copy join one page (R847)."""
    name, runs = solved
    odd, wraps = [], 0
    for _, layout in runs:
        for ref in layout.references:
            if ref.kind.value == "stub" or len({e.page for e in ref.ends}) != 1:
                continue
            wrap = ref.kind.value == "arrow" and len({e.row for e in ref.ends}) == len(ref.ends)
            halves = ref.kind.value == "tag" and len({e.pin.sym for e in ref.ends if e.pin}) == 1
            copy = ref.kind.value == "copy" and len(ref.ends) == 1  # mcc copy (looks, KI-1591): R4396, a lone end whose hub stands on the next page
            wraps += wrap
            if not (wrap or halves or copy):
                odd.append((ref.net[:8], ref.kind.value, ref.id))
    assert odd == [], name
    assert wraps == WRAPS[name], name


@pytest.mark.rule("G09-PAGE")
@pytest.mark.parametrize(
    "case",
    [pytest.param(test_a_same_page_reference_is_a_row_wrap_or_a_card_halves_tag, marks=pytest.mark.rule("REFERENCE-PAIR"), id="REFERENCE-PAIR")],
)
def test_reference_pair(case, solved) -> None:
    """Class test of REFERENCE-PAIR: every same-page reference on every corpus build is a row wrap, a card half or a lone copy."""
    case(solved)
