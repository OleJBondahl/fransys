"""Field case: a unit's four-pole plug, every pin on the unit's earth, mated to a sibling's plug whose pins are each wired to a strip.
The bug: in the container's set the earth symbols of neighbouring pins found no pose (PLACEMENT_PROBLEM), so that set was not drawn.
Alone the unit built clean: the mate ends a wire at each pin, so the shortest lead is dropped and the ladder ran out."""

from typing import TYPE_CHECKING, Any, NamedTuple

import fransys as fr
from _model_build_cover import CABINET_PAGES

if TYPE_CHECKING:
    from pathlib import Path


class _Io(NamedTuple):
    plug: Any


@fr.unit("fc-earthed-plug", revision=1, interface_version="1", date="2026-01-01", text="first", by="AB")
def _earthed(d: fr.Design) -> _Io:
    plug = d.device("X1", "DEMO-HSG-4F", interface=True)
    fr.earth(*(plug.x1[n] for n in range(1, 5)))
    return _Io(plug.x1)


@fr.unit("fc-wired-plug", revision=1, interface_version="1", date="2026-01-01", text="first", by="AB")
def _wired(d: fr.Design) -> _Io:
    plug = d.device("X2", "DEMO-HSG-4M", interface=True)
    strip = d.terminal_strip("X3", "DEMO-TB-2.5", 4)
    for n in range(1, 5):
        fr.series(plug.x1[n], strip[n])
    return _Io(plug.x1)


@fr.unit("fc-mated-pair", revision=1, interface_version="1", date="2026-01-01", text="first", by="AB")
def _pair(d: fr.Design) -> _Io:
    a = d.add(_earthed, "A1")
    b = d.add(_wired, "B1")
    fr.mate(b.plug, a.plug)
    return _Io(None)


def test_the_earthed_pins_of_a_mated_plug_all_find_a_pose(tmp_path: Path) -> None:
    d = fr.design("demo_parts")
    d.add(_pair, "U1")
    (tmp_path / "cover.md").write_text("# cover\n", encoding="utf-8")
    document = fr.document("fc-mated-pair", "fc-mated-pair", pages=CABINET_PAGES, cover=tmp_path / "cover.md")
    errors = [f.code for f in fr.build(d, document).findings if f.severity.name == "ERROR"]
    assert errors == []
