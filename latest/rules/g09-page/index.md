# G09-PAGE

The drawing rule G09-PAGE and its detail rules.

## G09-PAGE

**Applies to:** every page, column, group, box and reference marker

Atoms (a symbol, a top and bottom pin pair, a bundle, a mated pair) stay whole; a column taller than the page is cut into pieces that each fit; a wide box wraps; rows stack while they fit (PAGE-CUT); every page carries the same frame and title block and no ink leaves the content box; a conductor leaving the page ends in a marker that names its far end, on the pin's free side. The cut reads the placed row measure, the larger over the rounds; a page's first row taller than the page is refused unless unbreakable.

## MARKER-FREE-SIDE

**Applies to:** every reference marker and every wired pin

A pin whose net is drawn on its page to its far end carries no marker; a marker stands on its pin's free side, the side no drawn wire uses. No wire of any kind crosses a marker box; the box is closed on all four edges, and a wire ending on its edge raises WIRE_OVER_REFERENCE; a stub's box shares no interior with a sibling fan's wire; the owner enters it only at the port cell of the pin its wire ends at (own_end). A wire against a text keeps off the text's closed box, as against a marker box (layout-0654). A reference never lies on a wire of its own pin. A reference continues straight out of its pin (down at an S pin). At a pin with a drawn wire and no free side the wire splits at a dot one wiring grid out: the reference goes straight on when the wire turns there, else it steps aside by the fewest grids that clear its box from the wire, and goes on along the pin's side. One reference a pin, a line for each far end. A mixed pin with no free side (ONE-SIDED-PIN, WHERE-WIRED) stands no marker on its own side: its undrawn conductors of a pin on a fan leave the trunk at the cut x by a leg of their own, one per pin, down below the bundle to a marker each, side by side; The legs cross the lower lanes at right angles, and a crossing is no join. A leg whose end would lie on another fan's trunk stands past it. A leg's run never lies along a footprint's pin tip; where no clear x lies before the first one on its lane, there is no leg: the loop hands that pin to the next cut, which ends it at the trunk end with the table's height held below the lane band. One pole has one end at a cut: a pole an arrow end stands for, but its lead, takes no stub of its own. A conductor whose far pin is a tap on its own fan's continued lane, in its drawn piece, is drawn: its pin takes no leg (CUT-CONTINUATION). A leg of a one-lane trunk whose stand lies inside the trunk span starts at its own stand, a T onto the trunk, never at the cut. A stub at a trunk end stands where its lane end stood at placement; a lane end that found no stand files REFERENCE_UNPLACED, never a silent stand. Markers on one side of a page whose boxes overlap stand staggered, no marker box sharing ink with another. A fed stub at a leg or trunk end whose first slot is blocked steps out along its side to the next free slot on a short lead wire from its stand (route_leads.lead_wires). A marker with no free slot stands at its preferred place while its drawn box is inside the page, and is reported as REFERENCE_STOOD_BLOCKED (INFO, looks class): one finding per stood marker, from the final round only, naming the marker and its page. A marker with no place inside the page is dropped as REFERENCE_UNPLACED. A lane whose own marker stands at its end is never the lead of another marker, whichever stood first. A marker that stands at a sibling of its end pin and steps out has a lead wire from that stand.

## PAGE-CUT

**Applies to:** every page, column, group, box

Atoms stay whole; a cut falls at the fewest conductors with a reference pair each; a column taller than the page is cut into pieces that each fit it, a tag pair at every cut, none for a copied terminal (it is drawn on each page); tag refs of one net that share a pin are one star and a pin holds one tag of its net (layout-0666); columns continue; a wide box wraps; a card keeps only the pieces of a cut column that meet its pins, the others follow it as free columns (layout-0602); a page is filled before the next begins: any row that fits under the rows above stands there, whatever its height, unless that cut has more conductors; rows share a top and a row is as tall as its tallest item; a block that stands in several rows is as tall as its tallest row (layout-0644); a measured rise counts only among the items that stood in one measured row, and re-bases to that row's top in any other window; nothing scales. A flag step holds the measured ink of what stands in it; a hung stub's room is where it hangs.

## CUT-STAND

**Applies to:** every page cut: its groups, its rows, its arrow ends

A page lists the groups of every symbol drawn on it in the authored order, a card's box counted at its card's first column; a group of untitled symbols only is left out, and a group the authored order does not name follows those it does. A column whose head or foot pin carries a fitted box adds the reach of that box beyond the plain marker to its height, up for a head and down for a foot; a box equal to the plain marker adds nothing. An arrow end stands only in a row where its fan has a trunk: two arrows of one fan that meet in a row with none become one arrow, and an arrow left with an end in such a row is dropped, the copy or the next page carrying the net. Two splits of the same cost give the earlier page more rows.

## STUB-STAND

**Applies to:** every stub a cut or a cross-document end stands

A stub stands only at an end that no arrow already carries. A bundle's stub stands at the trunk end of the first row of its fan, and a row reserves under its trunk the height of its tallest stub box. A bundle with a lone cut net gets one stub on each page, naming a subset of the pins of its nets. The pin ends of one net's stubs stand in one stub. A copied hub end on a page cut keeps one stub per pin for its conductors out of the set.

## TAG-STAND

**Applies to:** every tag a cut stands

The tag refs of one net that share a pin are one star: the first ref holds one end for each pin and page, and the others go. A tag stood at a pin of a row's fan holds its box and one grid under that row's trunk, and no other row. A column cut into pieces holds, at each piece end, the room of a tag's drawn box rounded up to the wiring grid, and a joint holds two ends. A width cut that joins a column gives each parted joint a tag pair on its net.

## BARE-CARD-2

**Applies to:** every card block with no column and no fan host that is wired by box pins to one card block

A card block with no column and no fan block that reaches it stands right after the one card block, bare or not, all its box-pin ends go to, and the cards of one host stand in the host's pin order. A bare host counts only when its other peers are all one-peer cards; a card of a chain, wired to two or more boxes, keeps its order and the unit's end.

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

## ROTATED-REFERENCES

**Applies to:** every dense row of pins whose wires leave the page

Each link marker's reference text runs vertically along its stub, reading bottom to top, so each marker is one text height wide. Pending: the one-text-height width is the symbol's fixed box today, not derived from the text.

## REFERENCE-TINTS

**Applies to:** every net reference marker in the PDF

A net reference gets one of eight light tints (fill; black text), the same net the same tint on every page; the text is unchanged. The tint set is fixed (`[look] ref_tints`) and none may read as a wire colour of the WIRE-COLOUR table. The overview zooms to individual pins and highlights what a clicked pin connects to. Follow-up (known-issue entry): the check that a tint never reads as a wire colour, and the overview highlight in the tint (it uses the accent colour today).

## PAGE-NUMBER

**Applies to:** every printed page number

A page prints one number, its place in its PDF counted from 1 on the first page, the cover included; the title block, every reference, the index, the outline and the viewer print it.

## IEC-WORDS

**Applies to:** every printed page, list or column heading

A printed page, list or column heading uses the IEC term for its concept, with its source in the decision record.

## COVER-REVISIONS

**Applies to:** a document's cover and its revision table

The revision table fills the cover and continues on the following pages with its header repeated; no row is cut. Pages after it count on.

## PDF-LINKS

**Applies to:** every printed reference to a place in the same PDF: a marker line and a where line

Each reference line is one invisible link over its text box that jumps to the cell of its target on that page, a cell of its own page too; a reference into another PDF, or an off stub's own line, has none.

## PAGE-TITLE

**Applies to:** every page title

A page title joins the entries of the groups drawn on the page, a nested unit by its title, in authored order; then first to last when one unit; then the lead and n more; the frame prints the first that fits. A terminal copy adds no group (fransys_layout.core.cut:_drawn_groups, layout-0605). A group's title prints on its first page of the set only; each later page prints it as `continued_heading`.

## TITLE-TEXT-CUT

**Applies to:** every title-block field and sheet-index title

A one-line title-block cell prints its whole text if it fits, else the first shorter form that fits, else the last form cut by character at the cell's width and ended with the listing's cut mark; the notice wraps by whole words and prints only the lines its cell holds; a sheet-index title follows the same rule against the title cell, and prints whole where the page has none.

## BARE-FRAME-PAGE

**Applies to:** every page whose sheet format cannot hold the title block, and every document's title block

A page whose title band is under the title block's height, or whose title width is under its width, is still drawn with its frame and reference grid only (no title block, page counter or logo; its index titles print whole), and its format is TITLE_BLOCK_NO_ROOM, naming the format and the missing millimetres; a text height whose label and value stack needs a taller band than the format's is the ERROR TITLE_BLOCK_STACK_OVERLAP, naming both bands; a cut field is TITLE_BLOCK_TEXT_OVERFLOW and a notice over its cell TITLE_BLOCK_NOTICE_OVERFLOW; each text names the action that removes it.

## DRAWING-SVG-TEXT

**Applies to:** every drawing's SVG, its texts and the Bridge pieces

A drawing's SVG is written by the one sheet helper, sized to its area or, when the caller gives the paper and its content box, to the paper with the drawing translated to the content box; the frame and the Bridge pieces use the same helper. A drawn text is one text tag in the label style, placed by the corner and anchor of its box and turned when it says so, after the symbols and wires. The Bridge column of a terminal list is drawn from two pieces, a lane's line (3 mm wide) and a member row's tick (2 mm wide), each a symbol in the table's rule pen; the set is closed.

## REFERENCE-PAIR

**Applies to:** every conductor whose drawn path breaks: a page cut, a row wrap, a body between its ends, a lost route

A conductor whose drawn path breaks ends in a reference pair naming the far end's place; the break kind is the case. A page cut ends in the pair of its cut. A row that wraps to a lower band on the same page continues by an arrow pair naming the other band's cell, the only same-page reference besides a tag pair; a parted joint whose pieces share a page gets a TAG pair on its net (layout-0663). A net whose box pins stand on both halves of one two-sided box, or whose pin on one half meets a column hung on the other, and that has no terminal, is a tag pair, never a wire round the box (core option tag_across_body, layout-0440); el gives one TAG_ACROSS_BODY per box that names the coils to stand side by side (el-0081). On a card too wide for its page, a column of the other edge that shares a net with the kept columns of a cut edge has no path round the card: it stands on a later page, joined by a tag pair (el-0101; CARD_OVERFULL). Every connection the router did not draw, a page crossing or a lost route alike, is drawn as a reference (a tag pair between two pins, a stub at a pin naming the far end) by the one reference planner with its room reserved; designations and texts come last. A lost route re-enters the routing as a fact and is planned in the next round. One INFO WIRE_AS_REFERENCE per fallback; no wire kind is a special case.

## TAG-NAMES-FAR-END

**Applies to:** every tag end at a pin with a conductor to a pin outside the drawing set

A tag end at a pin wired out of the set keeps its page and cell and prints each far end out of the set as a line after its target lines; no stub stands at that pin. The tag's box holds those lines (fransys_layout.core.geometry:tag_boxes); its text is printed by the model's derive only (marker_text._own_text). An arrow or a copy at such a pin keeps its stub (KI1069-B).

## MARKER-STAND

**Applies to:** every reference marker a page stands

A marker stands at the first slot outward from its stand along its side that is on the page and clear of other nets' pins and lead ends, of texts, markers and foreign wires; a pin's marker takes only a slot inside its symbol's row band. With no clear slot it stands blocked at its first slot, overlapping, while its drawn box is inside the page, else it is not drawn and asks room. A blocked marker moves on just past the nearest text, marker or wire its box meets, by whole grids. A marker a fixed wire arrives at from behind it stands unmoved, except a stub at a leg or trunk end, and a marker whose box lies on another marker alone, which step out on a lead. A marker whose lane end found no stand is not drawn and asks room.

## NARROW-VIEW

**Applies to:** every symbol that has a narrow view

A symbol with a narrow view that stands in a row wider than the page between its side margins is drawn in that view, the page laid out again, and it stays narrow.

## ALIGN-RETRY

**Applies to:** every page's level alignments and foreign clearances

A page whose foreign clearances the alignments refuse is solved again, its tangled trunks' legs hanging loose under them and a pushed attached column hanging at least the shortest wire below. A level alignment or leg alignment that cannot hold is dropped and reported as ALIGN_DROPPED, naming it; a page no retry solves is refused, naming the ring of symbols.

## WIDEN-FLOORED

**Applies to:** every gap beside a blocked label

The gap beside a blocked label is widened to the label's width and the pages are cut again with it. Where that cut leaves a page over, or a row no pitch can hold, the pages are cut without it and the label stays blocked: a label never costs a page its fit.

## OPTION-FIELDS

**Applies to:** every page, column, label and reference marker

The layout core names no turn, corner or view of its own: the caller passes them as option values. A page count that grows a digit swaps in the wider where-texts and routes again, the digits only rising and capped at the widest set passed (until MEASURE-LOOP: this breaks TEXT-BOX-MEASURED). A blocked label may move up to the passed number of standing labels, each once to a free place, before the pages are cut again. A designation takes the first free corner of its symbol in the passed order, top left by default. A marker's box turns to face the side of its pin by the passed turn for each side. Pieces that a cut leaves apart and that must join stand as references, not announced as a lost path.

## BLOCK-DIAGRAM-CUT

**Applies to:** every block diagram column

A column taller than the sheet continues on the next sheet; each line to a moved box ends in a reference marker on both sheets naming the far end.

## BOX-WRAP-PIECES

**Applies to:** every fan or column wider than the page row

A keep-whole fan or column wider alone than the page row wraps at a column onto a second row of the same page, never fails and never runs off the page (layout-0309, layout-0464).

## PAPER-FORMATS

**Applies to:** every drawing's paper

Drawings print on A3 or A2 landscape; any other format or a portrait sheet is refused (SHEET_FORMAT_NOT_SUPPORTED, and a SettingsError for a TOML [paper.formats] table).

## FUNCTION-BLOCK-DRAWS-ITS-WIRES

**Applies to:** every function of a device with two functions or more, wired in a function block

A function whose wires were all made in one function block B, not its device's block, is drawn in B when B draws a function of its own by home membership; wired in two blocks, or in a block that draws nothing, it stays in its device's block. An authored d.layout.draw_in wins. A function block that holds only a connection draws nothing of its own. A function of kind TERMINAL, SUPPLY, CONNECTOR or PLC_CHANNEL is drawn with its item and never follows its wires (derive.drawn_groups._DRAWN_WITH_ITEM).

## TEXT-HIDES-TEXT

**Applies to:** every pair of things on one page that each carry reader text: reference markers, texts, outline labels and slot strings

No two things that each carry reader text overlap with positive area; a marker's slot ink is the marker, and two reader-text slots of one symbol that overlap make a pair; a slot pair that is graphics, not reader text, stays OVERLAP. Counted as TEXT_HIDES_TEXT, one member per pair.

## FAN-HEAD-WITH-LEGS

**Applies to:** every fan head on a page cut

A fan head stands with its legs.

## PAGE-ROLE-FALLBACK

**Applies to:** every page

A page takes the role of its first group; a page with no group is a control page and its key reads ungrouped.

## PAGE-REDRAW-MERGE

**Applies to:** every page finished with markers

Finishing the drawings returns the pages already drawn, each with its area, wires and texts unchanged and its marker symbols appended after its old symbols; a page not drawn is absent from the result.
