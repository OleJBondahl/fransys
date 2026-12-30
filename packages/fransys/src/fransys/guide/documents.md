# Add documents to a build

> Offline copy. Read the official docs for your version at https://fransys.bondahl.no/X.Y.Z/ (X.Y.Z is `fransys.__version__`), or https://fransys.bondahl.no/X.Y.Z/llms.txt. Use this copy only offline.

A `Document` record is what turns an authored design into a printable deliverable. `fr.document`
authors one such record as a `Draft`. Pass it to `fr.build(d, doc)` next to the design `d`;
the model does the rest at layout and write time.

Needs: a design ([Authoring a design](authoring.md)).

## Name, pages, cover and notes text

`fr.document(name, covers, pages=..., cover=None, logo=None, notice="")` takes the file's name,
what the document covers and its page kinds. `name` is the PDF's file name and the document's key;
two documents with one name are refused. `covers` is a unit, a location or `None` for the whole
system (see [Subjects](#subjects)). `pages` is a tuple of `fr.PageKind`; the order in the PDF is
fixed: the cover, the drawings, then the notes, the index and the lists. A list page with no rows
is left out.
`cover` is a path to a Markdown file, required when `pages` holds `COVER` and refused when it does not. It is read verbatim and stored on the model; any number of documents may share one cover path. A
missing `cover` is a `FileNotFoundError` naming the path. A file beside it, named the cover's
stem plus `.notes.md`, is read automatically when present and becomes the document's notes
page. There is no separate `notes` parameter. A missing notes file is not an error; it just
means no notes page. `cover` and `logo` take a `pathlib.Path`; `logo` is an optional SVG for the title block's logo cell, read the same way; leaving it out (the
default) leaves that cell empty. `notice` is the text of the title block's IP notice cell, printed
on every page of that document; `""` (the default) leaves the cell empty. On A3 the cell is about 92 mm wide and holds about 370 characters at the label size. A longer notice gives `TITLE_BLOCK_NOTICE_OVERFLOW`. Customer and Author are narrower than with no notice. A unit released alone
needs no `d.project` for either; its Author cell prints `created` of the unit's current revision, a project document's the project's `author`. `d.project(notice=...)` raises: the notice moved here.

Fransys names no audience and no default PDF: you declare every one. Two common sets of pages:

| page kind | a cabinet | the whole system |
|---|---|---|
| `COVER` | yes | yes |
| `BLOCK_DIAGRAM` | no | yes |
| `SCHEMATIC` | yes | yes |
| `HARNESS_DRAWING` | no | yes |
| `NOTES` | yes | yes |
| `PAGE_INDEX` | yes | yes |
| `PLC_LIST` | yes | no |
| `TERMINAL_LIST` | yes | no |
| `CONNECTOR_LIST` | yes | no |
| `CABLE_LIST` | no | yes |
| `CORE_LIST` | no | yes |
| `PARTS_LIST` | yes | yes |

`CORE_LIST` is the core list, after the cable list. It is one table over all the cables the document draws, then the single wires of its harnesses, with one row per core or wire, spares included. The columns are Designation, Type, Core, Pair, From, Pin, To, Pin and Note; a core on a terminal prints the terminal. Equal consecutive cells of one cable merge into one cell, and a heavier rule stands above each cable. A cable longer than 40 rows is cut into pieces that each name it. A wire row has no core number; its Type is its colour and size. It prints the rows `cores.csv` writes. A document that draws no cable and no harness wire gets no page and one `DOCUMENT_EMPTY_LIST` INFO.

The cover starts on page 1, and the drawings start after its last page: a long revision table continues on further cover pages.

`PageKind.PAGE_INDEX` is a "Pages" page after the notes that lists each
drawing page with its title and its PDF page. It prints from two pages. The PDF is navigable and
prints the same. Cross references and Pages rows are invisible links. The outline lists pages and
devices. A page has one number: its place in its PDF, counted from 1 with the cover as page 1. Every reference,
the Pages page, the outline and the viewer print it. The title block prints it as `m of N`, with the
PDF's page count.

```python title="design.py"
from pathlib import Path
from typing import NamedTuple

import fransys as fr
from fransys.colours import BK



class Cabinet(NamedTuple):
    pass


@fr.unit(
    "terminal-cabinet",
    revision=1,
    interface_version=1,
    date="2026-02-02",
    text="First",
    by="XX",
    title="Terminal cabinet",
    number="TC-1",
)
def terminal_cabinet(c):
    x1 = c.terminal_strip("X1", "DEMO-TB-2.5", 2, description="Field strip")
    f1 = c.device("F1", "DEMO-FUSE-ABAT")
    fr.series(x1, f1.element, x1, wire=(BK, 1.5))
    return Cabinet()


d = fr.design("demo_parts")
d.add(terminal_cabinet, "U1")

cover = Path("cabinet.md")
cover.write_text("# Cabinet\n", encoding="utf-8")
Path("cabinet.notes.md").write_text("Site notes for the installer.\n", encoding="utf-8")

K = fr.PageKind
cabinet_pages = (K.COVER, K.SCHEMATIC, K.NOTES, K.PAGE_INDEX, K.PLC_LIST, K.TERMINAL_LIST, K.CONNECTOR_LIST, K.PARTS_LIST)
cabinet_document = fr.document("terminal-cabinet", "terminal-cabinet", pages=cabinet_pages, cover=cover)
result = fr.build(d, cabinet_document)
findings = fr.check(result)
assert not [f for f in findings if f.severity in (fr.Severity.ERROR, fr.Severity.WARNING)]
written = fr.write(result, Path("out"))
assert any(p.suffix == ".pdf" for p in written)
```

`out/` now holds one PDF for the cabinet, with the cover and notes text on their own pages
ahead of the schematic.

### Cover and notes Markdown

A cover file and a `<stem>.notes.md` file use a small Markdown subset. Anything outside it is an
`ERROR` (`MARKDOWN_UNSUPPORTED`, one finding per line), and `fr.write` raises and writes nothing.

Supported:

| Construct | Write it as | Notes |
|---|---|---|
| Heading | `#`, `##` or `###`, one space, then the text | Levels 1 to 3 only. |
| Paragraph | plain lines | Consecutive lines join into one paragraph with a space; a blank line ends it. |
| Bulleted list | one `- text` per line | Only `-`. No nesting. Printed with a bullet. |
| Numbered list | one `1. text` per line | Any number then `. `. No nesting. Printed numbered from 1, whatever you typed. |
| Bold | `**text**` | Opens before a non-space, closes after one: `a * b * c` stays as typed. |
| Italic | `*text*` | Same rule. |
| Table | a header row, a `\| --- \|` row, then body rows, each line starting with a pipe | Every row has the header's cell count; bold and italic work in a cell; write `\\|` for a pipe in a cell. Columns are equal width. A table that is not so shaped gives `MARKDOWN_UNSUPPORTED` (`table`), one finding per row. |

Characters such as `#`, `*`, `_`, `@`, `<` and `$` print as you type them, except `<` before a letter or `/` with a later `>` on the line, which is raw HTML.
Any other line is a paragraph.

Not supported (each gives `MARKDOWN_UNSUPPORTED` naming the construct and the line):

| Construct | Message names | Write instead |
|---|---|---|
| Code fence (a line starting with three backticks) | `code fence` | Plain paragraphs. |
| Block quote (a line starting with `>`) | `block quote` | A plain paragraph. |
| Nested or indented list | `indented list` | A flat list. |
| Heading level 4 or deeper | `heading level N` | `###` or bold text. |
| Image `![alt](path)` | `image` | Put the picture on a drawing. |
| Link `[text](url)` | `link` | Write the address as plain text. |
| Inline code in backticks | `inline code` | Plain text. |
| Raw HTML (`<tag>`) | `raw HTML` | Plain text. |

The cover and the notes use the same subset. The check reads the stored text, so the error appears in `fr.check(result)`,
not when the file is read, and `fr.write` raises on it. An earlier build ERROR stops layout and hides this check.

## Title block field widths

A title block field longer than its cell is cut and gives `TITLE_BLOCK_TEXT_OVERFLOW`; so does a `[words]` label. The limit is the cell's width, not a character count. The table is for A3 at the default text heights.

"Always fits" counts capital W; "typical" counts mixed running text. Customer and author have two cells: without and with a notice.

| field | width mm | always fits | typical |
|---|---|---|---|
| title (bold) | 218 / 169 | 64 / 49 | 120 / 93 |
| number, scope | 53 | 17 | 33 |
| revision, revision date | 33 | 10 | 20 |
| customer | 58 / 43 | 19 / 14 | 36 / 26 |
| author | 58 / 24 | 19 / 7 | 36 / 14 |
| page title | 98 | 32 | 61 |

## Subjects

A document's `subject` is a unit or a place where units stand. It is one of:

- A location handle, what `d.location(...)` returns: a place where units stand.
- A unit release's name, a plain `str`, such as a cabinet's: resolved to the one instance of that release at build
  and write time, not at the `fr.document` call itself.
- What `d.add(...)` returned: that one unit instance. Use it when a release stands more than once, since a name
  then matches several units and `DOCUMENT_UNIT_UNRESOLVED` follows.
- A unit or location `Id`.

Any other value, such as a device handle, an item `Id` or a bare design, is a `TypeError` at the call. The cabinet example above
passes its release name. A unit added with `d.add(fn, "U1")` is named by its release name:

```python title="design.py"
class Io(NamedTuple):
    X1: fr.Device


@fr.unit("demo-io-board", revision=1, interface_version=1, date="2026-02-02", text="First", by="XX")
def board(u):
    x1 = u.device("X1", "DEMO-CONN-2P", interface=True)
    x2 = u.terminal_strip("X2", "DEMO-TB-2.5", 3)
    h1 = u.device("H1", "DEMO-LAMP-24")
    fr.series(x2, h1.lamp, x2, wire=(BK, 0.5))
    return Io(x1)


d2 = fr.design("demo_parts")
d2.add(board, "U1")
board_document = fr.document("demo-io-board", "demo-io-board", pages=cabinet_pages, cover=cover)
board_result = fr.build(d2, board_document)
assert not [f for f in fr.check(board_result) if f.severity is fr.Severity.ERROR]
assert any(p.name == "demo-io-board.pdf" for p in fr.write(board_result, Path("out1")))
```

The PDF is named by the document, `demo-io-board.pdf`.
A unit placed several times gets its PDF the same way, from a build of the unit alone: the set `fr.write(result, out_dir, unit="demo-io-board")` writes for it holds lists only.

What `d.add` returned names its instance, so a document can follow the instance rather than the release name:

```python title="design.py"
d3 = fr.design("demo_parts")
placed = d3.add(board, "U1")
placed_document = fr.document("demo-io-board-U1", placed, pages=cabinet_pages, cover=cover)
placed_result = fr.build(d3, placed_document)
assert not [f for f in fr.check(placed_result) if f.severity is fr.Severity.ERROR]
```

A release added more than once resolves by name to no single unit. Name each instance by what `d.add` returned, and give each placement's document its own name.

## Which document prints a set

A drawing set holds the items of one place. A by-others device is one authored with `external=True`. It never prints on a unit's PDF
because a unit's strips feed it.

A set of by-others items prints on the document for its place. Without one it prints on the system document, which
covers `None`, the whole system. A document that covers a unit, with `BLOCK_DIAGRAM` or `CABLE_LIST` in its pages, shows that unit's own cables. The system document's heading and the where-texts into it name the project title (d.project).
A document's schematic pages follow its block diagram sheets. A design with a system document and no `d.project` is refused with `SYSTEM_DOCUMENT_NO_PROJECT`.
A system document's list leaves out what is inside a unit that has its own document: the wire, designation and PLC lists and the ring-out sheet. Such a unit is one row in the designation list, with its designation, reference and title, when none of its own rows stays.

A set of your own devices outside a unit prints on the unit whose strips feed it. A set that no document prints is `UNPRINTED_SET`.

A unit's own set prints on the unit's document, else on the nearest documented unit above it. It never prints on the system document, which shows a unit as its boundary only.
A unit with no document of its own gives `UNPRINTED_SET`, unless you place it with `d.add(unit, "U1", from_release=True)`: its own release then prints its interior, and the system document shows its boundary. A wire from such a unit is drawn on the page of the place its pins stand in; where no document prints that page, the build gives `CONNECTION_NOT_DRAWN`.
`fr.release` of a unit with no document is refused with `RELEASE_UNIT_UNPRINTED`, and a placed unit with no stored release with `RELEASE_NESTED_UNRELEASED`.

A by-others item at the place of an own device that a unit feeds stays on that unit's PDF.

A reference into the system document names the design's title.

## List pages

The terminal, PLC, connector, wire-label and designation lists flow in two columns. The cable list and the parts list take the full width. A row never splits. A table that reaches a column foot continues in the next column or page under its heading with " (cont.)". A split leaves at least two rows on each side, else the table moves whole. A long token breaks only at a hyphen or a slash. The cover's revision table stands one padding above the title block.

The connector list prints one table per wired connector, headed by its designation, with a row per pin: Pin, Net, Mate and Ends. A device's description stands under its first table only. A connector with no wired pin has no table. It is one line after the tables: its designation, `no pin wired` and the description. Equal lines print once. The list prints with `PageKind.CONNECTOR_LIST`. A pin no wire inside the unit reaches is not drawn on the unit's own pages, and its row in the connector table is where it shows. A cabinet document with no connector reports an INFO `DOCUMENT_EMPTY_LIST`, as it does for terminals.

## Cable drawings

A `HARNESS_DRAWING` page draws each cable as one block, and a harness as one block around its cables and single wires. A block has its end boxes with their pins, a box per cable with its heading, and one wire per core. A core whose two ends stand in one row is a short link at that row. Two cores on one pin stand side by side in the pin's cell. A cable's or harness's block wider than the page is drawn in parts, one under another. The cut is between cables where it can be. Each part of a harness has its dashed box and name. A harness whose cables interleave is not drawn yet. A block too tall for one page is not drawn either. A document that shows one of these stops with
`DOCUMENT_NO_DRAWINGS`, whose message says to split the harness.

A `TERMINAL_LIST` page lists the terminal strips its document covers: a unit's own, a location's, or on the system document those no unit owns. The connector list does the same with connectors. A list with no rows prints no page.

## Cable drawings or a core list

A cable that the core list tells in full needs no drawing; a harness that splits is worth one. `covers` takes a non-empty tuple of cables and harnesses, and the document covers exactly those. A cable in a harness is named through its harness. Such a document takes `COVER`, `NOTES`, `CONTENTS`, `HARNESS_DRAWING`, `CABLE_LIST` and `CORE_LIST`; names in it are absolute, as in a system document. A cable or harness may stand in any number of documents.

```python title="cables.py"
import fransys as fr

d = fr.design("demo_parts")
d.project(title="Plant", number="P-1", customer="Example Co", author="AB", revision=1)
d.revision(1, date="2026-01-01", text="First issue", created="AB")

simple = d.cable("W1", "DEMO-CBL-3X0.34", length_m=1)
wh2 = d.harness("WH2")
p1 = d.device("P1", "DEMO-HSG-4F", parent=wh2, contacts="DEMO-CRIMP-F")
p2 = d.device("P2", "DEMO-HSG-4F", parent=wh2, contacts="DEMO-CRIMP-F")
a, b = d.device("P8", "DEMO-HSG-4F"), d.device("P9", "DEMO-HSG-4F")
simple.core(1, a.x1[1], b.x1[1])
fr.series(p1.x1[1], p2.x1[1], wire=(fr.colours.RD, 0.5))

cables = fr.document("cables", None, pages=(fr.PageKind.CABLE_LIST, fr.PageKind.CORE_LIST))
harness = fr.document("harness WH2", (wh2,), pages=(fr.PageKind.HARNESS_DRAWING, fr.PageKind.CORE_LIST))
result = fr.build(d, cables, harness)
assert "CABLE_NOT_SHOWN" not in {f.code for f in fr.check(result)}
```

A document over a unit or over `None` draws every cable it covers when it asks for `HARNESS_DRAWING`: with simple cables, leave that page kind out. A cable or harness that no document draws, or gives in a `CORE_LIST`, is `CABLE_NOT_SHOWN`; a `CABLE_LIST` alone names no pin and does not count. A cable inside a unit taken from a release is shown by that release.

## Block diagrams

A `BLOCK_DIAGRAM` page draws a reading as boxes joined by one line per cable. The line carries the
cable's designation, and a tab names the strip or connector it lands on. A system document
with `BLOCK_DIAGRAM` carries the page after the notes: its boxes are the top-level units and items, its lines the
top-level cables.  A reading with no cable line
gets no page.

The page is A2 landscape, 594 x 420 mm, with a 12 x 8 frame; the other pages keep the
document's sheet. A diagram wider than one sheet continues on the next, and a line cut between
sheets ends in a reference naming the other sheet. A kept page whose diagram cannot be drawn stops the
export with `DOCUMENT_NO_DRAWINGS`.

## One PDF is one drawing

Each `fr.document(...)` call, and each resulting PDF, is one drawing: a cabinet schematic or a
cable drawing, never several combined into one file. A unit follows the
same rule at the unit's own level: a unit is one physical thing in one place, so its own items
make one drawing set. **A unit's drawings take the unit as subject; an item inside a unit is not a
drawing.** Places only split drawing sets at the top level, outside any unit.

Concretely: naming the unit's release (as `"demo-io-board"` above) draws that unit's one
schematic. Naming a device that sits inside a unit (`X1`, not the unit) matches no
drawing set at all. That is because its layout belongs to the unit, not
to the bare device. A schematic with nothing to draw adds no page and no finding while
the document has another content page (a list with rows, a cable drawing, a block diagram).
With none, `check` reports `DOCUMENT_NO_DRAWINGS` (an `ERROR`), and `write`
turns any `ERROR` into `fr.BuildFailedError` with no export written. The cable-drawing and diagram messages
of `DOCUMENT_NO_DRAWINGS` stay `ERROR`s whatever else the document holds.


The fix is never to add pages or merge drawings by hand: name the unit's release as the
document's subject, as the unit example on this page does.

## Related

- [Building a design](build.md): the build that takes the document.
- [Settings](settings.md): paper and words.
