"""Field case: two documents read one block diagram, the first without a cover and the second with one.
The bug: the second PDF numbers its diagram sheet by the first one's pages. KI-1741, row DIAGRAM-TEXT-BY-DOCUMENT (designer R7335, R7336)."""

import re
from itertools import pairwise
from typing import Any, NamedTuple
lazy from pathlib import Path

import fransys as fr
import pypdfium2
from _field_designs import fc_design, fc_unit
from _model_build_cover import _COVER, SYSTEM_PAGES


class _Open(NamedTuple):
    pass


@fc_unit("demo-cab", title="Cabinet")
def _cabinet(u: Any) -> _Open:
    lamp = u.device("H1", "DEMO-LAMP-24")
    feed = u.device("X1", "DEMO-HSG-4F", interface=True, contacts="DEMO-CRIMP-F")
    cable = u.cable("W1", "DEMO-CBL-4G1.5", length_m=1)
    cable.core(1, feed.x1[1], lamp.lamp[1])
    cable.core(2, feed.x1[2], lamp.lamp[2])
    return _Open()


@fc_unit("demo-line", title="Conveyor line")
def _line(u: Any) -> _Open:
    motors = [u.device(f"M{i}", "DEMO-MOTOR-4KW") for i in range(1, 21)]
    for i, (a, b) in enumerate(pairwise(motors), 1):
        u.cable(f"W{i}", "DEMO-CBL-4G1.5", length_m=1).core(1, a.motor.U, b.motor.U)
    return _Open()


def test_each_pdf_prints_its_own_page_numbers_on_the_cut_markers(tmp_path: Path) -> None:
    d = fc_design("One line")
    d.add(_line, "C1", location=None)
    bare = fr.document("b", "demo-line", pages=(fr.PageKind.BLOCK_DIAGRAM, fr.PageKind.SCHEMATIC))
    covered = fr.document("a", "demo-line", pages=SYSTEM_PAGES, cover=_COVER)
    fr.write(fr.build(d, bare, covered), out_dir=tmp_path / "out", intermediates=tmp_path / "inter")
    for pdf in (tmp_path / "out").glob("*.pdf"):
        texts = [page.get_textpage().get_text_bounded() for page in pypdfium2.PdfDocument(pdf)]
        marked = {n: {int(p) for p in re.findall(r"\bp(\d+):\w+", text)} for n, text in enumerate(texts, 1)}
        cut = {n: named for n, named in marked.items() if named}
        assert len(cut) > 1, pdf.name
        assert all(named <= cut.keys() - {n} for n, named in cut.items()), (pdf.name, cut)


def test_each_pdf_numbers_its_diagram_sheet_by_its_own_pages(tmp_path: Path) -> None:
    d = fc_design("One cabinet")
    d.add(_cabinet, "C1", location=None)
    bare = fr.document("b", "demo-cab", pages=(fr.PageKind.BLOCK_DIAGRAM, fr.PageKind.SCHEMATIC))
    covered = fr.document("a", "demo-cab", pages=SYSTEM_PAGES, cover=_COVER)
    fr.write(fr.build(d, bare, covered), out_dir=tmp_path / "out", intermediates=tmp_path / "inter")
    for pdf in (tmp_path / "out").glob("*.pdf"):
        toc = ((e.get_title(), e.get_dest().get_index()) for e in pypdfium2.PdfDocument(pdf).get_toc())
        sheets = [(int(title.split(":")[0]), index + 1) for title, index in toc if re.fullmatch(r"\d+(: .*)?", title)]
        assert [printed for printed, _ in sheets] == [place for _, place in sheets], pdf.name
