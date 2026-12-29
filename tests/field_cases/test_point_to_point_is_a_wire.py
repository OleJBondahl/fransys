"""Field case: a PSU output wired to one load pin is a wire, not a supply bar.
The bug: a two-port net on a 24 V potential drew a supply bar and a ground symbol at each end, where the owner reads a wire.
Fixed by model-0117 (amended), power_kind is NONE for a physical net of exactly two ports, whatever its potential."""

from collections import Counter
from typing import Any

import fransys as fr
from _model_build_cover import unit_document
from fransys.colours import BU

from fransys_model.layout import LinkMarker, PowerSymbol, layout_of
from fransys_model.vocab.tables import terminals

_LAMPS = 12  # enough lamps that the sheet is cut and a rail end becomes a symbol
_WIRE = (BU, 0.5)


def _build(*, potential: bool = True) -> fr.BuildResult:
    d = fr.design("demo_parts", location="CAB")
    cab = d.location("CAB", "Cabinet")
    with d.group("G", "Group"):
        solo = d.device("T1", "DEMO-PSU-24")
        lone = d.device("P90", "DEMO-LAMP-24")
        feed = d.device("T2", "DEMO-PSU-24")
        lamps = [d.device(f"P{i}", "DEMO-LAMP-24") for i in range(1, _LAMPS + 1)]
    # one supply per PSU: the solo pair's rails are named apart, the voltages stay 24 V and 0 V
    d.dc_supply("FEED", feed)
    fr.series(getattr(solo.output, "+"), lone.lamp[1], wire=_WIRE)
    fr.series(getattr(solo.output, "-"), lone.lamp[2], wire=_WIRE)
    if potential:
        d.dc_supply("SOLO", solo, names=("SOLO_24", "SOLO_0"))
    for pin, source, strip in (
        ("1", getattr(feed.output, "+"), "XP"),
        ("2", getattr(feed.output, "-"), "XN"),
    ):  # a PSU pin takes two conductors: each fans out through one bridged run
        run = d.terminal_strip(strip, "DEMO-TB-2.5").run(strip, _LAMPS + 1, bridged=True)
        fr.series(source, run[1].outer, wire=_WIRE)
        for n, lamp in enumerate(lamps, 2):
            fr.series(run[n].inner, lamp.lamp[int(pin)], wire=_WIRE)
    doc = unit_document(cab)
    return fr.build(d, doc)


def _tag(key: tuple[Any, ...]) -> Any:
    """The device tag of a port key: its item part without the function block's `G/`."""
    return key[-5].rpartition("/")[2]


def _tags(model, items) -> set[str]:
    table = terminals(model)
    return {_tag(table[one.port].key) for one in items}


def _solo_markers(model) -> Counter[Any]:
    """The link markers at the solo pair's pins, by `(tag, pin)`: a cut pair has one each."""
    table = terminals(model)
    return Counter(
        (_tag(table[m.port].key), table[m.port].key[-1]) for m in layout_of(model, LinkMarker).values() if _tag(table[m.port].key) in {"T1", "P90"}
    )


_PAIRS = {("T1", "+"): 1, ("T1", "-"): 1, ("P1", "1"): 1, ("P1", "2"): 1}


def test_a_two_port_24v_net_draws_no_bar_and_the_distributing_net_draws_bars() -> None:
    model = _build().model
    barred = _tags(model, layout_of(model, PowerSymbol).values())
    assert barred.isdisjoint({"T1", "P90"})
    assert {"T2", "P1", f"P{_LAMPS}"} <= barred
    assert _solo_markers(model) == _PAIRS  # the cut shows one reference pair per net


def test_a_cut_two_port_plain_net_builds_with_one_marker_pair() -> None:
    """The 24 V net plain, no potential: a declared net and its own wire make one cut, not two."""
    model = _build(potential=False).model
    assert _solo_markers(model) == _PAIRS
