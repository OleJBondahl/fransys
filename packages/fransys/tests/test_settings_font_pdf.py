"""A consumer font is the font of the PDF: Typst reads the folder of the build's faces (ST5)."""

import re
from pathlib import Path

import fransys as fr
import pytest
from _factory import built
from _model_build_cover import SYSTEM_PAGES
from fransys_author.design import Design

pytestmark = pytest.mark.wp("facade")

FONTS = Path(__file__).parent / "fixtures" / "fonts"


def _pdf(tmp_path: Path, settings: fr.Settings) -> bytes:
    parts = fr.parts("demo_parts")
    design = Design(parts)
    design.project(title="Demo plant", number="P-1", customer="Demo Co", revision=1, author="d")
    design.revision(1, date="2026-01-01", text="first", created="AB")
    cover = tmp_path / "cabinet.md"
    cover.write_text("# Demo cabinet\n\nText set in the build's font.\n", encoding="utf-8")
    document = fr.document("system", None, pages=SYSTEM_PAGES, cover=cover)
    result = built(parts, design.draft(), document, settings=settings)
    (pdf,) = (p for p in fr.write(result, tmp_path / "out") if p.suffix == ".pdf")
    return pdf.read_bytes()


def _faces(pdf: bytes) -> set[str]:
    return {name.decode() for name in re.findall(rb"/BaseFont\s*/[A-Z]{6}\+([\w-]+)", pdf)}


def test_the_fixture_font_is_the_pdf_font_and_the_house_font_is_not(tmp_path: Path) -> None:
    toml = tmp_path / "fransys.toml"
    toml.write_text(
        f'[font]\nfiles = ["{(FONTS / "DejaVuSans.ttf").as_posix()}", "{(FONTS / "DejaVuSans-Bold.ttf").as_posix()}"]\n',
        encoding="utf-8",
    )
    ours = {name for name in _faces(_pdf(tmp_path, fr.settings())) if name.startswith("DejaVu")}
    theirs = {name for name in _faces(_pdf(tmp_path, fr.settings(toml))) if name.startswith("DejaVu")}
    assert ours == {"DejaVuSansCondensed", "DejaVuSansCondensed-Bold"}
    assert theirs == {"DejaVuSans", "DejaVuSans-Bold"}
    assert all("Condensed" in name for name in ours)
    assert not any("Condensed" in name for name in theirs)
