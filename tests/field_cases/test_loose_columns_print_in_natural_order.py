"""Field case: loose columns whose designations differ only by a number, such as H10 and H2, print in natural order.
The bug: the columns sorted by their authoring key as plain text, so H10 came before H2 and terminal 10 before terminal 2.
Fixed by layout-0193, the column order calls natural_key over each part of the key, as the pin and function orders do."""

import fransys as fr
from _drawn_pages import drawn_pages
from _factory import folded
from _model_build_cover import unit_document
from fransys.colours import BU


def _build(design: fr.Design) -> fr.BuildResult:
    cabinet = design.location("CAB", "Cabinet")
    return fr.build(design, unit_document(cabinet))


def _left_to_right(built: fr.BuildResult, *tags: str) -> list[str]:
    """The tags among `tags` in the order their first symbols stand across the page."""
    at = {}
    for drawing in drawn_pages(built.model).values():
        for text in drawing.texts:
            tag = text.text.removeprefix("-")
            if tag in tags:
                at.setdefault(tag, text.box.x)
    return sorted(at, key=at.__getitem__)


@folded
def _lamp_build() -> fr.BuildResult:
    d = fr.design("demo_parts", location="CAB")
    with d.group("G", "Group"):
        psu = d.device("T1", "DEMO-PSU-24")
        d.dc_supply("S", psu)
        plus, minus = (d.terminal_strip(name, "DEMO-TB-2.5-TWIN", 4, bridged=True) for name in ("XP", "XN"))
        fr.series(getattr(psu.output, "+"), plus[1].inner, wire=(BU, 0.5))
        fr.series(getattr(psu.output, "-"), minus[1].inner, wire=(BU, 0.5))
        for point, tag in enumerate(("H10", "H1", "H2"), start=2):
            lamp = d.device(tag, "DEMO-LAMP-24")
            fr.series(plus[point].inner, lamp.lamp[1], wire=(BU, 0.5))
            fr.series(minus[point].inner, lamp.lamp[2], wire=(BU, 0.5))
    return _build(d)


@folded
def _terminal_build() -> fr.BuildResult:
    d = fr.design("demo_parts", location="CAB")
    strip = d.terminal_strip("X1", "DEMO-TB-2.5-TWIN", 12)
    prior = strip[12].inner
    for number in (10, 2, 1):
        lamp = d.device(f"P{number}", "DEMO-LAMP-24")
        fr.series(strip[number].inner, lamp.lamp[1], wire=("WH", 0.75))
        fr.series(prior, lamp.lamp[2], wire=("WH", 0.75))
        prior = lamp.lamp[2]
    return _build(d)


def test_loose_lamp_columns_run_h1_h2_h10() -> None:
    assert _left_to_right(_lamp_build(), "H1", "H2", "H10") == ["H1", "H2", "H10"]


def test_terminal_columns_run_1_2_10() -> None:
    assert _left_to_right(_terminal_build(), "P1", "P2", "P10") == ["P1", "P2", "P10"]
