"""The examples gallery of the docs site (FS4, PM7; GALLERY-1206 E1-E8).

One page, one tab per example folder: its README, every PDF directly in `out/all/` embedded, and a
zip of everything under `out/`. The build stops, naming the fix, when it finds no example or an
example with no such PDF, so an empty gallery cannot ship.
"""

from __future__ import annotations

import shutil
import zipfile
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from pathlib import Path

PICTURE_WIDTH = 1600  # the home picture of `build_site.stage_home`
ZIP_TIME = (1980, 1, 1, 0, 0, 0)
INTRO = "Whole designs from the examples repository. Each tab embeds the example's PDFs; the zip holds all of its exports."


def zip_outputs(out: Path, dest: Path) -> None:
    """Write every file under `out` to `dest`, sorted, with fixed times: the same input gives the same bytes."""
    with zipfile.ZipFile(dest, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        for path in sorted(p for p in out.rglob("*") if p.is_file()):
            info = zipfile.ZipInfo(path.relative_to(out).as_posix(), ZIP_TIME)
            info.compress_type = zipfile.ZIP_DEFLATED
            info.create_system = 3
            info.external_attr = 0o644 << 16
            archive.writestr(info, path.read_bytes(), compresslevel=9)


def _pdfs(folder: Path) -> list[Path]:
    pdfs = sorted((folder / "out" / "all").glob("*.pdf"))
    if not pdfs:
        msg = f"gallery: example {folder.name} has no PDF in out/all/; fix: run its build.py and commit its out/ in the examples repository"
        raise SystemExit(msg)
    return pdfs


def _readme(folder: Path) -> list[str]:
    path = folder / "README.md"
    lines = path.read_text(encoding="utf-8").splitlines() if path.is_file() else []
    return lines[1:] if lines and lines[0].startswith("# ") else lines


def _tab(folder: Path, page_dir: Path) -> list[str]:
    """The tab of one example; stage its PDFs and its zip beside the page."""
    name = folder.name
    (page_dir / name).mkdir(parents=True, exist_ok=True)
    zip_outputs(folder / "out", page_dir / name / f"{name}.zip")
    body = [f"[Download all exports of {name} ({name}.zip)]({name}/{name}.zip)", "", *_readme(folder), ""]
    for pdf in _pdfs(folder):
        shutil.copy2(pdf, page_dir / name / pdf.name)
        target = f"{name}/{pdf.name}"
        body += [
            f"**{pdf.name}**",
            "",
            f'<div><object data="{target}" type="application/pdf" width="100%" height="900"><a href="{target}">Open {pdf.name}</a></object></div>',
            "",
        ]
    return [f'=== "{name}"', "", *(f"    {line}" if line else "" for line in body), ""]


def build_gallery(folders: tuple[Path, ...], src: Path) -> str:
    """Stage the one gallery page of the example folders in `folders` under `src`; return its path."""
    if not folders:
        msg = "gallery: no example found; fix: pass the examples root, the folder holding <name>/build.py for each example"
        raise SystemExit(msg)
    page_dir = src / "examples"
    page_dir.mkdir(parents=True, exist_ok=True)
    lines = ["# Examples", "", INTRO, ""]
    for folder in folders:
        lines += _tab(folder, page_dir)
    (page_dir / "index.md").write_text("\n".join(lines), encoding="utf-8")
    return "examples/index.md"


def check_built(built: Path) -> None:
    """Fail unless the built `examples/` holds, per example folder, its PDFs, its zip and one `<object` per PDF."""
    page = built / "examples"
    folders = sorted(d for d in page.iterdir() if d.is_dir()) if page.is_dir() else []
    html = (page / "index.html").read_text(encoding="utf-8") if page.is_dir() else ""
    if not folders:
        msg = f"gallery: the built site has no example folder under {page}; fix: pass the examples root to the site build"
        raise SystemExit(msg)
    for folder in folders:
        pdfs = list(folder.glob("*.pdf"))
        if not pdfs or not (folder / f"{folder.name}.zip").is_file():
            msg = f"gallery: the built {folder} lacks a PDF or {folder.name}.zip; fix: rebuild the site from the examples root"
            raise SystemExit(msg)
        if sum(f'<object data="{folder.name}/{pdf.name}"' in html for pdf in pdfs) != len(pdfs):
            msg = f"gallery: examples/index.html does not embed every PDF of {folder.name}; fix: check the tab of {folder.name} in the page"
            raise SystemExit(msg)
