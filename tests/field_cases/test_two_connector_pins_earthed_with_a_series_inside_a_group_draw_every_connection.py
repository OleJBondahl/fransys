"""Field case: a PE block and a probe head in one group; two header pins joined to an internal function go in series to two block points, earthed.
The bug: 4 CONNECTION_NOT_DRAWN (0.23.65 also gave SET_WITHOUT_PAGE, fixed by batch 1210p). Still open: the strict xfail names the row."""

from pathlib import Path
from typing import NamedTuple

import fransys as fr
from fransys.colours import GNYE
lazy import pytest

DATA = Path(__file__).parent / "data" / "earth_pair_parts"


class Io(NamedTuple):
    """Interface."""

    block: fr.Device


@fr.unit("cab", revision=1, interface_version=1, date="2026-01-01", text="first", by="AB")
def unit(d: fr.Design) -> Io:
    """PE block E1 beside probe head M1 in group G; M1 plug pins 1, 2 go in series to block points 2, 3 and are earthed."""
    block = d.device("E1", "PAIR-PE-BLOCK")
    with d.group("G", "Group"):
        head = d.device("M1", "PAIR-PROBE-HEAD")
        fr.series((head.plug.plug_1, head.plug.plug_2), (block[2], block[3]), wire=(GNYE, 0.5))
        fr.earth(head.plug.plug_1, head.plug.plug_2, block[2], block[3])
    return Io(block)


def test_two_earthed_connector_pins_in_series_inside_a_group_draw_every_connection(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.syspath_prepend(str(DATA.parent))
    d = fr.design("earth_pair_parts")
    d.add(unit, "U1")
    result = fr.build(d, fr.document(fr.DocumentPreset.CABINET_SCHEMATIC, "cab", cover=DATA / "cover.md"))
    assert [f.code for f in fr.check(result) if f.code == "CONNECTION_NOT_DRAWN"] == []
