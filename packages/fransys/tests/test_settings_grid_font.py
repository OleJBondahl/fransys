"""A consumer `[font]` holds for the whole build (SETTINGS ST3, ST4, ST5)."""

from decimal import Decimal
from functools import partial
from pathlib import Path
from types import SimpleNamespace
from typing import Any, cast

import fransys as fr
import pytest
from _factory import built
from _model_build_cover import SYSTEM_PAGES
from fontTools.ttLib import TTFont
from fransys._settings_library import build_library, library_of
from symdef import Weight, text_width

from electrical_symbols import LIBRARY
from fransys_layout.engines.cable.place import place_block
from fransys_layout.engines.cable.read import read_blocks
from fransys_layout.engines.diagram.read import read_diagrams
from fransys_layout.engines.overview.compose import place_diagram
from fransys_layout.symbols import text_room_on, text_width_g
from fransys_model.layout import DrawingLibrary, layout_of, sheet_format_of

pytestmark = pytest.mark.wp("facade")

FONTS = Path(__file__).parent / "fixtures" / "fonts"
REGULAR, BOLD = FONTS / "DejaVuSans.ttf", FONTS / "DejaVuSans-Bold.ttf"
FILES = f'files = ["{REGULAR.as_posix()}", "{BOLD.as_posix()}"]\n'


def _file(tmp_path: Path, text: str) -> Path:
    path = tmp_path / "fransys.toml"
    path.write_text(text, encoding="utf-8")
    return path


def _built(settings: fr.Settings):
    d = fr.design("demo_parts", location="CAB")
    d.location("CAB", "Cabinet")
    d.terminal_strip("X1", "DEMO-TB-2.5", 6)
    return built(d, settings=settings).model


def test_the_house_build_keeps_the_house_grid() -> None:
    (record,) = layout_of(_built(fr.settings()), DrawingLibrary).values()
    assert record.module_mm == Decimal(str(LIBRARY.grid.module_mm))


def test_a_second_font_measures_widths_equal_to_the_font_tools_advances(tmp_path: Path) -> None:
    settings = fr.settings(_file(tmp_path, f"[font]\nname = 'Vera'\n{FILES}"))
    font = library_of(settings).font
    house = LIBRARY.font
    assert font is not None
    assert house is not None
    face = TTFont(REGULAR)
    cmap, hmtx = cast("dict[int, str]", face.getBestCmap()), cast("Any", face["hmtx"])
    for char in "Hello 123":
        assert font.advances[Weight.NORMAL][char] == hmtx[cmap[ord(char)]][0]
    assert text_width(font, "Hello 123", 1.0) != text_width(house, "Hello 123", 1.0)
    assert dict(font.heights) == dict(house.heights)  # a font swap keeps the text sizes


def test_a_consumer_font_keeps_the_houses_text_heights_and_record(tmp_path: Path) -> None:
    model = _built(fr.settings(_file(tmp_path, f"[font]\n{FILES}")))
    (record,) = layout_of(model, DrawingLibrary).values()
    assert record.font_family == "DejaVu Sans"
    assert record.heights["body"] == Decimal("2.5")


def _widened(tmp_path: Path) -> Path:
    """A copy of the regular fixture whose every advance is eight times wider."""
    font = TTFont(REGULAR)
    hmtx = font["hmtx"]
    for name in hmtx.metrics:
        advance, bearing = hmtx.metrics[name]
        hmtx.metrics[name] = (min(advance * 8, 65535), bearing)
    path = tmp_path / "wide-regular.ttf"
    font.save(path)
    return path


def test_a_font_whose_advances_overflow_a_symbols_text_fails_the_build(tmp_path: Path) -> None:
    wide = _widened(tmp_path)
    text = f'[font]\nfiles = ["{wide.as_posix()}", "{BOLD.as_posix()}"]\n'
    with pytest.raises(fr.SettingsError, match=r"text outside its body after the new settings"):
        fr.settings(_file(tmp_path, text))


def test_the_settings_error_names_the_file(tmp_path: Path) -> None:
    path = _file(tmp_path, "[font]\nname = 'x'\n")
    with pytest.raises(fr.SettingsError, match=rf"{path.name}.*needs"):
        fr.settings(path)


@pytest.mark.parametrize(
    ("text", "message"),
    [
        ("[font]\nfamily = 'X'\n", r'"family" is not a setting; known: name, files'),
        ("[font]\nname = 'x'\n", r"needs `files = \[regular, bold\]`"),
        (
            '[font]\nfiles = ["nope.ttf", "nope-bold.ttf"]\n',
            r"font file .*nope\.ttf does not exist",
        ),
        ("[grid]\nmodule_mm = 2.5\n", r"table \[grid\] is not a settings table; the grid is the library's fixed 2.5 mm; delete the table"),
        (
            "[ratings]\nmax_solves = 100\n",
            r"table \[ratings\] is not a settings table; the \[ratings\] table was removed in 0.23 with the rating checks; delete the table",
        ),
        ("[font.heights]\nbody = 3.0\n", r"\[font.heights\] is removed: text heights are the library's fixed heights; delete the table"),
    ],
)
def test_a_wrong_grid_or_font_key_raises_naming_the_key(tmp_path: Path, text: str, message: str) -> None:
    with pytest.raises(fr.SettingsError, match=message):
        fr.settings(_file(tmp_path, text))


def test_only_a_symdef_error_becomes_a_settings_error(monkeypatch):
    import fransys._settings_library as sl

    def broken(**_kwargs):
        msg = "a programming error"
        raise TypeError(msg)

    monkeypatch.setattr(sl, "LIBRARY", SimpleNamespace(lines=(), with_settings=broken))
    with pytest.raises(TypeError, match="a programming error"):
        build_library({}, {"lines": {}, "dash": {}, "symbols": {"standard": "own"}}, "test", {})


def test_a_wider_font_widens_the_cable_and_block_diagram_boxes_and_warns_in_the_title(tmp_path: Path) -> None:
    d = fr.design("demo_parts")
    d.project(title="Plant", number="P-1", customer="Demo Customer Holding Company", author="XX", revision=1)
    d.revision(1, date="2026-12-01", text="first", created="AB")
    cable = d.cable("W1WWWWWWWWWWWWWWWWWWWWWW", "DEMO-CBL-3X0.34", length_m=1)
    a, b = d.device("P1WWWWWWWWWWWWWWWWWWWWWW", "DEMO-HSG-4F"), d.device("P2", "DEMO-HSG-4F")
    cable.core(1, a.x1[1], b.x1[1])
    cover = tmp_path / "cover.md"
    cover.write_text("# Demo\n", encoding="utf-8")
    document = fr.document("system", None, pages=SYSTEM_PAGES, cover=cover)
    result = built(d, document, settings=fr.settings(_file(tmp_path, f"[font]\n{FILES}")))
    model, library = result.model, result.library
    assert "TITLE_BLOCK_TEXT_OVERFLOW" in {f.code for f in fr.check(result)}
    wide = partial(text_width_g, library.font, height=text_room_on(model, sheet_format_of(model, None), library))
    (cable_facts,) = read_blocks(model, library)
    block = place_block(cable_facts)
    assert block is not None
    assert min(box.box.w for box in block.boxes) >= wide(cable_facts.cables[0].heading)
    (diagram,) = read_diagrams(model, library)
    wide = partial(text_width_g, library.font, height=diagram.text_height)
    assert all(box.text_widths == tuple(map(wide, box.texts)) for box in diagram.boxes)
    placed = place_diagram(diagram)
    assert placed is not None
    assert all(box.width >= max(map(wide, box.texts)) for sheet in placed.sheets for box in sheet.boxes)
