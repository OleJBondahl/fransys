"""Field case (R7552): boards chained plug to plug under a unit title wider than its connector. A header's frame met the next
pair's plug (OUTLINE_NO_ROOM) in the one row the pairs shared; the row now opens with fewer pairs."""

import itertools
from typing import NamedTuple

import fransys as fr
import pytest
from _drawn_pages import drawn_pages
from _model_build_cover import unit_document
from fransys.colours import BU, WH


class _Ctl(NamedTuple):
    x: tuple[fr.Device, ...]


def _cabinet(boards: int, ground: str) -> fr.Design:
    @fr.unit("demo-control-control-control-board", revision=1, interface_version=1, date="2026-01-01", text="Board", by="XX")
    def ctl(u):
        return _Ctl(tuple(u.device(f"J{i}", "DEMO-HSG-4M", interface=True) for i in (1, 2)))

    @fr.unit("cabinet", revision=1, interface_version=1, date="2026-01-01", text="Cabinet", by="XX")
    def body(u):
        plugs = []
        for s in range(1, boards + 1):
            with u.group(f"S{s}", f"String {s}"):
                headers = u.add(ctl, f"B{s}").x
                plugs.append([u.device(f"X{s}{i}", "DEMO-HSG-4F") for i in (1, 2)])
                for plug, header in zip(plugs[-1], headers, strict=True):
                    fr.mate(plug, header)
        zero = u.dc_supply("24VDC", u.device("G1", "DEMO-PSU-24")).minus if ground == "supply" else None
        for a, b in itertools.pairwise(plugs):
            for pin in (1, 3):
                fr.series(a[1].x1[pin], b[0].x1[pin], wire=(WH, 0.5))
            for plug in (a[1], b[0]):
                fr.earth(plug.x1[2]) if zero is None else fr.series(plug.x1[2], zero, wire=(BU, 0.5))
        return _Ctl(())

    design = fr.design("demo_parts")
    design.add(body, "U1")
    return design


@pytest.mark.rule("UNIT-OUTLINE")
@pytest.mark.parametrize(("boards", "ground"), [(4, "earth"), (4, "supply")])
def test_every_board_of_a_plugged_chain_is_drawn_in_a_titled_frame(boards, ground):
    built = fr.build(_cabinet(boards, ground), unit_document("cabinet"))
    assert [f.code for f in built.findings if f.severity is not fr.Severity.INFO] == []
    titles = [o.label.text for d in drawn_pages(built.model).values() for o in d.outlines if o.label]
    assert len({title.split()[0] for title in titles}) == boards, titles  # one designation per board
