"""Field case: cables of different parts and a harness on one SYSTEM document.
The bug (R7468): each part took a page of its own, and a harness of single wires came after every cable."""

from typing import TYPE_CHECKING

import fransys as fr
import pypdfium2 as pdfium
import pytest
from _model_build_cover import SYSTEM_PAGES
from fransys.colours import RD

if TYPE_CHECKING:
    from collections.abc import Callable
    from pathlib import Path
    from typing import Any


def _lefts(page: pdfium.PdfPage, word: str) -> list[tuple[float, float]]:
    """(left, top) in points of every whole-word `word` on `page`, left to right."""
    text = page.get_textpage()
    search, found = text.search(word, match_case=True, match_whole_word=True), []
    while hit := search.get_next():
        box = text.get_charbox(hit[0])
        found.append((float(box[0]), float(box[3])))
    return sorted(found)


def _cable_page(build: Callable[[fr.Design, fr.Location], None], tmp_path: Path) -> Any:
    """The one page of the written document titled "Harness drawing"."""
    cover = tmp_path / "cover.md"
    cover.write_text("# Cover\n", encoding="utf-8")
    d = fr.design("demo_parts")
    d.project(title="Plant", number="P-1", customer="C", author="A", revision=1)
    d.revision(1, date="2026-12-01", text="first", created="AB")
    build(d, d.location("F1", "Field"))
    fr.write(fr.build(d, fr.document("system", None, pages=SYSTEM_PAGES, cover=cover)), tmp_path / "out")
    pdf = pdfium.PdfDocument(next((tmp_path / "out").glob("*.pdf")))
    texts = [(page, page.get_textpage().get_text_range()) for page in pdf]
    (page,) = [page for page, text in texts if "Harness drawing" in text and "Title Page" not in text]
    return page


def _four(d: fr.Design, field: fr.Location) -> None:
    """W1 and W10 of one part, W2 of another, and the harness W3 with its own cable."""
    lamps = [d.device(f"P{n}", "DEMO-LAMP-24", location=field) for n in range(1, 9)]
    harness = d.harness("W3")
    cables = [
        d.cable("W1", "DEMO-CBL-3X0.34", location=field),
        d.cable("W10", "DEMO-CBL-3X0.34", location=field),
        d.cable("W2", "DEMO-CBL-8G0.75", location=field),
        d.cable("W4", "DEMO-CBL-3X0.34", parent=harness, location=field),
    ]
    for cable, near, far in zip(cables, lamps[::2], lamps[1::2], strict=True):
        cable.core(1, near.lamp[1], far.lamp[1])


def test_every_block_stands_in_one_row_in_designation_order_under_its_part_line(tmp_path: Path) -> None:
    page = _cable_page(_four, tmp_path)
    parts = [at for mpn in ("DEMO-CBL-3X0.34,", "DEMO-CBL-8G0.75,") for at in _lefts(page, mpn)]
    captions = sorted([*parts, *_lefts(page, "No part number")])
    assert len(captions) == 4
    assert [top for _, top in captions] == pytest.approx([captions[0][1]] * 4, abs=0.5)
    ends = [*(left for left, _ in captions[1:]), float("inf")]
    for (left, top), end, name in zip(captions, ends, ("-W1", "-W2", "-W3", "-W10"), strict=True):
        assert [at for at in _lefts(page, name) if left <= at[0] < end and at[1] < top], f"{name} is not under its part line"


def _wires_then_cable(d: fr.Design, field: fr.Location) -> None:
    a, b = d.device("A", "DEMO-IO-CLAMPS", location=field), d.device("B", "DEMO-IO-CLAMPS", location=field)
    harness = d.harness("W1")
    plugs = [d.device(f"P{n}", "DEMO-HSG-4F", parent=harness, contacts="DEMO-CRIMP-F") for n in (1, 2)]
    fr.series(plugs[0].x1[1], plugs[1].x1[1], wire=(RD, 0.5))
    d.cable("W2", "DEMO-CBL-3X0.34", location=field).core(1, a.x1[1], b.x1[1])


def test_a_harness_of_single_wires_stands_left_of_a_later_cable(tmp_path: Path) -> None:
    page = _cable_page(_wires_then_cable, tmp_path)
    ((bare, _),), ((part, _),) = _lefts(page, "No part number"), _lefts(page, "DEMO-CBL-3X0.34,")
    assert bare < part


def _six(d: fr.Design, field: fr.Location) -> None:
    a, b = d.device("A", "DEMO-IO-CLAMPS", location=field), d.device("B", "DEMO-IO-CLAMPS", location=field)
    for n in range(1, 7):
        d.cable(f"W{n}", "DEMO-CBL-3X0.34", location=field).core(1, a.x1[n], b.x1[n])


def test_a_full_row_is_followed_by_a_row_below_on_the_same_page(tmp_path: Path) -> None:
    page = _cable_page(_six, tmp_path)
    captions = _lefts(page, "DEMO-CBL-3X0.34,")
    assert (len(captions), len({round(top) for _, top in captions})) == (6, 2)
    for n in range(1, 7):
        ((left, top),) = _lefts(page, f"-W{n}")
        assert [at for at in captions if at[1] > top and left - 30 < at[0] <= left], f"-W{n} has no part line above it"
