"""VALUE-TEXT on the compiled page: the tag's two lines stand stacked, never run into one line (R4190)."""

import re
import tempfile
from pathlib import Path

import fransys as fr
import pytest
from _model_build_cover import CABINET_PAGES
from fransys.colours import BU
from fransys_el import style
from fransys_render import svg

import electrical_symbols
from fransys_model.layout import Page, layout_of, sheet_format_of


def _page_svg() -> str:
    d = fr.design("demo_parts", location="C1")
    cab = d.location("C1", "Cabinet")
    resistor = d.device("R1", "DEMO-RES-10K")
    relay = d.device("K1", "DEMO-RLY-2CO-24")
    fr.series(resistor.resistor[1], relay.coil.A1, wire=(BU, 0.5))
    fr.series(resistor.resistor[2], relay.coil.A2, wire=(BU, 0.5))
    cover = Path(tempfile.mkdtemp()) / "cover.md"
    cover.write_text("# Cabinet\n", encoding="utf-8")
    result = fr.build(d, fr.document("cab", cab, pages=CABINET_PAGES, cover=cover))
    ((page, drawing),) = result.drawings.items()
    sheet = sheet_format_of(result.model, layout_of(result.model, Page)[page].sheet_format)
    mm = (sheet.width_mm, sheet.height_mm, sheet.content_x_mm, sheet.content_y_mm)
    return svg(drawing, electrical_symbols.LIBRARY, style(electrical_symbols.LIBRARY, muted="grey"), sheet_mm=mm)


@pytest.mark.rule("VALUE-TEXT")
def test_the_tags_value_stands_under_its_designation_on_the_page() -> None:
    page = _page_svg()
    spots = {name: re.findall(rf'<text [^>]*?x="([\d.]+)" y="([\d.]+)"[^>]*>{name}</text>', page) for name in ("-R1", "10k")}
    assert all(len(found) == 1 for found in spots.values()), "each line is its own text"
    assert spots["-R1"] != spots["10k"]
    assert re.search(r"-R1\s+10k", page) is None
    assert 'data-designation="-R1"' in page  # R6867: the designation, never the tag's value line
    assert "<title>-R1</title>" in page
