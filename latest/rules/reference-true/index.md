# REFERENCE-TRUE

The drawing rule REFERENCE-TRUE and its detail rules.

## REFERENCE-TRUE

**Applies to:** every reference, page number and link

Every reference, page number and link names a place that exists and holds the named end.

## PAGE-NUMBER

**Applies to:** every printed page number

A page prints one number, its place in its PDF counted from 1 on the first page, the cover included; the title block, every reference, the index, the outline and the viewer print it.

## PDF-LINKS

**Applies to:** every printed reference to a place in the same PDF: a marker line and a where line

Each reference line is one invisible link over its text box that jumps to the cell of its target on that page, a cell of its own page too; each line of an off stub jumps to the cell its far pin is drawn at; a line that names another PDF has none.

## STUB-FAR-POSITION

**Applies to:** every harness or cut stub

A stub prints the far end's position: its page, and its cell when the page has one (p3:1A). A stub into another PDF names its far end alone. The position stands under the name, or behind it where the symbol's own pins stand too close.

## CROSS-DOC-REFERENCE

**Applies to:** every where-text under a tag whose far place another PDF prints

A reference into another PDF holds no page, zone or document code. A copy of the same terminal and a contact's coil print nothing, the tag is the join; a copy with a cable prints the cable name alone (`-W1`). A stand in another PDF prints the connection point as a boundary stub does (`-W3 → +EXT-M1:U1`).

## UNIT-CUT-STUB-TEXT

**Applies to:** every cut pin

A pin no conductor leaves, or an idle terminal, has no far end to name, so it never ends a cut.

## COIL-CONTACT-MIRROR

**Applies to:** every device with exactly one coil and its plain contacts

A contact drawn on another page than its coil prints the coil's page and column under its tag. Always on. A coil lists no contacts.
