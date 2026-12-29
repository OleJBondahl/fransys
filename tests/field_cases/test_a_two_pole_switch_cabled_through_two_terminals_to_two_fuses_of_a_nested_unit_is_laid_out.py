"""Field case: a two-pole switch feeds two strip terminals, each cabled on its own core to a fuse of a nested unit whose far fuse pins are unused.
The bug (v0.23.70 and on): the unit's set is not laid out; stub_table has no 2-line row for the core's pole-bundle stub.
Fixed by designer R5959: the core's `stub_bundles` sizes stub_table rows at layout and writer alike (TRACE-STUB-TABLE-BUNDLE-1218)."""

from typing import NamedTuple

import fransys as fr
import pytest
from _field_designs import assert_every_connection_drawn
from _model_build_cover import CABINET_PAGES, subject_name


class _Io(NamedTuple):
    F1: fr.Device
    F2: fr.Device


def _build(tmp_path, mode: str) -> fr.BuildResult:
    """`bundle` is the bug; controls: `filled` wires the far fuse pins, `singlepole` feeds X1:2 from a second switch, `onesym` uses F1 only."""

    @fr.unit("demo-fuses", revision=1, interface_version=1, date="2026-01-01", text="First issue", by="XX")
    def fuses(u):
        f1, f2 = (u.device(f"F{k}", "DEMO-FUSE-HOLDER-PCB", interface=True) for k in (1, 2))
        if mode == "filled":
            x9 = u.terminal_strip("X9", "DEMO-TB-2.5", 2)
            fr.series(f1.element[2], x9[1].inner, wire=("BK", 1.5))
            fr.series(f2.element[2], x9[2].inner, wire=("BK", 1.5))
        return _Io(f1, f2)

    d = fr.design("demo_parts", location="R1")
    f1, f2 = d.add(fuses, "U1")
    x1, q1 = d.terminal_strip("X1", "DEMO-TB-2.5", 2), d.device("Q1", "DEMO-SWITCH-DC-2P")
    fr.series(x1[1].inner, q1.main[2], wire=("BK", 1.5))
    fr.series(x1[2].inner, (d.device("Q2", "DEMO-SWITCH-DC-2P") if mode == "singlepole" else q1).main[4], wire=("BK", 1.5))
    d.cable("W1", "DEMO-CBL-3X0.34", length_m=10).core(1, x1[1].outer, f1.element[1])
    d.cable("W2", "DEMO-CBL-3X0.34", length_m=10).core(1, x1[2].outer, f1.element[2] if mode == "onesym" else f2.element[1])
    if mode != "filled":
        d.unused(*((f2,) if mode == "onesym" else (f1.element[2], f2.element[2])))
    (tmp_path / "cover.md").write_text("# Cabinet\n", encoding="utf-8")
    docs = (fr.document(subject_name(s), s, pages=CABINET_PAGES, cover=tmp_path / "cover.md") for s in ("demo-fuses", d.location("R1", "Room")))
    return fr.build(d, *docs)


def test_a_two_pole_switch_cabled_through_two_terminals_to_two_fuses_of_a_nested_unit_is_laid_out(tmp_path) -> None:
    result = _build(tmp_path, "bundle")
    assert [f.code for f in result.findings if f.severity is fr.Severity.ERROR] == []
    assert_every_connection_drawn(result)


@pytest.mark.parametrize("mode", ["filled", "singlepole", "onesym"])
def test_the_controls_are_laid_out(tmp_path, mode: str) -> None:
    result = _build(tmp_path, mode)
    assert [f.code for f in result.findings if f.severity is fr.Severity.ERROR] == []
    assert_every_connection_drawn(result)
