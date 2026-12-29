"""Field case: a unit instance added at a place, seen on the overview under 'Colour by location'.
The bug: the unit's own box had no location class and drew grey, while the items inside it drew in the place's colour.
Fixed by overview-0006, the box takes the class of `derive.unit_location`, the fact the unit documents print their ends against."""

import json
import re
from typing import Any, NamedTuple

import fransys as fr
import pytest
from _field_designs import fc_design
from _model_build_cover import system_document, unit_document
from fransys.colours import BU

_LOCATION = 3  # the index of the location split in a box's `cls`; `_js_core.SPLIT_AT`


class _Io(NamedTuple):
    out: fr.Run


@fr.unit("demo-cab", revision=1, interface_version=1, date="2026-10-14", text="first", by="AB")
def _cab(u: fr.Design) -> _Io:
    with u.group("SUP", "Supply"):
        x1 = u.terminal_strip("X1", "DEMO-TB-2.5", pe="DEMO-TB-PE-2.5", interface=True)
        out = x1.run("L1", 1)
        lamp = u.device("H1", "DEMO-LAMP-24")
        fr.series(out[1].inner, lamp.lamp[1], wire=(BU, 0.5))
        neutral = u.terminal_strip("X2", "DEMO-TB-2.5")
        fr.series(neutral[1].inner, lamp.lamp[2], wire=(BU, 0.5))
    return _Io(out)


@pytest.fixture(scope="module")
def built(tmp_path_factory) -> tuple[Any, dict[str, Any]]:
    d = fc_design("FC", location="ER")
    er = d.location("ER", "Electrical room")
    fld = d.location("FLD", "Field")
    unit = d.add(_cab, "PC", location=er)
    with d.group("OUT", "Outside"):
        lamp = d.device("H8", "DEMO-LAMP-24", location=fld)
        neutral = d.terminal_strip("X9", "DEMO-TB-2.5", location=fld)
        fr.series(neutral[1].inner, lamp.lamp[2], wire=(BU, 0.5))
        d.cable("W1", "DEMO-CBL-4G1.5", length_m=10).core(1, lamp.lamp[1], unit.out[1])
    built = fr.build(d, system_document(), unit_document(unit))
    written = fr.write(built, tmp_path_factory.mktemp("out"))
    page = next(p for p in written if p.name.endswith("overview.html")).read_text()
    block = re.search(r'id="overview-data">(.*?)</script>', page, re.DOTALL)
    assert block is not None
    return built.model, json.loads(block.group(1))


@pytest.fixture(scope="module")
def boxes(built) -> list[dict[str, Any]]:
    _, data = built
    return [box for view in data["views"] for box in view["boxes"]]


def _location_class(boxes: list[dict[str, Any]], first_line: str) -> Any:
    return next(b for b in boxes if b["lines"][0] == first_line)["cls"][_LOCATION]


def test_the_unit_box_takes_the_colour_of_its_place(boxes) -> None:
    assert _location_class(boxes, "+ER-PC") is not None
    assert _location_class(boxes, "+ER-PC") == _location_class(boxes, "-H1")


def test_the_lamp_in_the_other_place_has_another_class(boxes) -> None:
    assert _location_class(boxes, "+FLD-H8") != _location_class(boxes, "-H1")
