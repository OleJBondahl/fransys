"""Field case: a pin carries one drawn wire and one conductor that leaves the page, so its reference marks the cut.
The bug: no leg is made for a pin that is no fan, so the reference stands on the pin's own wire and the box lies over it (KI-596)."""

from typing import Any, NamedTuple
lazy from pathlib import Path

import fransys as fr
from _model_build_cover import CABINET_PAGES

_UNIT: dict[str, Any] = {"revision": 1, "interface_version": 1, "date": "2026-01-01", "text": "first", "by": "AB"}


class _Out(NamedTuple):
    psu: fr.Device


@fr.unit("demo-supply-cab", **_UNIT)
def _supply_cab(u: Any) -> _Out:
    psu = u.device("T1", "DEMO-PSU-24", interface=("output",))
    lamp = u.device("H2", "DEMO-LAMP-24")
    for pin, pole in ((1, "+"), (2, "-")):
        fr.series(lamp.lamp[pin], getattr(psu.output, pole), wire=("WH", 0.5))
    return _Out(psu)


@fr.unit("demo-container", **_UNIT)
def _container(c: Any) -> _Out:
    io = c.add(_supply_cab, "U1")
    lamp = c.device("H1", "DEMO-LAMP-24")
    for pin, pole in ((1, "+"), (2, "-")):
        fr.series(lamp.lamp[pin], getattr(io.psu.output, pole), wire=("WH", 0.5))
    return _Out(io.psu)


def test_a_reference_at_a_pin_with_a_drawn_wire_lies_on_no_wire(tmp_path: Path) -> None:
    (tmp_path / "c.md").write_text("# c\n", encoding="utf-8")
    d = fr.design("demo_parts")
    d.add(_container, "C1", location=None)
    cover = fr.document("demo-container", "demo-container", pages=CABINET_PAGES, cover=tmp_path / "c.md")
    assert [f for f in fr.build(d, cover).findings if f.code == "WIRE_OVER_REFERENCE"] == []
