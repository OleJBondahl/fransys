"""Field case FNW-SPARE (KI-585): an item of two connector functions, one of them declared `unused=` that the interface does not hold.
The bug: the declared function was reported FUNCTION_NOT_WIRED (WARNING) though its remedy, `unused=`, was applied.
Fixed by model-0420 (designer R1528); since CBR-1 both functions are one box, the declared one drawn open in it, named by no finding (R5406)."""

from typing import Any, NamedTuple

import fransys as fr
from _model_build_cover import unit_document


class _Io(NamedTuple):
    pass


def _built(*, declared: bool, interface: Any = ("x1",)) -> fr.BuildResult:
    @fr.unit("io", revision=1, interface_version=1, date="2026-11-01", text="x", by="AB")
    def unit(u: Any) -> _Io:
        board = u.device("B1", "DEMO-PCB-IO")
        u.device("A1", "DEMO-IO-2X", parent=board, interface=interface, unused=("x2",) if declared else False)
        return _Io()

    d = fr.design("demo_parts")
    d.add(unit, "U1")
    return fr.build(d, unit_document("io"))


def _drawn_functions(result: fr.BuildResult) -> set[str]:
    """The names of the functions whose pins a drawn symbol holds."""
    tables: Any = result.model.tables
    named = {pid.value: tables["function"][p.function].name for pid, p in tables["port"].items()}
    return {named[port] for drawing in result.drawings.values() for s in drawing.symbols for port in s.ports}


def _about_x2(result: fr.BuildResult) -> list[str]:
    return [f.code for f in result.findings if f.code in {"FUNCTION_NOT_WIRED", "SPARE_FUNCTIONS"}]


def test_a_declared_unused_member_of_a_connector_box_is_drawn_open_and_named_by_no_finding() -> None:
    result = _built(declared=True)
    assert {"x1", "x2"} <= _drawn_functions(result)
    assert _about_x2(result) == []


def test_the_undeclared_member_is_drawn_open_the_same_way() -> None:
    result = _built(declared=False)
    assert {"x1", "x2"} <= _drawn_functions(result)
    assert _about_x2(result) == []


def test_a_declared_unused_member_of_a_unit_alone_is_drawn_open_too() -> None:
    result = _built(declared=True, interface=True)
    assert {"x1", "x2"} <= _drawn_functions(result)
    assert _about_x2(result) == []
