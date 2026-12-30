"""Field case: a supply terminal chains three phases through a row of starters wider than a page, so the cut falls inside the fan.
KI-495 (R1553, part 0): every piece joins by a reference pair, so no connection is undrawn."""

from typing import Any, NamedTuple

import fransys as fr
import pytest
from _drawn_pages import drawn_pages
from _factory import salted
from _model_build_cover import cabinet_document
from fransys.colours import BK, BN, GY

_PH = (BN, BK, GY)
_STARTERS = 43


class _Io(NamedTuple):
    L1: fr.Run
    L2: fr.Run
    L3: fr.Run


@fr.unit("demo-cab", revision=1, interface_version=1, date="2026-01-01", text="first", by="AB", title="Cabinet")
def _cabinet(u: Any) -> _Io:
    x1 = u.terminal_strip("X1", "DEMO-TB-2.5")
    l1, l2, l3 = (x1.run(k, 1) for k in ("L1", "L2", "L3"))
    x3 = u.terminal_strip("X3", "DEMO-TB-2.5")
    loads = [x3.run(k, _STARTERS) for k in ("U", "V", "W")]
    ends = [run[1].inner for run in (l1, l2, l3)]  # a terminal point takes one conductor (R1266): each phase chains from starter to starter
    for n in range(1, _STARTERS + 1):
        ct = u.device(f"Q{n}1", "DEMO-CTR-3P-24")
        for i in range(3):
            fr.series(ends[i], ct.main[2 * i + 1], wire=(_PH[i], 1.5))
            fr.series(ct.main[2 * i + 2], loads[i][n].inner, wire=(_PH[i], 1.5))
            ends[i] = ct.main[2 * i + 1]
    return _Io(l1, l2, l3)


def _built() -> Any:
    d = fr.design("demo_parts", location="EXT")
    d.location("EXT", "External")
    cab = d.add(_cabinet, "U1", location=None)
    return fr.build(d, cabinet_document(cab))


@pytest.fixture
def split(salt: str) -> Any:
    """The salted build's findings and pages: the shared build the CPU cap does not charge (R4990)."""
    with salted(salt):
        result = _built()
        return result.findings, drawn_pages(result.model)


@pytest.mark.rule("WHERE-WIRED")
@pytest.mark.parametrize("salt", ["-", "a", "b", "c", "d", "e"])
def test_a_split_fan_joins_every_piece_and_leaves_no_connection_undrawn(split: Any) -> None:
    """KI-495: CONNECTION_NOT_DRAWN is 0 at every salt where the cut falls inside the fan.

    REFERENCE_UNPLACED is 0 (KI-604 closed); LABEL_NO_ROOM is 0 too (STRIP-TAG-ONCE: a run's tag is one annex).
    """
    findings, pages = split
    assert len(pages) > 1, "the cut must fall inside the fan"
    assert not [f.message for f in findings if f.severity.name == "ERROR"], "the drawing must be made for the check to mean anything"
    bad = {"CONNECTION_NOT_DRAWN", "DANGLING_WIRE_END", "REFERENCE_UNPLACED", "LABEL_NO_ROOM", "OVERLAP", "WIRE_OVER_REFERENCE"}
    assert [f.code for f in findings if f.code in bad] == []  # R7214: no reference on a reference, none on a wire
