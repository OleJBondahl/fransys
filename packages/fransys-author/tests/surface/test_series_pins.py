"""A series of bare pins writes the records `d.detail.wire` wrote (API-022 A7), at any position (W2)."""

from typing import Any

import fransys as fr
import fransys_parts
import pytest
from fransys_author import AuthorError
from fransys_author.surface import Design, design

from fransys_model.vocab import Conductor, WireFacet, WireRowHint

_ROWS = "RD BK GNYE BN BK GY BU WH WH WH WH"  # DEFAULT_ROWS in order (WM1)
# Recorded from main (detail.wire at 7257c3f06) before the call was deleted: (record, ends, colours, cross_section).
_OLD = {
    "pair": [("facet", "H1.1-X1.1", "BK", "0.75"), ("wire", "H1.1-X1.1", None, None)],
    "chain_size": [
        ("hint", "H1.1-H2.1", _ROWS, "0.75"),
        ("hint", "H1.1-X1.1", _ROWS, "0.75"),
        ("wire", "H1.1-H2.1", None, None),
        ("wire", "H1.1-X1.1", None, None),
    ],
    "bare": [("hint", "H1.2-X1.2", _ROWS, "None"), ("wire", "H1.2-X1.2", None, None)],
}
_CALLS = {
    "pair": ((("X1", "1"), ("H1", "1")), ("BK", 0.75)),
    "chain_size": ((("X1", "1"), ("H1", "1"), ("H2", "1")), 0.75),
    "bare": ((("X1", "2"), ("H1", "2")), None),
}


def _devices() -> tuple[Design, Any, Any, Any]:
    d = design(fransys_parts.load("demo_parts"))
    return d, d.device("X1", "DEMO-CONN-2P"), d.device("H1", "DEMO-LAMP-24"), d.device("H2", "DEMO-LAMP-24")


def _ends(key: tuple[str, ...]) -> str:
    return "-".join(f"{end.split('/')[0][2:]}.{end.rsplit(':', 1)[1]}" for end in key[1:3])


def _records(d: Design) -> list[tuple[str, str, str | None, str | None]]:
    d.draft()  # the row hints are written when the draft is read
    found = []
    for r in d._engine._design._draft._records.values():
        if isinstance(r, Conductor):
            found.append(("wire", _ends(r.key), None, None))
        elif isinstance(r, WireFacet):
            found.append(("facet", _ends(r.key), r.colour, str(r.cross_section_mm2)))
        elif isinstance(r, WireRowHint):
            found.append(("hint", _ends(r.key), " ".join(s.colour for s in r.rows.values()), str(r.cross_section_mm2)))
    return sorted(found, key=repr)


@pytest.mark.parametrize("case", sorted(_OLD))
def test_a_pin_only_series_writes_the_records_detail_wire_wrote(case: str) -> None:
    d, *devices = _devices()
    pins, wire = _CALLS[case]
    x1, h1, h2 = devices
    by_name = {"X1": x1.x1, "H1": h1.lamp, "H2": h2.lamp}
    fr.series(*(by_name[name][int(pin)] for name, pin in pins), wire=wire)
    assert _records(d) == _OLD[case]


def test_a_pin_in_the_middle_is_a_node_both_hops_land_on() -> None:
    d, j, h, g = _devices()
    fr.series(j.x1[1], h.lamp[1], g.lamp[1], wire=0.75)
    assert {r[1] for r in _records(d) if r[0] == "wire"} == {"H1.1-X1.1", "H1.1-H2.1"}


def test_a_middle_pin_tuple_of_the_wrong_width_is_refused_with_the_count() -> None:
    _, j, h, g = _devices()
    with pytest.raises(AuthorError, match=r"leaves with 1 pole .* takes 2 poles"):
        fr.series(j.x1[1], (h.lamp[1], h.lamp[2]), g.lamp[1], wire=0.75)


def test_a_wire_carries_the_function_block_it_was_written_in() -> None:
    """model-0442: `Conductor.block` is the `d.group` block of the call, none outside one."""
    d, j1, h1, h2 = _devices()
    with d.group("B", "Load") as block:
        fr.series(j1.x1[1], h1.lamp[1], wire=0.75)
    fr.series(j1.x1[2], h2.lamp[1], wire=0.75)
    blocks = {c.block for c in d.draft().records() if isinstance(c, Conductor) and c.kind.value == "wire"}
    assert blocks == {block.id, None}


def test_a_link_wire_writes_one_link_of_its_kind_and_no_wire() -> None:
    """Can-fail: reading `wire=fr.BUSBAR` as `MOUNT` fails the kind assert."""
    from fransys_author import surface

    from fransys_model.vocab import ConductorKind

    d, j1, h1, _ = _devices()
    fr.series(j1.x1[1], h1.lamp[1], wire=surface.BUSBAR)
    (conductor,) = (r for r in d._engine._design._draft._records.values() if isinstance(r, Conductor))
    assert conductor.kind is ConductorKind.BUSBAR
    assert not any(isinstance(r, WireFacet | WireRowHint) for r in d._engine._design._draft._records.values())


def test_a_wire_of_another_conductor_kind_is_refused() -> None:
    from fransys_model.vocab import ConductorKind

    _, j1, h1, _ = _devices()
    with pytest.raises(AuthorError, match=r"fr\.BUSBAR"):
        fr.series(j1.x1[1], h1.lamp[1], wire=ConductorKind.MOUNT)


def test_a_series_naming_one_terminal_twice_is_refused_naming_the_fix(lib: Any) -> None:
    d = design(lib, location="C1")
    a, b, c = (getattr(d.device(f"A{i}", "TEST-PSU-24V").out, "+") for i in range(3))
    for call in ((a, b, a), (a, b, c, a)):
        with pytest.raises(AuthorError, match=r"stands twice in fr\.series\(.*name each terminal once"):
            fr.series(*call)
    fr.series(a, b)
    fr.series(b, c)
