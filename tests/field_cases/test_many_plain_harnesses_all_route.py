"""Field case: three plain harnesses on one harness drawing, each a cable between two boundary plugs of a unit.
The bug: core 1 of the third harness got CONNECTION_NOT_DRAWN, so its wire was missing from the drawing.
Fixed by layout-0088 (amended), the unit's outline title keeps clear of every port's first outward step."""

from typing import TYPE_CHECKING, NamedTuple

import fransys as fr
import pytest
from _field_designs import fc_design
from _model_build_cover import CABINET_PAGES, SYSTEM_PAGES

if TYPE_CHECKING:
    from pathlib import Path


class _Open(NamedTuple):
    """A unit with no boundary device to hand back."""


_PLUG = "DEMO-CONN-2P"
_CABLE = "DEMO-CBL-4G1.5"
_BAD_CODES = {"CONNECTION_NOT_DRAWN"}


def _build(title: str, count: int, cover_dir: Path) -> fr.BuildResult:
    """A unit of `count` plain harnesses (a 2-core cable between two plugs, pin i to pin i)."""

    @fr.unit(
        "demo",
        revision=1,
        interface_version=1,
        title=title,
        number="D-1",
        date="2026-10-02",
        text="First issue",
        by="XX",
    )
    def harnesses(u: fr.Design) -> _Open:
        for n in range(1, count + 1):
            loc = u.location(f"L{n}", f"Loc {n}")
            near = u.device(None, _PLUG, name=f"P1_{n}", location=loc, interface=True)
            far = u.device(None, _PLUG, name=f"P2_{n}", location=loc, interface=True)
            cable = u.cable(f"W{n}", _CABLE, length_m=3, location=loc)
            for pin in (1, 2):
                cable.core(pin, near.x1[pin], far.x1[pin])
        return _Open()

    d = fc_design("Demo plant", customer="Demo Co", author="d", date="2026-01-01", text="first", created="AB")
    unit = d.add(harnesses, "DEMO")
    cover = cover_dir / "cover.md"
    cover.write_text("# Harnesses\n", encoding="utf-8")
    doc = fr.document("system", None, pages=SYSTEM_PAGES, cover=cover)
    return fr.build(d, doc, fr.document("unit", unit, pages=CABINET_PAGES, cover=cover))


@pytest.fixture(scope="module", params=["Demo", "D"])
def built(request: pytest.FixtureRequest, tmp_path_factory: pytest.TempPathFactory) -> fr.BuildResult:
    return _build(request.param, 3, tmp_path_factory.mktemp("harnesses"))


def test_three_plain_harnesses_route_every_core(built: fr.BuildResult) -> None:
    """The wide title "Demo" reaches the first port's exit; the one-letter "D" never did."""
    assert {f.code for f in fr.check(built) if f.code in _BAD_CODES} == set()
