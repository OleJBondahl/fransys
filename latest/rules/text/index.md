# TEXT

The drawing rule TEXT and its detail rules.

## TEXT

**Applies to:** every text and designation

Text is one size in exact millimetres, and a designation stands at a corner close to the thing it names. Every designation takes the first free spot of one order; a spot is skipped for size, never for kind.

## DRAWING-SVG-TEXT

**Applies to:** every drawing's SVG, its texts and the Bridge pieces

A drawing's SVG is written by the one sheet helper, sized to its area or, when the caller gives the paper and its content box, to the paper with the drawing translated to the content box; the frame and the Bridge pieces use the same helper. A drawn text is one text tag in the label style, placed by the corner and anchor of its box and turned when it says so, after the symbols and wires. The lines of a text stand one layout line pitch apart, the rows of its box, one tag each. The Bridge column of a terminal list is drawn from two pieces, a lane's line (3 mm wide) and a member row's tick (2 mm wide), each a symbol in the table's rule pen; the set is closed.

## LABEL-LADDER

**Applies to:** every label an owner carries (tag, marking)

A designation tag is an annex placed before routing and after the fixed wires, at the first free spot of one ladder that fransys_el passes: top left, bottom left, top right, bottom right, each at its corner and one wiring step (8) out (spec LABEL-PLACE). A device's tag tries the corners level with its body first, left or right of it, then the rest of its ladder, then the corners above and below its body. A device's name stands clear of its own outline: a level rung stands at least 4 G from the body, left and right, as does a turned rung, and a rung below the body at least 1 G down; a strip terminal's rungs do not. A strip terminal's tag keeps the corners above and below its body and the ladder of the next two sentences. A strip terminal's tag has one rung more at each corner, one label height out along both axes, after rungs 1 to 12: rungs a step apart overlap the 16-high tags of terminals one pitch over, and every rung that stood before stands where it did; no other owner has it. Between a strip terminal's second corner and the others stand the turned pair left of the body (rung 5 and 6), and rung 11 follows them: the tag turned 90 degrees, centred on the terminal's own height, on its left, used only when the other ten are blocked or read as another's, and before any widening. Every owner's ladder ends with two turned rungs in its body's own column: above the body, then below it left of its wire. The owner's turned page-line rung (the tag point stays upright beside its terminal and, when the upright spots are blocked, the member's last candidate is the point upright plus the page line turned 90 degrees along the terminal's own wire) is built when a case needs it (piece TURNED-PAGE-LINE). Free is clearance.clear: no shared interior with a body, a fixed wire, a marker, an anchor or an earlier label, inside the content box; a corner or edge touch is clear, except on a marker, whose stroke would cover the letters; a spot that touches only within label_gap is taken last. At its first placement a label whose pick would read as another's (another tag owner's body nearer) takes instead the first free spot no farther off than that pick that reads as its owner's with no text or wire within label_gap; with none it keeps the pick. Nothing stands further away: place_labels returns a spot it was given, or a demand; every ladder spot stands within max(label_gap, wiring grid) of the body box, a strip terminal's far rung within max(label_gap, label height). A tag stands as a wire keep that A* routes round and markers avoid, and does not move between rounds; once, after the last round is routed, a label that stands nearer another owner's body moves to its first free spot nearer its own; a route it blocks becomes a reference pair, the tag stays. A tag that would still read as another's demands room for its first column rung that only texts, frame edges and other symbols' bodies and keep-outs cross, that reads as its owner's and that the content box can hold. Its room is reserved at plan time in its row's size (block_reserves). A tag blocked at every spot demands room, the recut widens, and only a label still blocked after its recuts stays at its first spot, with a LABEL_NO_ROOM error that names it (layout-0515). A point text that has no room at its corners stands upright beside the body, along its wire (rung 12). A printed label stands at the side of its reserved box that faces its owner: where the box lies wholly left of the owner's body its lines end at the box's right edge, and wholly above it they end at the box's bottom; the lines stay left-aligned among themselves.

## SIZES

**Applies to:** every glyph and stroke

Exact millimetres; four cap heights (fixed library heights, no setting); ISO 128 widths; one font.

## CABLE-LABEL-SIDE

**Applies to:** every placed cable end, core text and cable block

An end's label is centred on its box, above a top end and below a bottom one; a blank end draws no box, label or cell; a core's text is turned to read upward along its wire, centred on it, and a link's text reads level, centred on its point. A cable block's shapes come first in its SVG, then every text row by row, each row left to right.

## DEVICE-CAPTION

**Applies to:** every component tag, with `[export] device_caption`

With `[export] device_caption` (default off) every symbol of a device prints, each left out when empty: the designation, the authored `description=` (never the part's text), then the part's value, else the drawn function's rating: a protection's current (a fitted link's first), a coil's or load's voltage, with AC or DC when stated. It prints only when every stated figure prints the same text (ranges, fitted links, on a box every function); else no line

## WHERE-TEXT-PITCH

**Applies to:** every where-text under another text

A where-text stands within one line pitch of the last line of the text before it.

## LABEL-FAR-RUNG-HEIGHT

**Applies to:** every symbol whose tag has a far rung

A tag with a far rung gets one more rung at each corner, a label height out, only when the label is taller than one wiring step.
