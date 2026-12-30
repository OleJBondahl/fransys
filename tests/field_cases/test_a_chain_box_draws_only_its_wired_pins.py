"""Field case: a chain box draws wired pins only when the project hides unused pins (R3601 Q5(a)); a box of two connectors labels each pin (R5288)."""

from itertools import pairwise

import fransys as fr
from _drawn_facts import symbol_subjects
from _drawn_pages import drawn_pages
from _model_build_cover import unit_document
from fransys.colours import BK, RD

from fransys_model import derive
from fransys_model.vocab.tables import terminals


def _model(*, hide: bool = False):
    """A three-module chain."""
    d = fr.design("demo_parts", location="CAB")
    if hide:
        d.layout.profile(hide_unused_pins=True)
    cab = d.location("CAB", "Cabinet")
    with d.group("PS", "Supply"):
        psu = d.device("T1", "DEMO-PSU-24")
    d.ac_supply("MAINS", 230, psu.input.L, n=psu.input.N)
    d.dc_supply("S", psu)
    with d.group("CH", "Chain"):
        mods = [d.device(f"D{i}", "DEMO-MODULE-2P-COM4") for i in range(1, 4)]
    fr.series(getattr(psu.output, "-"), mods[0].pwr.minus, wire=(BK, 1.0))
    fr.series(getattr(psu.output, "+"), mods[0].pwr.plus, wire=(RD, 1.0))
    for a, b in pairwise(mods):  # the power passes through each module: plus to plus, minus to minus
        fr.series(a.pwr.plus, b.pwr.plus, wire=(RD, 1.0))
        fr.series(a.pwr.minus, b.pwr.minus, wire=(BK, 1.0))
        for pin in "1234":
            fr.series(getattr(a.OUT, pin), getattr(b.IN, pin), wire=(BK, 0.5))
    doc = unit_document(cab)
    return fr.build(d, doc).model


def _ports_drawn(*, hide: bool) -> dict[str, set[str]]:
    """Each module's drawn pins, as their printed designations (never a box's internal port ids)."""
    model = _model(hide=hide)
    by_id = {p.id.value: p.id for p in terminals(model).values()}
    drawn: dict[str, set[str]] = {}
    for one in symbol_subjects(model):
        names = {derive.port_designation(model, by_id[port]) for port in one.ports}
        drawn.setdefault(one.tag, set()).update(names)
    return drawn


def test_a_project_that_hides_unused_pins_draws_the_wired_pins_of_a_chain_member_only() -> None:
    drawn = _ports_drawn(hide=True)
    assert any("-OUT:" in name for name in drawn["D1"])  # wired pins are drawn
    assert not [name for name in drawn["D1"] if "-IN:" in name]
    assert not [name for name in drawn["D3"] if "-OUT:" in name]
    assert any("-IN:" in name for name in drawn["D2"])


def test_a_box_holding_two_connectors_prints_each_pin_behind_its_connector_label() -> None:
    """DESIGNATION-SCHEME (R5288): -D2's IN.1 and OUT.1 do not both print 1; every pin text of a box is unique."""
    for drawing in drawn_pages(_model()).values():
        for symbol in (s for s in drawing.symbols if s.key == "generic-box"):
            texts = [text for slot, text in symbol.slots if slot.startswith("marking.") and text]
            assert len(texts) == len(set(texts)), texts
            assert {t.split(":")[0] for t in texts if ":" in t} <= {"-IN", "-OUT"}
    two = [s for d in drawn_pages(_model()).values() for s in d.symbols if s.key == "generic-box" and any(t.startswith("-OUT:") for _, t in s.slots)]
    assert any(t.startswith("-IN:") for s in two for _, t in s.slots)


def test_a_chain_box_prints_each_pin_as_the_part_marks_it() -> None:
    """R4657: a box pin prints `derive.port_marking` (`+`, `-`), not its port name (`plus`, `minus`)."""
    printed = {text for drawing in drawn_pages(_model()).values() for s in drawing.symbols if s.key == "generic-box" for _, text in s.slots}
    assert {"+", "-"} <= printed
    assert not printed & {"plus", "minus"}
