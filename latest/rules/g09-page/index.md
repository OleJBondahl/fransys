# G09-PAGE

The drawing rule G09-PAGE and its detail rules.

## G09-PAGE

**Applies to:** every page, column, group, box and reference marker

Atoms (a symbol, a top and bottom pin pair, a bundle, a mated pair) stay whole; a column taller than the page is cut into pieces that each fit; a wide box wraps; rows stack while they fit (PAGE-CUT); every page carries the same frame and title block and no ink leaves the content box; a conductor leaving the page ends in a marker that names its far end, on the pin's free side. The cut reads the placed row measure, the larger over the rounds; a page's first row taller than the page is refused unless unbreakable.

## MARKER-FREE-SIDE

**Applies to:** every reference marker and every wired pin

A pin whose net is drawn on its page to its far end carries no marker; a marker stands on its pin's free side, the side no drawn wire uses. No wire of any kind crosses a marker box; the box is closed on all four edges, and a wire ending on its edge raises WIRE_OVER_MARKER; a stub's box shares no interior with a sibling fan's wire; the owner enters it only at the port cell of the pin its wire ends at (own_end). A wire against a text keeps off the text's closed box, as against a marker box (layout-0654). A reference never lies on a wire of its own pin. A reference continues straight out of its pin (down at an S pin). At a pin with a drawn wire and no free side the wire splits at a dot one wiring grid out: the reference goes straight on when the wire turns there, else it steps aside by the fewest grids that clear its box from the wire, and goes on along the pin's side. One reference a pin, a line for each far end. A mixed pin with no free side (ONE-SIDED-PIN, WHERE-WIRED) stands no marker on its own side: its undrawn conductors of a pin on a fan leave the trunk at the cut x by a leg of their own, one per pin, down below the bundle to a marker each, side by side; The legs cross the lower lanes at right angles, and a crossing is no join. A leg whose end would lie on another fan's trunk stands past it. A leg's run never lies along a footprint's pin tip; where no clear x lies before the first one on its lane, there is no leg: the loop hands that pin to the next cut, which ends it at the trunk end with the table's height held below the lane band. One pole has one end at a cut: a pole an arrow end stands for, but its lead, takes no stub of its own. A conductor whose far pin is a tap on its own fan's continued lane, in its drawn piece, is drawn: its pin takes no leg (CUT-CONTINUATION). A leg of a one-lane trunk whose stand lies inside the trunk span starts at its own stand, a T onto the trunk, never at the cut. A stub at a trunk end stands where its lane end stood at placement; a lane end that found no stand files MARKER_UNPLACED, never a silent stand. Markers on one side of a page whose boxes overlap stand staggered, no marker box sharing ink with another. A fed stub at a leg or trunk end whose first slot is blocked steps out along its side to the next free slot on a short lead wire from its stand (route_leads.lead_wires). A marker with no free slot stands at its preferred place while its drawn box is inside the page, and is reported as MARKER_STOOD_BLOCKED (INFO, looks class): one finding per stood marker, from the final round only, naming the marker and its page. A marker with no place inside the page is dropped as MARKER_UNPLACED.

## PAGE-CUT

**Applies to:** every page, column, group, box

Atoms stay whole; a cut falls at the fewest conductors with a reference pair each; a column taller than the page is cut into pieces that each fit it, a tag pair at every cut, none for a copied terminal (it is drawn on each page); tag refs of one net that share a pin are one star and a pin holds one tag of its net (layout-0666); columns continue; a wide box wraps; a card keeps only the pieces of a cut column that meet its pins, the others follow it as free columns (layout-0602); a page is filled before the next begins: any row that fits under the rows above stands there, whatever its height, unless that cut has more conductors; rows share a top and a row is as tall as its tallest item; a block that stands in several rows is as tall as its tallest row (layout-0644); a measured rise counts only among the items that stood in one measured row, and re-bases to that row's top in any other window; nothing scales. A flag step holds the measured ink of what stands in it; a hung stub's room is where it hangs.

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

## REFERENCE-PAIR

**Applies to:** every conductor whose drawn path breaks: a page cut, a row wrap, a body between its ends, a lost route

A conductor whose drawn path breaks ends in a reference pair naming the far end's place; the break kind is the case. A page cut ends in the pair of its cut. A row that wraps to a lower band on the same page continues by an arrow pair naming the other band's cell, the only same-page reference besides a tag pair; a parted joint whose pieces share a page gets a TAG pair on its net (layout-0663). A net whose box pins stand on both halves of one two-sided box, or whose pin on one half meets a column hung on the other, and that has no terminal, is a tag pair, never a wire round the box (core option tag_across_body, layout-0440); el gives one TAG_ACROSS_BODY per box that names the coils to stand side by side (el-0081). On a card too wide for its page, a column of the other edge that shares a net with the kept columns of a cut edge has no path round the card: it stands on a later page, joined by a tag pair (el-0101; CARD_OVERFULL). Every connection the router did not draw, a page crossing or a lost route alike, is drawn as a reference (a tag pair between two pins, a stub at a pin naming the far end) by the one reference planner with its room reserved; designations and texts come last. A lost route re-enters the routing as a fact and is planned in the next round. One INFO WIRE_AS_REFERENCE per fallback; no wire kind is a special case.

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
