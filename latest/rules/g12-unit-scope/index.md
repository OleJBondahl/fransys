# G12-UNIT-SCOPE

The drawing rule G12-UNIT-SCOPE and its detail rules.

## G12-UNIT-SCOPE

**Applies to:** every document, page and list

Each drawing set is printed by exactly one document; nested units are boundary-only boxes with their boundary pins as pin cells; a conductor leaving the unit ends in a stub naming the far end; the unit carries its own identity; the system folder's copies add the far ends; two views of one fact in two documents are no disagreement.

## UNIT-SCOPE

**Applies to:** every document, page, list

One unit per document; nested units black boxes; nothing above; stubs at the boundary; system copies fill; by others dashed on system and top-level pages only, never on a nested unit's pages; own identity. Each drawing set is printed by exactly one document: a unit's set by the nearest enclosing unit with a document (a nested unit with its own document only there, as a boundary in its parent), a top-level set by the document of its own place (the design root counts as a unit; no climb through places), else by the documented unit whose strips feed one of its own items; the feed never lands on or passes an item by others, else, for a top-level set only, by the system document; a unit set never prints on the system document. A set in a documented unit never also takes a place document. A set no document covers is an UNPRINTED_SET error. A terminal reached from other sets its own document prints is drawn in each; a conductor into another document stays a stub.

## UNIT-OUTLINE

**Applies to:** a nested unit drawn on its parent unit's page (nested only; a place or top-level page gets no frame of a unit), and an external root (by others) drawn on a page with no unit above it, which is a unit outline of that root

A unit drawn on a page that is not the page's unit stands inside a dash-dot frame with its title at the top left: its instance designation, then its label and revision (`-U1 demo-board rev 1`). An external root (by others) stands in the same frame drawn dashed with no title by default (a consumer corner text is planned), one frame per outermost root; every unit run is labelled; a by-others run carries no label by default; its symbols are framed on a page with no unit above it, never on a nested unit's own page. The frame holds only that unit's devices. Wires cross it: a member's wire and stub marker may cross its unit's frame line; a non-member never sits inside it. No symbol, text or marker touches its line. A unit drawn in parts on one row draws one frame per run of members, The label keeps its title's whole width, so no symbol, text or marker sits under the title and the frame is at least as wide as it. A unit's members stand in one row of a page when one row holds them; else it draws one frame per row, never two that overlap, and OUTLINE_SPLIT names the fix.

## UNIT-BOUNDARY-PINS

**Applies to:** every unit with an interface

Any named function pin may be a unit boundary (PLC channel, coil pin, supply output), declared by function name, or true for every function. The parent page's black box prints each boundary pin as a pin cell, like a terminal. BOUNDARY_KIND is retired.

## STRIP-LANDING-SIDE

**Applies to:** every series hop on a terminal strip

A hop lands on the strip terminal's side that faces the unit holding the other end: a bare x[i] lands outer toward another unit and inner toward its own unit; x[i].outer names a field end.

## FEEDER-STUB

**Applies to:** every cabinet feeder sheet

A cabinet's feeder sheet ends at the terminals with the cable stub naming the far end; it draws no dashed field device. The system folder shows far ends.

## ONE-DATA-MANY-VIEWS

**Applies to:** every fact drawn in more than one document

Two documents may draw one fact differently (a unit's rail as a power symbol on its own pages, as black-box terminals on the container page); that is no disagreement. Do not unify the views.

## HIDE-UNUSED-PINS-UNIT

**Applies to:** every unit page, every cable drawing

hide_unused_pins is read on a unit's own pages through the unit's profile: a spare function of a unit whose profile hides it is left off that unit's drawings, and a parent's profile never reaches a unit's functions.

## CORES-CSV-UNIT-CABLES

**Applies to:** every current loop; every export set

One current loop through two function groups draws as one column, in the group layout picks. A unit's cables stay in the unit's own `cables.csv` and `cores.csv`; the system list holds the cables pulled on site; the default write also writes each unit set in units/<unit>/.

## FED-DEVICE-ONE-UNIT

**Applies to:** every device fed by the strips of units

A device fed by two units is refused (FED_DEVICE_NOT_PRINTED), because its printed home would be ambiguous; feed it from one unit only.

## UNIT-CUT-CARRIERS

**Applies to:** every net cut by a drawing set

A cut net names one in-set pin as its carrier: a unit boundary pin before any other, else the first; a pin no conductor leaves is never the carrier. Where two joined sets hold the net's terminal and all its ends lie in them, no stub stands between them.

## UNIT-CUT-STUB-TEXT

**Applies to:** every cut pin

A pin no conductor leaves, or an idle terminal, has no far end to name; the line a cut pin leaves by is its harness and function, written harness/function.
