# VIEW

The drawing rule VIEW and its detail rules.

## VIEW

**Applies to:** every view and drawing set

A view shows what its subject needs and nothing above it; what it does not explain is a box with only the terminals wired on that page. Each drawing set is printed by one document. Equipment by others is out of the BOM.

## DRAWING-SUBJECT

**Applies to:** every drawn symbol and every owned text

Every drawn symbol and every owned text maps to its subject function through fransys_el.drawn_subjects; a free text has none.

## UNIT-SCOPE

**Applies to:** every document, page, list

One unit per document; nested units black boxes; nothing above; stubs at the boundary; system copies fill; by others framed on system and top-level pages only, never on a nested unit's pages; own identity. Each drawing set is printed by exactly one document: a unit's set by the nearest enclosing unit with a document (a nested unit with its own document only there, as a boundary in its parent), a top-level set by the document of its own place (the design root counts as a unit; no climb through places), else by the documented unit whose strips feed one of its own items; the feed never lands on or passes an item by others, else, for a top-level set only, by the system document; a unit set never prints on the system document. A set in a documented unit never also takes a place document. A set no document covers is an UNPRINTED_SET error. A terminal reached from other sets its own document prints is drawn in each; a conductor into another document stays a stub.

## UNIT-BOUNDARY-PINS

**Applies to:** every unit with an interface

Any named function pin may be a unit boundary (PLC channel, coil pin, supply output), declared by function name, or true for every function. The parent page's black box prints each boundary pin as a pin cell, like a terminal. A cable to a boundary pin is wired to its pin cell on the parent page; the unit's own page keeps the cable's far end as a stub, or its power symbol; a parent page does not name a pin inside a unit that a document prints or a release holds: the stub goes and the wire is read in the unit's own document. A unit with no printed document keeps its stub. A mated or interface pin is always named. BOUNDARY_KIND is retired.

## REPLICA-SET

**Applies to:** every conductor to a unit boundary pin

A boundary pin's replica stands in the lowest common unit set of the conductor's two ends: two sibling nested units' pins wired in their parent are both pin cells, wired, on the parent's page; each unit's own page keeps its stub, or its power symbol where the pin is on a supply net, and names the pin's cell on the parent page. A released unit and anything outside it share no unit: each pin cell stands in the printed field set of its place.

## FEEDER-STUB

**Applies to:** every cabinet feeder sheet

A cabinet's feeder sheet ends at the terminals with the cable stub naming the far end; it draws no dashed field device. The system folder shows far ends.

## CABLE-DRAWING

**Applies to:** every cable on a cable page

A cable box with heading and core rows; the unit end on top in core order; the far end's pins in the order their cores land on top, free pins after them in pin order; packed by part. A row link (a core whose two ends stand in one row) is drawn at the row, outside the box, and its text names its cable (`-W1:3 GY`) or, for a single wire, is the wire's own; the block check compares that text with the model's. A document draws the block of every cable and harness of its reading, cabled or not; a harness no document draws is a WARNING naming the document to add. A lone cable's block wider than the page body is the fewest near-equal parts that fit, stacked in one block; each part with a core repeats the end tags and the cable's name, a part of free pins only shows its connector, and a bracketed pair is never cut. A cable block the placer cannot route or the page cannot hold has no page and is an ERROR naming its designation.

## BLOCK-DIAGRAM

**Applies to:** every block diagram

Units as boxes; one line per cable with its designation; tabs at landings; no location frames.

## HIDE-UNUSED-PINS-UNIT

**Applies to:** every unit page, every cable drawing

hide_unused_pins is read on a unit's own pages through the unit's profile: a spare function of a unit whose profile hides it is left off that unit's drawings, and a parent's profile never reaches a unit's functions; a boundary box with no wired port keeps its ports (layout-0139), also when it is by others; any other item by others always hides its unused pins, on its pages and on cable drawings, and with no wire it is not drawn on circuit pages, where FUNCTION_NOT_WIRED names it.

## UNIT-DESIGN-SET

**Applies to:** every unit written by release name and placed several times

A unit written by release name and placed several times is written as the unit design: lists only, with no cell naming a thing outside the unit and no document file; its PDF is the build of the unit alone; a release by that name is refused.

## BOX-HIDE-PE

**Applies to:** every generic box under `[export] hide_pe`

With hide_pe set, a pin on the PE net is left off a generic box, as a plain symbol leaves its PE pin off; without it the pin is drawn.

## UNIT-CUT-CARRIERS

**Applies to:** every net cut by a drawing set

A cut net names one in-set pin as its carrier: a unit boundary pin before any other, else the first; a pin no conductor leaves is never the carrier. Where two joined sets hold the net's terminal and all its ends lie in them, no stub stands between them.
