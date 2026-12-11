"""The examples gallery of the docs site (FS4, PM7; GALLERY-1206 E1-E8).

One page, one tab per example folder: its README, a figure per sheet of every PDF directly in
`out/all/`, and a zip of everything under `out/`. The build stops, naming the fix, when it finds no
example or an example with no such PDF, so an empty gallery cannot ship.
"""

from __future__ import annotations

import re
import shutil
import zipfile
from typing import TYPE_CHECKING, cast

import PIL.Image
import pypdfium2
from PIL import ImageChops

if TYPE_CHECKING:
    from pathlib import Path

    from PIL.Image import Image

PICTURE_WIDTH = 1600  # a sheet's picture: 2x the text column
SHEET_BYTES = 150_000  # DS8: about 3x the largest sheet measured (57 KB)
PAGE_BYTES = 2_000_000  # DS8: the gallery page with its pictures
GRID_LINE = re.compile(r"[\d ]+|[A-Z]")  # a line of the frame's reference numbers and letters
DEVICE = re.compile(r"(?<![\w-])-[A-Z]{1,3}\d+(?!\w)")
NAMED_DEVICES = 8  # an alt text names this many, then counts the rest
CAP_PX = 12  # a detail's capital and digit height in CSS px: shown at its own width, readable at 100% (R5156)
DETAIL_GAP = 6 * CAP_PX  # blank width that ends a circuit region
LONG_LINE = 200  # a frame line covers most of its row or column: its mean grey over 80% of 255
ZIP_TIME = (1980, 1, 1, 0, 0, 0)
INTRO = "Whole designs from the examples repository. Each tab shows every sheet of the example's PDFs; the zip holds all of its exports."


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


def _png(page: pypdfium2.PdfPage, scale: float) -> Image:
    """The page rendered at `scale`: 8-bit grey, or a 64-colour palette when it has colour."""
    image = cast("Image", page.render(scale=scale).to_pil().convert("RGB"))
    red, green, blue = image.split()
    coloured = ImageChops.difference(red, green).getbbox() or ImageChops.difference(green, blue).getbbox()
    return image.quantize(64) if coloured else image.convert("L")


def _words(text: str) -> tuple[str, list[str]]:
    """From a page's text: its title (the title block's third line below the frame grid) and designations."""
    body = [line for line in text.splitlines() if not GRID_LINE.fullmatch(line)]
    return body[2] if len(body) > 2 else "", list(dict.fromkeys(DEVICE.findall(text)))  # noqa: PLR2004  third line


def _named(devices: list[str]) -> str:
    more = len(devices) - NAMED_DEVICES
    shown = ", ".join(devices[:NAMED_DEVICES])
    return f". Devices: {shown}" + (f" and {more} more" if more > 0 else "") if devices else ""


def figure(document: pypdfium2.PdfDocument, index: int, png: Path, links: tuple[str, str]) -> list[str]:
    """Write page `index` of `document` to `png`; return its figure's Markdown lines.

    `links` are the `(pdf, png)` targets as the page that shows the figure writes them.
    """
    pdf_link, png_link = links
    page = document[index]
    _png(page, PICTURE_WIDTH / page.get_size()[0]).save(png, optimize=True)
    if png.stat().st_size > SHEET_BYTES:
        msg = f"gallery: {png.name} is over {SHEET_BYTES} bytes; fix: check the sheet it shows, or raise the cap with a ruling"
        raise SystemExit(msg)
    textpage = page.get_textpage()
    title, devices = _words(textpage.get_text_bounded())
    textpage.close()
    toc = [item.get_title() for item in document.get_toc()]
    name = toc[0] if toc else png.stem
    caption = f"{name}, page {index + 1} of {len(document)}" + (f": {title}" if title else "")
    return [
        '<figure class="sheet" markdown="span">',
        f"  [![{caption}{_named(devices)}]({png_link}){{ loading=lazy }}]({pdf_link}#page={index + 1}){{ target=_blank }}",
        f'  <figcaption markdown="span">{caption}. [Download PDF]({pdf_link})</figcaption>',
        "</figure>",
    ]


def _inside(profile: Image) -> tuple[int, int]:
    """The span between the first two frame lines of a one-pixel-wide mean of a page's ink."""
    long = [i for i, mean in enumerate(profile.tobytes()) if mean > LONG_LINE]
    first = next(i for i in long if i + 1 not in long)
    return first + 1, next(i for i in long if i > first)


def _region(ink: Image, left: int, right: int) -> tuple[int, int, int, int]:
    """The box of the ink that reaches `left`..`right` over no blank width of `DETAIL_GAP`."""
    while True:
        strip = ink.crop((left - DETAIL_GAP, 0, right + DETAIL_GAP, ink.height))
        box = cast("tuple[int, int, int, int]", strip.getbbox())  # never None: the strip holds the tag
        grown: tuple[int, int] = box[0] + left - DETAIL_GAP, box[2] + left - DETAIL_GAP
        if grown == (left, right):
            return left, box[1], right, box[3]
        left, right = grown


def _detail(page: pypdfium2.PdfPage, tag: str) -> tuple[Image, str]:
    """The circuit region around `tag`, inside the frame, with `tag`'s digits `CAP_PX` high; and its text."""
    textpage = page.get_textpage()
    start, count = textpage.search(tag).get_next()
    left, bottom, _, top = textpage.get_charbox(start + count - 1)
    scale = CAP_PX / (top - bottom)
    image = _png(page, scale).convert("L")
    ink = image.point(lambda grey: 255 if grey < LONG_LINE else 0)
    x0, x1 = _inside(ink.resize((ink.width, 1), PIL.Image.Resampling.BOX))
    y0, y1 = _inside(ink.resize((1, ink.height), PIL.Image.Resampling.BOX))
    at = round(left * scale) - x0
    box = _region(ink.crop((x0, y0, x1, y1)), at, at + 1)
    box = (max(box[0] - CAP_PX, 0) + x0, max(box[1] - CAP_PX, 0) + y0, min(box[2] + CAP_PX + x0, x1), min(box[3] + CAP_PX + y0, y1))
    height = page.get_size()[1]
    text = str(textpage.get_text_bounded(box[0] / scale, height - box[3] / scale, box[2] / scale, height - box[1] / scale))
    textpage.close()
    return image.crop(box), text


def detail(document: pypdfium2.PdfDocument, index: int, tag: str, png: Path, links: tuple[str, str]) -> list[str]:
    """Write beside the sheet picture `png` the circuit around `tag`; return that detail's figure lines.

    `links` are the `(pdf, png)` targets as in `figure`; the detail links both.
    """
    pdf_link, png_link = links
    image, text = _detail(document[index], tag)
    image.save(png.with_stem(f"{png.stem}-detail"), optimize=True)
    caption = f"Motor power circuit, from page {index + 1} of {len(document)}"
    src = png_link.removesuffix(".png") + "-detail.png"
    size = f"width={image.width} height={image.height}"
    return [
        '<figure class="sheet" markdown="span">',
        f"  [![{caption}{_named(_words(text)[1])}]({src}){{ .detail {size} loading=lazy }}]({pdf_link}#page={index + 1}){{ target=_blank }}",
        f'  <figcaption markdown="span">{caption}. [Full sheet]({png_link}) · [Download PDF]({pdf_link})</figcaption>',
        "</figure>",
    ]


def _sheets(pdf: Path, folder: Path, prefix: str) -> list[str]:
    """The figures of every page of the staged `pdf`; their PNGs go beside it in `folder`."""
    document = pypdfium2.PdfDocument(pdf)
    lines: list[str] = []
    for index in range(len(document)):
        png = f"{pdf.stem}-{index + 1}.png"
        lines += [*figure(document, index, folder / png, (f"{prefix}{pdf.name}", f"{prefix}{png}")), ""]
    document.close()  # Windows cannot delete the folder while the PDF is open
    return lines


def _tab(folder: Path, page_dir: Path) -> list[str]:
    """The tab of one example; stage its PDFs, their sheet pictures and its zip beside the page."""
    name = folder.name
    (page_dir / name).mkdir(parents=True, exist_ok=True)
    zip_outputs(folder / "out", page_dir / name / f"{name}.zip")
    body = [f"[Download all exports of {name} ({name}.zip)]({name}/{name}.zip)", "", *_readme(folder), ""]
    for pdf in _pdfs(folder):
        shutil.copy2(pdf, page_dir / name / pdf.name)
        body += [f"**{pdf.name}**", "", *_sheets(page_dir / name / pdf.name, page_dir / name, f"{name}/")]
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


def _check_figures(folder: Path, pdf: Path, html: str) -> None:
    """Fail unless the built page shows one picture per sheet of `pdf`, each linking to its page."""
    document = pypdfium2.PdfDocument(pdf)
    pages = len(document)
    document.close()
    for number in range(1, pages + 1):
        png = f"{pdf.stem}-{number}.png"
        link = f'href="{folder.name}/{pdf.name}#page={number}"'
        if not (folder / png).is_file() or f'src="{folder.name}/{png}"' not in html or link not in html:
            msg = f"gallery: examples/index.html lacks the picture of page {number} of {pdf.name}; fix: check the tab of {folder.name} in the page"
            raise SystemExit(msg)


def check_built(built: Path) -> None:
    """Fail unless the built `examples/` holds, per example folder, its PDFs, its zip and one picture per sheet.

    No PDF is embedded, and the page with its pictures stays under `PAGE_BYTES`.
    """
    page = built / "examples"
    folders = sorted(d for d in page.iterdir() if d.is_dir()) if page.is_dir() else []
    html = (page / "index.html").read_text(encoding="utf-8") if page.is_dir() else ""
    if not folders:
        msg = f"gallery: the built site has no example folder under {page}; fix: pass the examples root to the site build"
        raise SystemExit(msg)
    if "<object" in html:
        msg = "gallery: examples/index.html embeds an object; fix: show the sheet pictures (internal-0027 E2)"
        raise SystemExit(msg)
    for folder in folders:
        pdfs = list(folder.glob("*.pdf"))
        if not pdfs or not (folder / f"{folder.name}.zip").is_file():
            msg = f"gallery: the built {folder} lacks a PDF or {folder.name}.zip; fix: rebuild the site from the examples root"
            raise SystemExit(msg)
        for pdf in pdfs:
            _check_figures(folder, pdf, html)
    weight = len(html.encode()) + sum(p.stat().st_size for p in page.rglob("*.png"))
    if weight > PAGE_BYTES:
        msg = f"gallery: examples/index.html with its pictures is {weight} bytes, over {PAGE_BYTES}; fix: shorten it, or raise the cap with a ruling"
        raise SystemExit(msg)
