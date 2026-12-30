# REFERENCE-SIDE

The drawing rule REFERENCE-SIDE and its detail rules.

## REFERENCE-SIDE

**Applies to:** every reference

A reference stands only where a net is not drawn through and no symbol of the net fits, on its pin's free side, or beside its wire where the pin has none. A pin has one reference, with a line per far end. A terminal drawn in two sets joins them: no reference stands between them while all ends of the net lie there.

## STRAP-ROOM

**Applies to:** every symbol with a wire between its own two pins

A symbol with a wire between its own two pins has one free track beside it, so the wire is drawn.

## JOG-NEST

**Applies to:** every nested jog of one page

Jogs that shift one way nest as one stair where they join one pin level, and between the pins also where they share a top or a bottom level, each row between its own pins. Nested jogs of one page take distinct grid rows; the joins of one net share a row where they can; a span steps on only when the row is blocked, or to keep off a reference of its own net while another row is free. A jog with no free row is a lost route and becomes a reference pair. Box wires that keep their pin columns nest from the foot, and a row gap holds the room of the box wires from the row above.

## MARKER-FREE-SIDE

**Applies to:** every reference marker and every wired pin

A pin whose net is drawn on its page to its far end carries no marker; a marker stands on its pin's free side, the side no drawn wire uses. No wire of any kind crosses a marker box; the box is closed on all four edges, and a wire ending on its edge raises WIRE_OVER_REFERENCE; a stub's box shares no interior with a sibling fan's wire; the owner enters it only at the port cell of the pin its wire ends at (own_end). A wire against a text keeps off the text's closed box, as against a marker box (layout-0654). An arrowed lane end stands one wiring grid off a tap whose pin a column wire joins (core/place_lanes), so that wire never runs along its box. A reference never lies on a wire of its own pin. A reference continues straight out of its pin (down at an S pin). At a pin with a drawn wire and no free side the wire splits at a dot one wiring grid out, for a reference of any kind: the reference goes straight on when the wire turns there (a column join or a wire to another column), else it steps aside by the fewest grids that clear its box from the wire, and goes on along the pin's side. Where the layout solves the pitch of two pins, the pitch holds the box of a split leg that stands between them. The split pins on one side of a symbol with a pitch of its own, two pins on one column among them, step aside outward from their middle; a leg whose box would reach the wire of the next pin outward goes past it, below that pin's box. One reference a pin, a line for each far end. A mixed pin with no free side (ONE-SIDED-PIN, WHERE-WIRED) stands no marker on its own side: its undrawn conductors of a pin on a fan leave the trunk at the cut x by a leg of their own, one per pin, down below the bundle to a marker each, side by side; The legs cross the lower lanes at right angles, and a crossing is no join. A leg whose end would lie on another fan's trunk stands past it. A leg's run never lies along a footprint's pin tip; where no clear x lies before the first one on its lane, there is no leg: the loop hands that pin to the next cut, which ends it at the trunk end with the table's height held below the lane band. One pole has one end at a cut: a pole an arrow end stands for, but its lead, takes no stub of its own. A conductor whose far pin is a tap on its own fan's continued lane, in its drawn piece, is drawn: its pin takes no leg (CUT-CONTINUATION). A leg of a one-lane trunk whose stand lies inside the trunk span starts at its own stand, a T onto the trunk, never at the cut. A stub at a trunk end stands where its lane end stood at placement; a lane end that found no stand files REFERENCE_UNPLACED, never a silent stand. A trunk end inside a row has its box's room beside the fan's outermost column. Markers on one side of a page whose boxes overlap stand staggered, no marker box sharing ink with another. A fed stub at a leg or trunk end whose first slot is blocked steps out along its side to the next free slot on a short lead wire from its stand (route_leads.lead_wires). A lead never runs through another reference, but through the one that lies on its own stand. A marker with no free slot stands at the first slot of its walk that touches nothing drawn, else at its preferred place, while its drawn box is inside the page. It is no finding: a box that meets ink is the drawn page's OVERLAP, TEXT_HIDES_TEXT or WIRE_OVER_REFERENCE. A marker with no place inside the page is dropped as REFERENCE_UNPLACED. A lane whose own marker stands at its end is never the lead of another marker, whichever stood first. A marker that stands at a sibling of its end pin and steps out has a lead wire from that stand.

## CUT-STAND

**Applies to:** every page cut: its groups, its rows, its arrow ends

A page lists the groups of every symbol drawn on it in the authored order, a card's box counted at its card's first column; a group of untitled symbols only is left out, and a group the authored order does not name follows those it does. A column whose head or foot pin carries a fitted box adds the reach of that box beyond the plain marker to its height, up for a head and down for a foot; a box equal to the plain marker adds nothing. An arrow end stands only in a row where its fan has a trunk: two arrows of one fan that meet in a row with none become one arrow, and an arrow left with an end in such a row is dropped, the repeated symbol or the next page carrying the net. Two splits of the same cost give the earlier page more rows.

## STUB-STAND

**Applies to:** every stub a cut or a cross-document end stands

A stub stands only at an end that no arrow already carries. A bundle's stub stands at the trunk end of the first row of its fan, and a row reserves under its trunk the height of its tallest stub box. A bundle with a lone cut net gets one stub on each page, naming a subset of the pins of its nets. The pin ends of one net's stubs stand in one stub. Two stubs of one lane with different far ends take one trunk end each. A copied hub end on a page cut keeps one stub per pin for its conductors out of the set.

## TAG-STAND

**Applies to:** every tag a cut stands

The tag refs of one net that share a pin are one star: the first ref holds one end for each pin and page, and the others go. A tag stood at a pin of a row's fan holds its box and one grid under that row's trunk, and no other row. A column cut into pieces holds, at each piece end, the room of a tag's drawn box rounded up to the wiring grid, and a joint holds two ends. A width cut that joins a column gives each parted joint a tag pair on its net.

## MARKER-STAND

**Applies to:** every reference marker a page stands

A marker stands at the first slot outward from its stand along its side that is on the page and clear of other nets' pins and lead ends, of texts, markers and foreign wires; a pin's marker takes only a slot inside its symbol's row band. A slot on a wire of its own net is passed over while a later slot is clear. With no clear slot it stands, while its drawn box is inside the page, at the first slot of its walk that touches nothing drawn, else blocked at its first slot, overlapping; else it is not drawn and asks room. A blocked marker moves on just past the nearest text, marker or wire its box meets, by whole grids. A marker a fixed wire arrives at from behind it stands unmoved, except a stub at a leg or trunk end, and a marker whose box lies on another marker alone, which step out on a lead. A marker whose lane end found no stand is not drawn and asks room. Once the wires are routed a turned flag whose fixed side meets a foreign wire, text, body or marker grows to the other side of its tip when that side is clear.

## TEXT-STAND

**Applies to:** every reference marker's text before it steps

A tag, or a marker at its boundary pin, stands one box out along the pin's turned side, past the pin's lead wire and, for a stub at a split pin, past the dot. An arrow stands at the end of its fan's trunk in its row, the first end on the first of the passed arrow sides, the next on the second. A stub or copy stands below its leg, else at the trunk end of its fan (a bundle's on its own pole's lane), else at its boundary pin. Two stubs of one lane with different far ends take one trunk end each. A tag's or boundary pin's marker takes only a clear slot inside its symbol's row band; a lane's run reaches it only across foreign wires at right angles, ending a cell clear of each, and never across a marker. An arrow's tip stands a wiring grid clear of another trunk's wire.

## MARKER-TURNED-ON-PIN

**Applies to:** every marker over or under a pin

A marker facing over or under its pin is the turned symbol with its text along the wire; its height is its own text's plus the lanes it reaches over.
