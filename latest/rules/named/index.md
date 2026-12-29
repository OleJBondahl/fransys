# NAMED

The drawing rule NAMED and its detail rules.

## NAMED

**Applies to:** every line and every thing drawn in parts

Every line carries the identity its view level needs, and a thing drawn in parts names where the others are. A drawn line is preferred to a reference; where a path breaks, both ends name the far end.

## BUNDLE-ARROW

**Applies to:** every cut trunk

At a cut one arrow for the bundle. Every end of one reference names a pin of one net, the arrow's lane; a cut that no lane crosses draws no arrow. The arrow's lane is the first net of the fan's pole order that crosses the cut. A fan cut twice draws two stars, one per cut. Fans that meet a common symbol form one bundle for a marker's stand: it may stand beside their lanes. An arrow stands at both its ends or at neither (BUNDLE-LANE-END). A lane that crosses the cut runs through every row and page up to its next pin; on a page where the fan has no pin there is no trunk, and the arrow joins the pages on either side. A fan whose hub is copied has no arrow at a page cut (PAGE-CUT), so at a row cut only the pins on that page count. Every other crossing lane is in `also` at both ends; a lane with no pin on the page names its nearest pin. No cut end of a lane lists the far pins of its net: the wires and the pairs between a lane's pieces show them (CUT-CONTINUATION).

## ROTATED-REFERENCES

**Applies to:** every dense row of pins whose wires leave the page

Each link marker's reference text runs vertically along its stub, reading bottom to top, so each marker is one text height wide. Pending: the one-text-height width is the symbol's fixed box today, not derived from the text.

## REFERENCE-PAIR

**Applies to:** every conductor whose drawn path breaks: a page cut, a row wrap, a body between its ends, a lost route

A conductor whose drawn path breaks ends in a reference pair naming the far end's place; the break kind is the case. A page cut ends in the pair of its cut. A row that wraps to a lower band on the same page continues by an arrow pair naming the other band's cell, the only same-page reference besides a tag pair; a parted joint whose pieces share a page gets a TAG pair on its net (layout-0663). A net whose box pins stand on both halves of one two-sided box, or whose pin on one half meets a column hung on the other, and that has no terminal, is a tag pair, never a wire round the box (core option tag_across_body, layout-0440); el gives one TAG_ACROSS_BODY per box that names the coils to stand side by side (el-0081). On a card too wide for its page, a column of the other edge that shares a net with the kept columns of a cut edge has no path round the card: it leaves the card and stands right after it, wired; where no wire path leads to it, it starts a new page, joined by a tag pair (el-0101; CARD_OVERFULL). Every connection the router did not draw, a page crossing or a lost route alike, is drawn as a reference (a tag pair between two pins, a stub at a pin naming the far end) by the one reference planner with its room reserved; designations and texts come last. A lost route re-enters the routing as a fact and is planned in the next round. One INFO WIRE_AS_REFERENCE per fallback; no wire kind is a special case.

## TAG-NAMES-FAR-END

**Applies to:** every tag end at a pin with a conductor to a pin outside the drawing set

A tag end at a pin wired out of the set keeps its page and cell and prints each far end out of the set as a line after its target lines; no stub stands at that pin. The tag's box holds those lines (fransys_layout.core.geometry:tag_boxes); its text is printed by the model's derive only (marker_text._own_text). An arrow or a copy at such a pin keeps its stub (KI1069-B).

## WIRE-CAPTION

**Applies to:** every single wire of a harness block

A harness block wire's caption is its two end designations, then colour and cross_section.

## MATE-PARTNER-REFERENCE

**Applies to:** every pin of a mate between two units

Each mated pin prints its partner pin as a reference on the mating side; no ink runs between the halves.

## WIRE-MARKING

**Applies to:** every drawn wire

Every drawn wire carries one marking, the IEC colour code and size in mm2 ('BK 1'), along the wire near its middle; a conductor's colour and size come from its connection's wire=, else the design's wiring rows by its potential at rest (rest_rails); a project may mark only wires that differ from its default

## REFERENCE-ONLY-MARK

**Applies to:** every conductor end of a placed symbol

A conductor end is listed as a reference when a marker names its pin and no wire reaches it, and as drawn otherwise; a placed symbol's port rows are drawn.
