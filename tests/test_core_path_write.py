"""`fr.write` draws the schematic pages from the core's `Drawing` (SW5)."""

from pathlib import Path
from xml.etree import ElementTree as ET

import fransys as fr
import pytest
from _card_case import card_case_drafts, lamps_drafts
from fransys import pipeline
from gate_scan import load_module

from fransys_model.kernel import Severity, render_id
from fransys_model.vocab import functions, terminals
from fransys_model.vocab.tables import aspect_nodes, items

ROOT = Path(__file__).resolve().parents[1]


def test_a_core_path_build_writes_a_pdf_and_no_error(tmp_path: Path) -> None:
    result = fr.build(*lamps_drafts())
    written = fr.write(result, tmp_path / "out", intermediates=tmp_path / "mid")
    assert [p for p in written if p.suffix == ".pdf"]
    assert not [f for f in fr.check(result) if f.severity is Severity.ERROR]


def test_the_core_path_page_svg_is_the_drawing_of_the_records() -> None:
    result = fr.build(*lamps_drafts())
    (svg,) = pipeline._result_svgs(result).values()
    assert svg.startswith("<svg")
    # the content-box group, the two coils (render-0027) and their two wire markings
    assert len(ET.fromstring(svg).findall(".//{*}g[@transform]")) == 5  # noqa: S314 - this build's own page SVG


def test_a_core_path_card_writes_a_pdf(tmp_path: Path) -> None:
    result = fr.build(*card_case_drafts(16))
    assert [p for p in fr.write(result, tmp_path / "out") if p.suffix == ".pdf"]


def test_the_lamps_build_shows_no_out_of_page() -> None:
    codes = {f.code for f in fr.build(*lamps_drafts()).findings}
    assert "OUT_OF_PAGE" not in codes


def _identities(result: fr.BuildResult) -> list[dict[str, str]]:
    """The attributes of every element of every page that carries a `data-*` value."""
    roots = (ET.fromstring(page) for page in pipeline._result_svgs(result).values())  # noqa: S314 - this build's own page SVG
    return [e.attrib for root in roots for e in root.iter() if any(k.startswith("data-") for k in e.attrib)]


@pytest.mark.rule("SVG-IDENTITY")
def test_every_model_id_on_the_demo_pages_names_a_record() -> None:
    result = fr.build(*load_module("demo_skid_svg_identity", ROOT / "examples/demo-skid/skid.py").design())
    found = _identities(result)
    tables = {"data-function": functions, "data-item": items, "data-port": terminals, "data-group": aspect_nodes}
    for name, table in tables.items():
        values = {e[name] for e in found if name in e}
        assert values, name
        assert values <= {render_id(i) for i in table(result.model)}, name
    assert all("data-item" in e for e in found if "data-function" in e)
    # R6867: a run terminal prints only its point, and carries its full designation
    drawings = result.drawings.values()
    printed = {t.owner: t.text for drawing in drawings for t in drawing.texts if t.kind == "TAG"}
    named = [(dict(s.data).get("designation"), s.title, printed.get(s.id)) for drawing in drawings for s in drawing.symbols]
    assert ("-X1:2", "-X1:2", "2") in named
