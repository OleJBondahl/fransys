# VIEW

The drawing rule VIEW and its detail rules.

## VIEW

**Applies to:** every view and drawing set

A view shows what its subject needs and nothing above it; what it does not explain is a box with only the terminals wired on that page. Each drawing set is printed by one document. Equipment by others is out of the BOM.

## UNIT-SCOPE

**Applies to:** every document, page, list

Each drawing set is printed by exactly one document: a unit's set by the nearest enclosing unit with a document (a nested unit with its own document only there, as a boundary in its parent), a top-level set by the document of its own place (the design root counts as a unit; no climb through places), else by the documented unit whose strips feed one of its own items; the feed never lands on or passes an item by others, else, for a top-level set only, by the system document; a unit set never prints on the system document. A set in a documented unit never also takes a place document. What a set shows depends on the model and the settings only, never on a document. Nested units are black boxes in their parent; system copies fill; by others dashed on system and top-level pages only, never on a nested unit's pages; a unit has its own identity. A terminal is drawn in its own set and in each set that wires it and stands at its own set's level or above; nothing above a unit is drawn on its pages, and stubs stand at the boundary. This decides for a unit's own set. A terminal its own set does not draw counts as outside for every set that draws it. A fed field device stands with the one unit whose strips feed it, unless that unit's release draws it, else in its own place's set; the feed never lands on or passes an item by others. A mated interface connector of a unit below is also drawn in its plug's set. A set that no document covers is an UNPRINTED_SET error.

## UNIT-BOUNDARY-PINS

**Applies to:** every unit with an interface

Any named function pin may be a unit boundary (PLC channel, coil pin, supply output), declared by function name, or true for every function. The parent page frames the unit and draws each boundary function's own symbol inside the frame, with every pin it has. A cable to a boundary pin is wired to that pin on the parent page; the unit's own page keeps the cable's far end as a stub, or its power symbol; a parent page does not name a pin inside a unit that a document prints or a release holds: the stub goes and the wire is read in the unit's own document. A unit with no printed document keeps its stub. A mated pin is always named; a touching boundary pin by its own marking, not by a reference. On the parent page a pin wired only inside its unit is drawn bare, an interface pin too; a pin the parent wires carries the parent's wire or mark. BOUNDARY_KIND is retired.

## REPLICA-SET

**Applies to:** every conductor to a unit boundary pin

A boundary pin's replica stands in the lowest common unit set of the conductor's two ends: two sibling nested units' pins wired in their parent are both drawn and wired, on the parent's page; each unit's own page keeps its stub, or its power symbol where the pin is on a supply net, and names the pin on the parent page. A released unit and anything outside it share no unit: each pin stands in the printed field set of its place.

## CABLE-DRAWING

**Applies to:** every cable on a cable page

A cable box with heading and core rows; the unit end on top in core order; the far end's pins in the order their cores land on top, free pins after them in pin order; in one row (CABLE-TABLE-ORDER). A row link (a core whose two ends stand in one row) is drawn at the row, outside the box, and its text names its cable (`-W1:3 GY`) or, for a single wire, is the wire's own; the block check compares that text with the model's. A document draws the block of every cable and harness it covers; a cable or harness no document draws or lists by core is a WARNING naming the action. A cable's or harness's block wider than the page body is the fewest parts that fit, stacked in one block, cut between cables where one can be; each part with a core repeats the end tags, the cable's name and a harness's dashed box and name, a part of free pins only shows its connector, and a bracketed pair is never cut. A cable block the placer cannot route or the page cannot hold has no page and is an ERROR naming its designation.

## BLOCK-DIAGRAM

**Applies to:** every block diagram

Units as boxes; frames, nested, for locations, inner units and things in the same place, a unit frame showing only what the page's subject wires; one line per pair of boxes a cable's cores join, with the cable's designation; tabs at landings. Inside a frame a tag and a title leave out the location the frame states.

## HIDE-UNUSED-PINS-UNIT

**Applies to:** every unit page, every cable drawing

hide_unused_pins is read on a unit's own pages through the unit's profile: a spare function of a unit whose profile hides it is left off that unit's drawings, and a parent's profile never reaches a unit's functions; a boundary function with no wired port keeps its ports, also beside a wired one in the same box (layout-0139), also when it is by others; any other item by others always hides its unused pins, on its pages and on cable drawings, and with no wire it is not drawn on circuit pages, where FUNCTION_NOT_WIRED names it; our own connector end on a cable drawing shows every pin.

## UNIT-DESIGN-SET

**Applies to:** every unit written by release name and placed several times

A unit written by release name and placed several times is written as the unit design: lists only, with no cell naming a thing outside the unit and no document file; its PDF is the build of the unit alone; a release by that name is refused.

## BOX-HIDE-PE

**Applies to:** every generic box under `[export] hide_pe`

With hide_pe set, a pin on the PE net is left off a generic box, as a plain symbol leaves its PE pin off; without it the pin is drawn.
