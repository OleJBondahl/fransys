"""Cable drawing pages (pdf-0020): every cable and harness block of the document in one flow.

Each block carries its part line above it (pdf-0021). The blocks stand in rows, left to right,
a full row followed by one below while the page has room; a block always stays whole.
A block taller than the page body never reaches the flow: `check` stops it first (pdf-0022).
"""

from typing import TYPE_CHECKING

from fransys_model.derive import run_label

from ._geometry import text_margin
from ._typst import literal

if TYPE_CHECKING:
    from collections.abc import Mapping

    from ._doc import Doc


def body_size_mm(content_mm: tuple[float, float], pdf: Mapping[str, float]) -> tuple[float, float]:
    """The width and height in mm a cable block's drawing may fill on a page whose sheet has `content_mm` (width, height)."""
    return (
        content_mm[0] - 2 * pdf["page_margin_mm"],
        content_mm[1] - 2 * pdf["page_margin_mm"] - pdf["cable_run_header_mm"],
    )


_FLOW = """
#context {
  let (W, H, gap) = (%(w)s, %(h)s, %(gap)s)
  let rows = ()
  let row = ()
  let used = 0pt
  let tall = 0pt
  for c in (%(items)s) {
    let w = calc.min(measure(c).width, W)
    let h = measure(block(width: w, c)).height
    if row.len() > 0 and used + gap + w > W { rows.push((row, tall)); row = (); used = 0pt; tall = 0pt }
    used = if row.len() > 0 { used + gap + w } else { w }
    tall = calc.max(tall, h)
    row.push(block(width: w, breakable: false, c))
  }
  if row.len() > 0 { rows.push((row, tall)) }
  let pages = ()
  let page = ()
  let y = 0pt
  for (r, h) in rows {
    if page.len() > 0 and y + gap + h > H { pages.push(page); page = (); y = 0pt }
    y = if page.len() > 0 { y + gap + h } else { h }
    page.push(stack(dir: ltr, spacing: gap, ..r))
  }
  if page.len() > 0 { pages.push(page) }
  for (n, p) in pages.enumerate() {
    if n > 0 { pagebreak() }
    stack(dir: ttb, spacing: gap, ..p)
  }
}
"""


def _flow(bodies: list[str], width_mm: float, height_mm: float, gap_mm: float) -> str:
    """The cable blocks in rows, left to right with equal tops.

    A full row is followed by a row below it while the page body has room, then a new page.
    """
    items = "".join(f"[{body}], " for body in bodies)
    return _FLOW % {"w": f"{width_mm:g}mm", "h": f"{height_mm:g}mm", "gap": f"{gap_mm:g}mm", "items": items}


_BLOCK = """#context {
  let (W, band, gap) = (%(w)s, %(band)s, %(gap)s)
  let art = image(bytes(%(svg)s), format: "svg")
  let line = %(line)s
  let part = strong(line.split(" ").map(word => box(word)).join(" "))
  let w = calc.min(measure(art).width, W)
  while w < W and measure(block(width: w, part)).height > band { w = calc.min(w + 5mm, W) }
  block(width: w, stack(block(width: w, height: band, part), art))
}"""


def cable_page(doc: Doc, background_source: str, blocks: list[tuple[str, str]]) -> str:
    """The cable pages: one `#page` flowing every block, each `(part line, svg)` under its part line.

    The band over a block takes the part line wrapped at the block's width, widened until it fits.
    """
    sheet, pdf = doc[3], doc[6]
    width, height = body_size_mm((sheet.content_width_mm, sheet.content_height_mm), pdf)
    band = pdf["cable_run_header_mm"]
    size = {"w": f"{width:g}mm", "band": f"{band:g}mm", "gap": f"{pdf['cable_block_gap_mm']:g}mm"}
    bodies = [_BLOCK % (size | {"svg": literal(svg), "line": literal(line)}) for line, svg in blocks]
    flow = _flow(bodies, width, height + band, pdf["cable_block_gap_mm"])
    margin = text_margin(sheet, pdf["page_margin_mm"])
    return f"#page(margin: {margin}, background: {background_source})[#metadata(none) <{run_label()}>\n{flow}]"
