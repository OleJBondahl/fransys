# PAGE

The drawing rule PAGE and its detail rules.

## PAGE

**Applies to:** every page

A page holds whole things and stands alone: a function group stays whole when it fits; what does not fit is cut at the fewest conductors. Nothing is scaled. Every page has the same frame and title block.

## PAGE-CUT

**Applies to:** every page, column, group, box

Atoms stay whole; a cut falls at the fewest conductors with a reference pair each; a column taller than the page is cut into pieces that each fit it, a tag pair at every cut, none for a copied terminal (it is drawn on each page); tag refs of one net that share a pin are one star and a pin holds one tag of its net (layout-0666); columns continue; a box whose card passes the page is drawn as the fewest equal parts that fit, in marking order, each with the box's tag, the same parts in every set; a card keeps only the pieces of a cut column that meet its pins, the others follow it as free columns (layout-0602); a page is filled before the next begins: any row that fits under the rows above stands there, whatever its height, unless that cut has more conductors; rows share a top and a row is as tall as its tallest item; a block that stands in several rows is as tall as its tallest row (layout-0644); a measured rise counts only among the items that stood in one measured row, and re-bases to that row's top in any other window; nothing scales. A flag step holds the measured ink of what stands in it; a hung stub's room is where it hangs.

## ROW-SPREAD

**Applies to:** every justified row of blocks

A row spreads its slack equally over every gap, the two page edges included.

## ROW-ON-GRID

**Applies to:** every column, box pin and symbol the row solver places

The row solver's positions are whole wiring cells: the symbol layer grows each body and keep-out reach outward to the grid once, so the graph sums whole cells and a lead and the rail it meets share one x.

## PAGE-FRAME

**Applies to:** every PDF page

The same frame and title block with one page cell; sheet per kind; margin, bands and inset from settings; no content leaves the page frame. The reference band, top and bottom of the content at constant height, is page-frame data of the sheet, not reserved text room.

## CHAIN-COLUMN-TALL

**Applies to:** every path taller than its column

A path taller than its column continues at the top of the next column, then the next sheet, with one marker pair per wire; the cut falls between elements. This is the PAGE-CUT rule for a chain.

## TITLE-TEXT-CUT

**Applies to:** every title-block field and sheet-index title

A one-line title-block cell prints its whole text if it fits, else the first shorter form that fits, else the last form cut by character at the cell's width and ended with the listing's cut mark; the notice wraps by whole words and prints only the lines its cell holds; a sheet-index title follows the same rule against the title cell, and prints whole where the page has none.

## BARE-FRAME-PAGE

**Applies to:** every page whose sheet format cannot hold the title block, and every document's title block

A page whose title band is under the title block's height, or whose title width is under its width, is still drawn with its frame and reference grid only (no title block, page counter or logo; its index titles print whole), and its format is TITLE_BLOCK_NO_ROOM, naming the format and the missing millimetres; a text height whose label and value stack needs a taller band than the format's is the ERROR TITLE_BLOCK_STACK_OVERLAP, naming both bands; a cut field is TITLE_BLOCK_TEXT_OVERFLOW and a notice over its cell TITLE_BLOCK_NOTICE_OVERFLOW; each text names the action that removes it.

## BLOCK-DIAGRAM-CUT

**Applies to:** every block diagram column

A column taller than the sheet continues on the next sheet; each line to a moved box ends in a reference marker on both sheets naming the far end.

## SHEET-HINT

**Applies to:** every group named by fr.layout.sheet

The groups of one sheet call stand together on a run of pages no other group enters; a run no page holds whole gives SHEET_OVERFLOWS naming the fix; a call acts in the drawing sets of the unit that made it.

## BOX-WRAP-PIECES

**Applies to:** every fan or column wider than the page row

A keep-whole fan or column wider alone than the page row wraps at a column onto a second row of the same page, never fails and never runs off the page (layout-0309, layout-0464).

## PAPER-FORMATS

**Applies to:** every drawing's paper

Drawings print on A3 or A2 landscape; any other format or a portrait sheet is refused (SHEET_FORMAT_NOT_SUPPORTED, and a SettingsError for a TOML [paper.formats] table).

## PAGE-ROLE-FALLBACK

**Applies to:** every page

A page takes the role of its first group; a page with no group is a control page and its key reads ungrouped.

## PAGE-REDRAW-MERGE

**Applies to:** every page finished with markers

Finishing the drawings returns the pages already drawn, each with its area, wires and texts unchanged and its marker symbols appended after its old symbols; a page not drawn is absent from the result.
