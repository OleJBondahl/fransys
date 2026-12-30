"""`[export] page_svgs`: one SVG per schematic page of each document, the bytes its PDF embeds."""

import hashlib

import fransys as fr
import pytest
from fransys import pipeline
from fransys._out_dir import replace
from fransys._release_files import _same
from release_folders_fixture import build_board

from fransys_model.derive import documents, drawn_pages, pdf_page
from fransys_model.kernel import render_id


def _built(tmp_path, text):
    (tmp_path / "fransys.toml").write_text(text, encoding="utf-8")
    return build_board(settings=fr.settings(tmp_path / "fransys.toml"))


@pytest.mark.rule("LIST")
@pytest.mark.parametrize("asked", [pytest.param("[export]\npage_svgs = true\n", marks=pytest.mark.rule("SVG-EXPORT"), id="SVG-EXPORT")])
def test_write_puts_one_svg_per_schematic_page_only_when_asked(tmp_path, asked):
    result, scope = _built(tmp_path, asked)
    model, svgs, out = result.model, pipeline._result_svgs(result), tmp_path / "out"
    wanted = {
        f"svg/{document.name}-p{pdf_page(model, document.id, page)}.svg": svgs[render_id(page.id)].encode()
        for document in documents(model).values()
        for page in drawn_pages(model, document.id)
    }
    wanted |= {f"units/wb-board/{name}": data for name, data in wanted.items()}
    written = fr.write(result, out)
    assert wanted
    assert {p.relative_to(out).as_posix(): p.read_bytes() for p in written if p.suffix == ".svg"} == wanted
    assert {name for (kind, _), name in fr.export_names(result).items() if kind.endswith("page_svg")} == set(wanted)
    assert list(fr.release(result, tmp_path / "rel", unit=scope).rglob("*.svg"))
    fr.write(build_board()[0], out)
    assert not list(out.rglob("*.svg"))


def test_a_page_svg_folder_stays_inside_the_output_folder(tmp_path):
    with pytest.raises(fr.SettingsError, match="svg_dir"):
        _built(tmp_path, '[export]\nsvg_dir = "../pages"\n')


def test_an_svg_write_did_not_make_is_named_and_a_crlf_checkout_still_verifies(tmp_path):
    (tmp_path / "svg").mkdir()
    (tmp_path / "svg" / "old-p1.svg").write_bytes(b"x")
    with pytest.warns(UserWarning, match="svg/old-p1.svg"):
        replace(tmp_path, [{}], ("data", "svg"))
    assert _same(b"a\r\n", "svg/x.svg", hashlib.sha256(b"a\n").hexdigest())
