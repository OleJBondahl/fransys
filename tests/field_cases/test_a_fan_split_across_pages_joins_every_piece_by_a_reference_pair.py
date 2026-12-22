"""Field case: a supply terminal chains three phases through a row of starters wider than a page, so the cut falls inside the fan.
KI-495 (R1553, part 0): every piece joins by a reference pair, so no connection is undrawn and a copy has an end per page beyond the hub's."""

from typing import Any, NamedTuple

import fransys as fr
import pytest
from _factory import salted
from _model_build_cover import cabinet_document
from fransys.colours import BK, BN, GY

from fransys_layout.core import cut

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


def _built(copied: list[tuple[int, int]], patch: pytest.MonkeyPatch) -> Any:
    """Build the cabinet; `copied` holds (ends, pages beyond the hub's) for each copy reference of the last plan."""
    plan = cut.copies

    def spy(flow: Any, where: Any, copyable: Any, keys: Any) -> list[Any]:
        refs = plan(flow, where, copyable, keys)
        copied.clear()
        for ref in refs:
            fan = next(f for f in flow.fans if ref.net in f.nets)
            attached = (*fan.drivers, *fan.legs)
            pages = {where[n] for a in attached if a.net == ref.net and (n := a.column or a.pin.sym) in where}
            hub = next(a.column for a in attached if a.pin.sym == fan.hub)
            copied.append((len(ref.ends), len(pages - {where[hub or ""]})))
        return refs

    d = fr.design("demo_parts", location="EXT")
    d.location("EXT", "External")
    cab = d.add(_cabinet, "U1", location=None)
    patch.setattr(cut, "copies", spy)
    return fr.build(d, cabinet_document(cab))


@pytest.fixture
def split(monkeypatch: pytest.MonkeyPatch, salt: str) -> tuple[Any, list[tuple[int, int]]]:
    """The salted build's findings and its last copy plan: the shared build the CPU cap does not charge (R4990)."""
    copied: list[tuple[int, int]] = []
    with salted(salt):
        return _built(copied, monkeypatch).findings, copied


@pytest.mark.rule("WHERE-WIRED")
@pytest.mark.parametrize("salt", ["-", "a", "b", "c", "d", "e"])
def test_a_split_fan_has_a_copy_end_on_every_page_beyond_the_hubs_and_no_connection_undrawn(split: tuple[Any, list[tuple[int, int]]]) -> None:
    """KI-495: a copy per phase conductor (WHERE-WIRED, R6259), an end per page beyond the hub's; CONNECTION_NOT_DRAWN is 0 at every salt.

    REFERENCE_UNPLACED is 0 (KI-604 closed); LABEL_NO_ROOM is 0 too (STRIP-TAG-ONCE: a run's tag is one annex).
    """
    findings, copied = split
    assert not [f.message for f in findings if f.severity.name == "ERROR"], "the drawing must be made for the check to mean anything"
    assert [f.code for f in findings if f.code in {"CONNECTION_NOT_DRAWN", "DANGLING_WIRE_END", "REFERENCE_UNPLACED", "LABEL_NO_ROOM"}] == []
    assert len(copied) == 3
    assert all(ends == pages >= 1 for ends, pages in copied)  # the cut fell inside the fan
