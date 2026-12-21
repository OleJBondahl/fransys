"""Field case: four banks of 24 relays, each on its own external controller and bridged feed and back rails, in one unit.
The bug: a controller's head stands on a page that holds fewer of its legs than another page does (3 HEAD_OFF_LEGS; KI-1008).
Still open: the strict xfail names the row (GAP-FLIP-1008)."""

import tempfile
from pathlib import Path
from typing import Any, NamedTuple

import fransys as fr

_BANKS = 4
_RELAYS = 24
_PINS = tuple(f"CH{n:02d}-" for n in range(1, 17))


class _Io(NamedTuple):
    feed: fr.TerminalStrip


@fr.unit("four-banks", revision=1, interface_version=1, date="2026-01-01", text="first", by="AB")
def _banks(u: fr.Design) -> _Io:
    feeds = [u.terminal_strip(f"X{2 * b + 1}", "DEMO-TB-2.5", 8, interface=b == 0, bridged=True) for b in range(_BANKS)]
    backs = [u.terminal_strip(f"X{2 * b + 2}", "DEMO-TB-2.5", 8 + _RELAYS, bridged=True) for b in range(_BANKS)]
    for b in range(_BANKS):
        with u.group(f"PLC{b}", f"Controller {b}"):
            controller = u.device(f"A{b + 1}", None, terminals=_PINS, external=True)
        ends: dict[str, Any] = {}  # a terminal point and a controller pin take two conductors: the rails and the coils chain pin to pin
        coils = []
        for i in range(_RELAYS):
            with u.group(f"R{b}_{i + 1}", f"Relay {i + 1}"):
                relay = u.device(f"K{b}{i + 1:02d}", "DEMO-RLY-2CO-24")
                lamp = u.device(f"P{b}{i + 1:02d}", "DEMO-LAMP-24")
                fr.series(ends.get("feed", feeds[b][1].inner), relay.coil["A1"], wire=("WH", 0.75))
                fr.series(controller[_PINS[i]] if i < len(_PINS) else coils[i - len(_PINS)], relay.coil["A2"], wire=("BU", 0.75))
                fr.series(relay.co_1["14"], lamp.lamp[1], wire=("WH", 0.75))
                fr.series(ends.get("back", backs[b][1].inner), relay.co_1["11"], wire=("WH", 0.75))
                fr.series(lamp.lamp[2], backs[b][9 + i].inner, wire=("BU", 0.75))
                coils.append(relay.coil["A2"])
                ends["feed"], ends["back"] = relay.coil["A1"], relay.co_1["11"]
    return _Io(feeds[0])


def _built() -> fr.BuildResult:
    with tempfile.TemporaryDirectory() as tmp:
        cover = Path(tmp) / "cover.md"
        cover.write_text("# Banks\n", encoding="utf-8")
        d = fr.design("demo_parts")
        d.add(_banks, "U1")
        document = fr.document(fr.DocumentPreset.CABINET_SCHEMATIC, "four-banks", cover=cover)
        return fr.build(d, document, settings=fr.settings(paper={fr.PageKind.SCHEMATIC: "A3", fr.PageKind.BLOCK_DIAGRAM: "A3"}))


def test_no_controllers_head_stands_on_a_page_with_fewer_of_its_legs() -> None:
    heads = [f for f in _built().findings if f.code == "HEAD_OFF_LEGS"]
    assert heads == []
