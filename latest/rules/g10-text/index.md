# G10-TEXT

The drawing rule G10-TEXT and its detail rules.

## G10-TEXT

**Applies to:** every text a drawing prints

Every drawn text is a box that symdef measures once, placed by fransys_layout.core.annex:place_labels after the fixed wires and markers and before the A* wires. It shares no interior with a body, slot ink, frame edge or title, fixed wire, marker, anchor or earlier text; a reference marker may cross its own unit's frame edge. A text with no room moves its symbol on by a recut, bounded by label_recut_limit, else the ERROR LABEL_NO_ROOM. A framed member's designation stands inside its frame, which grows. A turned designation stands at the end nearest its terminal. Drawing text is four cap heights, exact millimetres, one font. A wire against a text keeps off the text's closed box, as against a marker box (layout-0654, superseding layout-0472 for wire against text only).

## TEXT-STAND

**Applies to:** every reference marker's text before it steps

A tag, or a marker at its boundary pin, stands one box out along the pin's turned side, past the pin's lead wire and, for a stub at a split pin, past the dot. An arrow stands at the end of its fan's trunk in its row, the first end on the first of the passed arrow sides, the next on the second. A stub or copy stands below its leg, else at the trunk end of its fan (a bundle's on its own pole's lane), else at its boundary pin. A tag's or boundary pin's marker takes only a clear slot inside its symbol's row band; a lane's run reaches it only across foreign wires at right angles, ending a cell clear of each, and never across a marker.

## LABEL-LADDER

**Applies to:** every label an owner carries (tag, marking)

A designation tag is an annex placed before routing and after the fixed wires, at the first free spot of one ladder that fransys_el passes: top left, bottom left, top right, bottom right, each at its corner and one wiring step (8) out (spec LABEL-PLACE). A device's tag tries the corners level with its body first, left or right of it, then the rest of its ladder, then the corners above and below its body. A device's name stands clear of its own outline: a level rung stands at least 4 G from the body, left and right, and a rung below the body at least 1 G down; a strip terminal's rungs do not. A strip terminal's tag keeps the corners above and below its body and the ladder of the next two sentences. A strip terminal's tag has one rung more at each corner, one label height out along both axes, after rungs 1 to 12: rungs a step apart overlap the 16-high tags of terminals one pitch over, and every rung that stood before stands where it did; no other owner has it. Between a strip terminal's second corner and the others stand the turned pair left of the body (rung 5 and 6), and rung 11 follows them: the tag turned 90 degrees, centred on the terminal's own height, on its left, used only when the other ten are blocked and before any widening. The owner's turned page-line rung (the tag point stays upright beside its terminal and, when the upright spots are blocked, the member's last candidate is the point upright plus the page line turned 90 degrees along the terminal's own wire) is built when a case needs it (piece TURNED-PAGE-LINE). Free is clearance.clear: no shared interior with a body, a fixed wire, a marker, an anchor or an earlier label, inside the content box; a corner or edge touch is clear; a spot that touches only within label_gap is taken last. Nothing stands further away: place_labels returns a spot it was given, or a demand; every ladder spot stands within max(label_gap, wiring grid) of the body box, a strip terminal's far rung within max(label_gap, label height). A tag stands as a wire keep that A* routes round and markers avoid, and does not move between rounds; once, after the last round is routed, a label that stands nearer another owner's body moves to its first free spot nearer its own; a route it blocks becomes a reference pair, the tag stays. Its room is reserved at plan time in its row's size (block_reserves). A tag blocked at every spot demands room, the recut widens, and only a label still blocked after its recuts stays at its first spot, with a LABEL_NO_ROOM error that names it (layout-0515). A point text that has no room at its corners stands upright beside the body, along its wire (rung 12).

## SIZES

**Applies to:** every glyph and stroke

Exact millimetres; four cap heights (fixed library heights, no setting); ISO 128 widths; one font.

## STRIP-TAG-ONCE

**Applies to:** every run of terminals of one strip in one row of one column

A run of terminals of one strip, in one row of one column, prints the strip designation once above it (-X1) and a point text on each terminal (L1:1 L2:1 L3:1). A run holds terminals side by side at the symbols' own pitch; a terminal alone in its run, or a gap from its neighbour, prints the full form (-X1:L2:1) and no strip tag. Bridges show in the terminal table only.

## STUB-FAR-POSITION

**Applies to:** every harness or cut stub

A stub prints the far end's position: its page, and its cell when the page has one (p3:1A), led by the far document's code (CROSS-DOC-CODE) only when the reference crosses to another PDF (SYS p2:4A).

## CROSS-DOC-CODE

**Applies to:** every position printed for a placement or reference in another PDF: a marker, a terminal copy's where-text, a contact page list, the where-text room

A cross-document position leads with the far document's short code, never a project name or a title: `-A2 p7:6C` for a unit document (the unit's designation), `SYS p7:6C` for the system document (the `[words]` entry `system_document_code`, default SYS). Another document keeps its scope path.

## SIZE-TEXT

**Applies to:** every printed cross section

A cross section prints as the kernel's decimal_text, no trailing zero and no exponent ('1.5 mm²', '10'), in the drawing, every list and the CSV

## DEVICE-CAPTION

**Applies to:** every component tag, with `[export] device_caption`

With `[export] device_caption` (default off) every symbol of a device prints, each left out when empty: the designation, the authored `description=` (never the part's text), then the part's value, else the drawn function's rating: a protection's current (a fitted link's first), a coil's or load's voltage, with AC or DC when stated. It prints only when every stated figure prints the same text (ranges, fitted links, on a box every function); else no line

## VALUE-TEXT

**Applies to:** every component tag

A part's value (Part.value, a part-file key, default empty) prints as the tag slot's second line under the designation; no value slot. A symbol drawn as a generic box (a connector included) prints, each left out when empty: the designation, the interface name when it differs from the designation's last-level text, the MPN, the description, the value (`boxed`, passed by el from the pick key)

## WHERE-TEXT-PITCH

**Applies to:** every where-text under another text

A where-text stands within one line pitch of the text before it.

## LABEL-FAR-RUNG-HEIGHT

**Applies to:** every symbol whose tag has a far rung

A tag with a far rung gets one more rung at each corner, a label height out, only when the label is taller than one wiring step.
