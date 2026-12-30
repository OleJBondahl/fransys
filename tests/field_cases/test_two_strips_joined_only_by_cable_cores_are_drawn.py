"""Two terminal strips joined only by cable cores gave an ERROR and no drawing set: the upper terminal turns to its cable
and the core keeps the authored pin, which no wire leaves. A cable name reads the pin its wire leaves (R7503)."""

from typing import NamedTuple

import fransys as fr
import pytest
from _names_on_cores import off_their_cores

SCREENED = "DEMO-CBL-2X2X0.75-SP"


class Case(NamedTuple):
    cores: int = 2
    cables: int = 1
    name: str = "W1"
    part: str = "DEMO-TB-2.5"
    two_locations: bool = False
    wired: str = ""  # the strips whose outer sides are wired to a coil: "a", "b" or "ab"
    outer: bool = False  # the cores leave X1 by its outer sides


def build(case: Case) -> fr.BuildResult:
    d = fr.design("demo_parts")
    d.project(title="Cable joined strips", number="P-1", customer="Example Co", revision=1, author="XX")
    d.revision(1, date="2026-01-01", text="first", created="AB")
    at_a, at_b = (d.location("A", "cabinet"), d.location("B", "box")) if case.two_locations else (..., ...)
    x1 = d.terminal_strip("X1", case.part, case.cores, location=at_a)
    x2 = d.terminal_strip("X2", case.part, case.cores, location=at_b)
    per = case.cores // case.cables
    for k in range(case.cables):
        cable = d.cable(f"W{k + 1}" if k else case.name, SCREENED, length_m=1)
        for i in range(per):
            a = x1[k * per + i + 1]
            cable.core(i + 1, a.outer if case.outer else a.inner, x2[k * per + i + 1].inner)
    for side, strip, tag in (("a", x1, "K5"), ("b", x2, "K6")):
        if side in case.wired:
            coil = d.device(tag, "DEMO-RLY-4CO-24").coil
            for i in range(case.cores):
                fr.series(strip[i + 1].outer, coil.terminals[i % 2])
    return fr.build(d, fr.document("system", None, pages=(fr.PageKind.SCHEMATIC,)))


CASES = {
    "one core": Case(cores=1),
    "two cores": Case(),
    "four cores": Case(cores=4),
    "two cables": Case(cores=4, cables=2),
    "long name": Case(name="W123456789012345"),
    "two locations": Case(two_locations=True),
    "earth strips": Case(part="DEMO-TB-PE-2.5"),
    "first strip wired": Case(wired="a"),
    "second strip wired": Case(wired="b"),
    "both strips wired": Case(wired="ab"),
    "outer to inner": Case(outer=True),
}


@pytest.mark.parametrize("case", list(CASES.values()), ids=list(CASES))
def test_cable_joined_strips_are_drawn_with_each_cable_named(case: Case) -> None:
    result = build(case)
    assert [f.code for f in result.findings if f.severity is fr.Severity.ERROR] == []
    drawn = "".join(result.page_svgs.values())
    for k in range(case.cables):
        assert f"-{f'W{k + 1}' if k else case.name}<" in drawn
    assert not [*off_their_cores(result.model, result.drawings)]
