"""Field case: a sensor at the top level is wired to a PLC card input inside a unit, so the net's ends fall in different sets.
The claim: the unit's set ends the net in a reference marker (CROSS-SET-NET, R301); the room set wires it to the card's pin cell (R6179)."""

import tempfile
from pathlib import Path
from typing import Any, NamedTuple

import fransys as fr
from _drawn_pages import drawn_pages, markers_in
from _model_build_cover import CABINET_PAGES
from fransys.colours import BU


class _Io(NamedTuple):
    card: Any


@fr.unit("demo-di-cab", revision=1, interface_version=1, date="2026-10-19", text="1", by="XX")
def _cab(u: Any) -> _Io:
    return _Io(u.device("DI", "DEMO-PLC-DI-2", interface=("di_1",)))


def _build() -> fr.BuildResult:
    d = fr.design("demo_parts")
    room = d.location("R", "Room")
    cab = d.add(_cab, "U1", location=room)
    sensor = d.device("B1", "DEMO-SENSOR-2W", location=room)
    fr.series(sensor.sig[1], cab.card.di_1[1], wire=(BU, 0.5))
    cover = Path(tempfile.mkdtemp()) / "cover.md"
    cover.write_text("# Room\n", encoding="utf-8")
    cabinet = CABINET_PAGES
    return fr.build(d, fr.document("room", room, pages=cabinet, cover=cover), fr.document("demo-di-cab", "demo-di-cab", pages=cabinet, cover=cover))


def test_the_far_end_of_a_net_split_across_sets_shows_a_reference_marker() -> None:
    pages = drawn_pages(_build().model).values()
    (marker,) = [m for d in pages for m in markers_in(d)]
    assert any(w.net == marker.net for d in pages if marker not in d.symbols for w in d.wires)
