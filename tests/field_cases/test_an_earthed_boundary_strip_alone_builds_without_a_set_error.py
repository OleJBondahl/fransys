"""Field case: SET_WITHOUT_PAGE ERROR on a unit of only interface terminal strips, a PE terminal earthed by `fr.earth`."""

from typing import Any, NamedTuple
lazy from pathlib import Path

import fransys as fr
import pytest


class _Io(NamedTuple):
    x1: Any
    x2: Any


def _unit(variant: str) -> Any:
    @fr.unit("box", revision=1, interface_version=1, date="2026-01-01", text="first", by="AB")
    def build(d: Any) -> _Io:
        if variant == "two-earth-calls":
            x1 = d.terminal_strip("X1", "DEMO-TB-2.5", 3, pe="DEMO-TB-PE-2.5", interface=(1, 2, 3))
            pe1 = x1.run("PE", 1)
            x2 = d.terminal_strip("X2", "DEMO-TB-PE-2.5", 2, interface=(1, 2))
            fr.earth(pe1[1])
            fr.earth(x2[1], x2[2])
        elif variant == "parent-earth":
            x1 = d.terminal_strip("X1", "DEMO-TB-2.5", 2, pe="DEMO-TB-PE-2.5", interface=(1, 2))
            x1.run("PE", 1)
            x2 = d.terminal_strip("X2", "DEMO-TB-PE-2.5", 1, interface=(1,))
        else:
            x1 = d.terminal_strip("X1", "DEMO-TB-2.5", 2, pe="DEMO-TB-PE-2.5", interface=(1, 2))
            pe1 = x1.run("PE", 1)
            x2 = d.terminal_strip("X2", "DEMO-TB-2.5", 1, interface=(1,))
            fr.earth(pe1[1])
        return _Io(x1, x2)

    return build


@pytest.mark.parametrize("variant", ["one-earth", "two-earth-calls", "parent-earth"])
def test_an_earthed_boundary_strip_builds_alone_with_no_error(variant: str, tmp_path: Path) -> None:
    d = fr.design("demo_parts")
    u = d.add(_unit(variant), "U1")
    if variant == "parent-earth":
        fr.earth(u.x2[1])
    cover = tmp_path / "cover.md"
    cover.write_text("# Box\n")
    result = fr.build(d, fr.document(fr.DocumentPreset.CABINET_SCHEMATIC, "box", cover=cover))
    assert not [f for f in fr.check(result) if f.severity is fr.Severity.ERROR]
    assert fr.write(result, tmp_path / "out", unit="box")
