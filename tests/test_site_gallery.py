"""The gallery (GALLERY-1206): one page, a tab and a zip per example, a picture per sheet of every PDF in `out/all/`.

Staging only, no Zensical: `site_gallery.build_gallery` on a tiny invented example folder.
"""

import importlib
import shutil
import zipfile
from typing import TYPE_CHECKING

import pypdfium2
import pytest

if TYPE_CHECKING:
    from pathlib import Path

site_gallery = importlib.import_module("site_gallery")


def make_example(root: Path, name: str, *, pdf: bool = True, pages: int = 1) -> Path:
    """An example folder with a PDF in `out/all/` and an export in another `out/` folder."""
    example = root / name
    (example / "out" / "all").mkdir(parents=True)
    (example / "out" / "unit").mkdir()
    (example / "build.py").write_text("", encoding="utf-8")
    (example / "README.md").write_text(f"# {name}\n\nAbout {name}.\n", encoding="utf-8")
    (example / "out" / "unit" / "bom.csv").write_text("a,b\n1,2\n", encoding="utf-8")
    if pdf:
        document = pypdfium2.PdfDocument.new()
        for _ in range(pages):
            document.new_page(200, 100)
        document.save(example / "out" / "all" / f"{name}.pdf")
    return example


def out_files(example: Path) -> list[str]:
    out = example / "out"
    return sorted(p.relative_to(out).as_posix() for p in out.rglob("*") if p.is_file())


def test_one_tab_shows_every_sheet_and_the_zip_holds_out(tmp_path):
    """One `=== "name"` tab per example, a figure per sheet linking its PDF page, no object, the zip of `out/`."""
    folders = tuple(make_example(tmp_path, name, pages=2) for name in ("alpha", "beta"))
    page = site_gallery.build_gallery(folders, tmp_path / "src")
    assert page == "examples/index.md"
    text = (tmp_path / "src" / page).read_text("utf-8")
    assert [ln for ln in text.splitlines() if ln.startswith("=== ")] == ['=== "alpha"', '=== "beta"']
    for folder in folders:
        staged = tmp_path / "src" / "examples" / folder.name
        for number in (1, 2):
            png = f"{folder.name}/{folder.name}-{number}.png"
            assert f"![{folder.name}-{number}, page {number} of 2]({png}){{ loading=lazy }}]({folder.name}/{folder.name}.pdf#page={number})" in text
            assert (staged / f"{folder.name}-{number}.png").read_bytes().startswith(b"\x89PNG")
        assert f"[Download PDF]({folder.name}/{folder.name}.pdf)" in text
        assert len(pypdfium2.PdfDocument(staged / f"{folder.name}.pdf")) == 2
        with zipfile.ZipFile(staged / f"{folder.name}.zip") as archive:
            assert archive.namelist() == out_files(folder)
        assert f"({folder.name}/{folder.name}.zip)" in text
        assert f"About {folder.name}." in text
        assert f"# {folder.name}\n" not in text
    assert "<object" not in text
    assert text.count('<figure class="sheet"') == 4


def test_the_zip_is_the_same_bytes_with_fixed_times(tmp_path):
    """Two builds give equal bytes and every entry carries the 1980-01-01 time."""
    example = make_example(tmp_path, "alpha")
    first, second = tmp_path / "one.zip", tmp_path / "two.zip"
    site_gallery.zip_outputs(example / "out", first)
    (example / "out" / "unit" / "bom.csv").touch()  # a later mtime must not reach the bytes
    site_gallery.zip_outputs(example / "out", second)
    assert first.read_bytes() == second.read_bytes()
    with zipfile.ZipFile(first) as archive:
        assert {info.date_time for info in archive.infolist()} == {(1980, 1, 1, 0, 0, 0)}


def test_no_example_and_an_example_without_a_pdf_stop_the_build(tmp_path):
    """The P2 shape (no found example) and a missing PDF each stop with a fix text, no empty page."""
    with pytest.raises(SystemExit, match="no example found"):
        site_gallery.build_gallery((), tmp_path / "src")
    bare = make_example(tmp_path, "bare", pdf=False)
    with pytest.raises(SystemExit, match="example bare has no PDF"):
        site_gallery.build_gallery((bare,), tmp_path / "src")


def built_gallery(tmp_path: Path) -> Path:
    """A built `examples/` tree of one two-sheet example, with the page a build would render."""
    folders = (make_example(tmp_path, "alpha", pages=2),)
    src = tmp_path / "src"
    site_gallery.build_gallery(folders, src)
    built = tmp_path / "built"
    shutil.copytree(src / "examples", built / "examples")
    html = "".join(f'<a href="alpha/alpha.pdf#page={n}"><img src="alpha/alpha-{n}.png"></a>' for n in (1, 2))
    (built / "examples" / "index.html").write_text(html, encoding="utf-8")
    return built


def test_check_built_passes_a_page_with_a_picture_per_sheet(tmp_path):
    site_gallery.check_built(built_gallery(tmp_path))


def test_check_built_stops_a_site_without_example_folders(tmp_path):
    """The 0.23.59 shape: a page, no folder."""
    (tmp_path / "examples").mkdir()
    (tmp_path / "examples" / "index.html").write_text("<p>one sentence</p>", encoding="utf-8")
    with pytest.raises(SystemExit, match="no example folder"):
        site_gallery.check_built(tmp_path)


@pytest.mark.parametrize(
    ("damage", "message"),
    [
        (lambda page: (page / "alpha" / "alpha.zip").unlink(), r"lacks a PDF or alpha\.zip"),
        (lambda page: (page / "alpha" / "alpha-2.png").unlink(), "picture of page 2"),
        (lambda page: _replace(page, "alpha.pdf#page=2", "alpha.pdf"), "picture of page 2"),
        (lambda page: _replace(page, "<a ", '<object data="x"></object><a '), "embeds an object"),
    ],
)
def test_check_built_stops_a_damaged_gallery(tmp_path, damage, message):
    built = built_gallery(tmp_path)
    damage(built / "examples")
    with pytest.raises(SystemExit, match=message):
        site_gallery.check_built(built)


def _replace(page: Path, old: str, new: str) -> None:
    index = page / "index.html"
    index.write_text(index.read_text("utf-8").replace(old, new), encoding="utf-8")


def test_a_sheet_and_the_page_with_pictures_have_weight_caps(tmp_path, monkeypatch):
    built = built_gallery(tmp_path)
    monkeypatch.setattr(site_gallery, "PAGE_BYTES", 100)
    with pytest.raises(SystemExit, match="over 100"):
        site_gallery.check_built(built)
    monkeypatch.setattr(site_gallery, "SHEET_BYTES", 10)
    with pytest.raises(SystemExit, match=r"is over 10 bytes"):
        site_gallery.build_gallery((tmp_path / "alpha",), tmp_path / "again")


def test_the_sheet_words_are_the_title_block_title_and_the_designations():
    """The title is the third line below the frame grid; each designation is named once, then counted."""
    text = "1 2 3\nA\nOwner\nMS-1\nPower and control\n-Q1 -M1 -Q1 +F1-W1 X-2"
    assert site_gallery._words(text) == ("Power and control", ["-Q1", "-M1"])
    assert site_gallery._words("1 2") == ("", [])
    named = site_gallery._named([f"-K{n}" for n in range(10)])
    assert named == ". Devices: -K0, -K1, -K2, -K3, -K4, -K5, -K6, -K7 and 2 more"
