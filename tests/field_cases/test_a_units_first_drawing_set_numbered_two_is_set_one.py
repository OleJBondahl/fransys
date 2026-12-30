"""Field case: a container unit holds a cabinet unit, and the document numbers the drawing sets design-wide, so the cabinet's set is 2.
The bug: the PDF's sheet text said p1.1, but the render check and the derived reference text printed the design-wide p2.1.
Fixed by model-0436: every printed page text is the page's place in its PDF, `pdf_page`."""

import tempfile
from pathlib import Path
from typing import TYPE_CHECKING, Any

import fransys as fr
import pytest
from _drawn_pages import drawn_pages
from _expected_codes import expect_codes
from _model_build_cover import CABINET_PAGES
from test_a_unit_boundary_port_wired_inside_and_out import _supply_cab

from fransys_model.derive.page_reference_text import page_reference_text, pdf_page
from fransys_model.layout import DrawingSet, Page, layout_of

if TYPE_CHECKING:
    from fransys_model.kernel import Model

_UNIT: dict[str, Any] = {
    "revision": 1,
    "interface_version": 1,
    "date": "2026-01-01",
    "text": "first",
    "by": "AB",
}


def _built(*, container: bool = True) -> Model:
    @fr.unit("demo-container", **_UNIT)
    def box(c: Any) -> Any:
        io = c.add(_supply_cab, "U1")
        lamp = c.device("H1", "DEMO-LAMP-24")
        fr.series(lamp.lamp[1], getattr(io.T1.output, "+"), wire=("WH", 0.5))
        fr.series(lamp.lamp[2], getattr(io.T1.output, "-"), wire=("WH", 0.5))
        return io

    d = fr.design("demo_parts")
    d.add(box, "C1", location=None)
    root = Path(tempfile.mkdtemp())
    (root / "c.md").write_text("# c\n", encoding="utf-8")
    cover = fr.document("demo-container", "demo-container", pages=CABINET_PAGES, cover=root / "c.md")
    inner = fr.document("demo-supply-cab", "demo-supply-cab", pages=CABINET_PAGES, cover=root / "c.md")
    result = fr.build(d, *([cover] if container else []), inner)  # its own document: one printer per set (R331)
    if not container:
        expect_codes(result, "UNPRINTED_SET")  # the container's own set
    return result.model


def _inner_page(model: Model) -> Page:
    sets = layout_of(model, DrawingSet)
    (page,) = (p for p in layout_of(model, Page).values() if sets[p.drawing_set].number == 2)
    return page


def test_a_units_first_set_numbered_two_is_named_set_one_everywhere() -> None:
    model = _built()
    page = _inner_page(model)
    assert page_reference_text(model, None, page) == f"p{pdf_page(model, None, page)}"


@pytest.mark.rule("VIEW")
def test_a_conductor_leaving_the_documents_unit_ends_in_a_stub_naming_the_far_end_and_no_page() -> None:
    model = _built(container=False)
    shown = {text for d in drawn_pages(model).values() for one in d.symbols for _, text in one.slots}
    assert {"→ -C1-H1:1", "→ -C1-H1:2"} <= shown  # a page would follow on a second line
