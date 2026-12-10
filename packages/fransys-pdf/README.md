# fransys-pdf

Fransys output: document assembly to Typst source.

Output contract: pure function of a Model returning str, bytes or a tuple of pages. No file I/O, no clock, no randomness. Same model digest, same bytes.

`source(model, document, svgs, sheets, bridges, *, links, list_share_pct, list_gutter_pct) -> str` returns the complete, self-contained Typst source of
one document: every drawing SVG is inlined, so the source references no file. `links` maps each drawn page to its reference links, which the layout returns and the facade passes: the source places one box per link. The facade
compiles it (third-party dependency `typst`, pinned per the pdf spec's decision record); this
package never depends on `typst` itself. `check(model, svgs) -> tuple[Finding, ...]` takes the
same SVG mapping, because it is the only way to tell a missing drawing-set page from one that
is present. This package holds no font file: the drawing
font's faces are symbol data, at `electrical_symbols.font_dir()`.

The page list is `derive.document_page_kinds(model, document)` in `fransys_model`: its preset's
pages, plus `add`, minus `remove`, in canonical order, the notes page dropped when there is no
notes text. This package calls it and holds no copy.

Unit documents (decisions pdf-0012, pdf-0014, model-0061). A document whose `unit` is set names
the unit, not the project. Its title block prints `Unit.title` and `Unit.number` with an empty
customer. It also takes the revision and date of the unit's own revision, the author (`created` of that revision)
and the notice from the document. The PDF metadata title and date come from the same `document_facts`. A system
document (`unit=None`) is unchanged. `check` gives one `TITLE_BLOCK_UNIT_IDENTITY_MISSING`
(`WARNING`) per unit document whose unit has an empty title or number, naming the empty field or
fields; the cell prints empty, with no fallback text. The terminal and connector lists print no
heading line for the unit's own sole root (the unit's own set never prints its own tag), only its
table.

Harness pages (decisions pdf-0015 to pdf-0018). CONTENTS's rows are
`derive.rows.ContentsRow` (model-0106): this package holds no copy of the row shape or the ends
join. `derive.requests_harness_pages(pages)` is true when a
page list holds `CONTENTS` or `HARNESS_DRAWING`, the kinds that show cables; the cable choice
reads it. A `HARNESS_DRAWING` page is a run of pages per cable part (pdf-0020). Each page places
the cable block SVGs the facade hands in, one per block (pdf-0022). Its page header is the part
line (mpn, description, cores x cross_section, pdf-0021). A harness block runs under its harness's own part, else under "No part number" (pdf-0022). `fransys_layout`'s cable engine places each
block and `fransys_render.cable_blocks` draws it. `check` reports a block with no SVG, or one
larger than the page body (it takes the block sizes as `laid`), as `DOCUMENT_NO_DRAWINGS`. A block's SVG is keyed `cable_block_key(unit, subject)` of `derive.cable_drawing` (model-0159). A unit document's blocks print its cables unit-relative (model-0090). So a
harness that is a unit's appears twice: absolute in its item document, unit-relative in the
unit's. `CONTENTS` is left out when the document's subject has no cable (pdf-0019).

Rules moved from docstrings. Page frame: margin strips take their depth
from `content_x_mm` and `content_y_mm`. A `1fr` row or column fills it so labels centre, and
only interior ticks are drawn (pdf-0004; the 5 mm margin is model-0051). The title block is one `grid()`: Title spans c1 to c3,
Notice and Logo span both rows (pdf-0010). The notice wraps and is clipped at its box, never cut
with an ellipsis (pdf-0010). Cover: lists are flattened to centred paragraphs because Typst lists
ignore `align(center)` (pdf-0010). The revision table has auto columns but a 120 mm wrapping
description, so it centres narrower than the content box. It sits at the content box bottom,
shows the project history when there is no unit, and project facts appear in the title block only
(pdf-0005, pdf-0010). A unit document's cover lists that unit's own history only. A nested unit's revision shows in the parent's BOM, never on the parent's cover (owner 2026-09-23). CONTENTS lists the cables `harness_cables_for` returns.

Document selection: a location document draws only the top-level set at its location. A unit
document draws all of that unit's sets, ordered by `number` (layout-0045). A drawing set is
skipped only if it has placements, all black-box replicas, and no conductor route or link marker;
an empty set is not skipped. The sheet format is the first drawing-set page's format by
`number`, else the house sheet; mixed formats are reported by `DOCUMENT_MIXED_SHEET_FORMATS`. A
unit document's date is that of the history entry matching the unit's current revision, empty
if none (`REVISION_CURRENT_MISSING`). Page titles that overflow fall back to the `=` group
labels of the unit's own groups (pdf-0010, model-0097).

Text pages: SCHEMATIC with no drawing set, or any page missing from `svgs`, gives one `No
drawings.` page with its own title block, never a partial set. A harness document naming a
cable-less harness does the same (title `Harness drawing`). A SYSTEM document with no top-level
cable gives no page and the `DOCUMENT_NO_TOP_LEVEL_CABLES` INFO. A cable page has the scope
cell of the item's designation, else `subject_label`. Its per-core table has the columns Core,
From, To and Label, with no colour or screening. The SYSTEM "by others" line lists the
cable if external, then its external ends in `cable_end_rank` order, never a blank end
(model-0048, wireviz-0010).

Block diagram pages (pdf-0023): `BLOCK_DIAGRAM` follows NOTES and CONTENTS and precedes SCHEMATIC. `DiagramSheet` is a `fransys_model.derive` row that the facade builds and passes in. Each `DiagramSheet` of the document's reading is one page on the house A2 sheet (`sheet_for`, 594 x 420 mm). The size is set per page, so every other page keeps the profile's sheet. The SVG comes from `svgs[render_id(sheet.id)]`. Pdf draws the frame, grid and title block from the sheet's numbers. Only SYSTEM carries the kind by default; `add=` puts it on any document. A reading with no sheet gives no page. A reading with lines but no sheet is `DOCUMENT_NO_DRAWINGS`.

Terminal and list tables: each Bridge mark is a `place(...)`d image render drew (pdf-0049) and takes no flow space. The
Bridge cell is `breakable: false` because a breakable `auto` row resolves `%` against the page;
`inset: 0pt` makes neighbouring half-lines meet at the shared border (pdf-0007). `_terminal_table`
is not a `_table` call because the Bridge column draws its own cell content. The PDF drops bridge
partners from the ends columns; the CSV keeps them. A column of unbounded text is `1fr`, a
code-like column is `auto` (pdf-0008). A `None` marking prints the port name, an empty one prints
nothing (pdf-0012). An end inside the list context prints short; one outside prints its location
path first (model-0054).

Status: done. Work package `pdf` (decisions pdf-0001, pdf-0002): the pure package, list and BOM
pages, harness pages (drawn cable blocks since pdf-0022), and the schematic pages from `fransys_render`, compiled by the
facade. Work package `page frame` (pdf-0003 to pdf-0005, pdf-0010): the frame, grid and
title block on every page, drawn as the Typst page background.
