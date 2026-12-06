"""The gallery (GALLERY-1206): one page, a tab and a zip per example, every PDF in `out/all/` embedded.

Staging only, no Zensical: `site_gallery.build_gallery` on a tiny invented example folder.
"""

import importlib
import zipfile
from typing import TYPE_CHECKING

import pypdfium2
import pytest

if TYPE_CHECKING:
    from pathlib import Path

site_gallery = importlib.import_module("site_gallery")


def make_example(root: Path, name: str, *, pdf: bool = True) -> Path:
    """An example folder with a PDF in `out/all/` and an export in another `out/` folder."""
    example = root / name
    (example / "out" / "all").mkdir(parents=True)
    (example / "out" / "unit").mkdir()
    (example / "build.py").write_text("", encoding="utf-8")
    (example / "README.md").write_text(f"# {name}\n\nAbout {name}.\n", encoding="utf-8")
    (example / "out" / "unit" / "bom.csv").write_text("a,b\n1,2\n", encoding="utf-8")
    if pdf:
        document = pypdfium2.PdfDocument.new()
        document.new_page(200, 100)
        document.save(example / "out" / "all" / f"{name}.pdf")
    return example


def out_files(example: Path) -> list[str]:
    out = example / "out"
    return sorted(p.relative_to(out).as_posix() for p in out.rglob("*") if p.is_file())


def test_one_tab_embeds_the_pdf_and_the_zip_holds_out(tmp_path):
    """The page has one `=== "name"` tab per example, an `<object>` naming the staged PDF, and the zip of `out/`."""
    folders = tuple(make_example(tmp_path, name) for name in ("alpha", "beta"))
    page = site_gallery.build_gallery(folders, tmp_path / "src")
    assert page == "examples/index.md"
    text = (tmp_path / "src" / page).read_text("utf-8")
    assert [ln for ln in text.splitlines() if ln.startswith("=== ")] == ['=== "alpha"', '=== "beta"']
    for folder in folders:
        staged = tmp_path / "src" / "examples" / folder.name
        assert f'<object data="{folder.name}/{folder.name}.pdf"' in text
        assert len(pypdfium2.PdfDocument(staged / f"{folder.name}.pdf")) == 1
        with zipfile.ZipFile(staged / f"{folder.name}.zip") as archive:
            assert archive.namelist() == out_files(folder)
        assert f"({folder.name}/{folder.name}.zip)" in text
        assert f"About {folder.name}." in text
        assert f"# {folder.name}\n" not in text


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


def test_check_built_reads_the_built_tree(tmp_path):
    """A built tree passes; the 0.23.59 shape (page, no folder) and a tab without its object fail."""
    folders = (make_example(tmp_path, "alpha"),)
    src = tmp_path / "src"
    site_gallery.build_gallery(folders, src)
    built = tmp_path / "built"
    (built / "examples").mkdir(parents=True)
    (built / "examples" / "index.html").write_text("<p>one sentence</p>", encoding="utf-8")
    with pytest.raises(SystemExit, match="no example folder"):
        site_gallery.check_built(built)
    (built / "examples" / "alpha").mkdir()
    for staged in (src / "examples" / "alpha").iterdir():
        (built / "examples" / "alpha" / staged.name).write_bytes(staged.read_bytes())
    with pytest.raises(SystemExit, match="does not embed"):
        site_gallery.check_built(built)
    (built / "examples" / "index.html").write_text('<object data="alpha/alpha.pdf" type="application/pdf">', encoding="utf-8")
    site_gallery.check_built(built)
    (built / "examples" / "alpha" / "alpha.zip").unlink()
    with pytest.raises(SystemExit, match=r"lacks a PDF or alpha\.zip"):
        site_gallery.check_built(built)
