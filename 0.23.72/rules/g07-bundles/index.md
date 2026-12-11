# G07-BUNDLES

The drawing rule G07-BUNDLES and its detail rules.

## G07-BUNDLES

**Applies to:** every multi-conductor connection

A cable or pole path draws as one trunk at wire pitch with a fan per end toward the far end; a lane swap is one crossing; each lane is a line of its own net from its first tap to its last; a black-box end stops at the outline; at a cut one arrow per bundle, on the lane with a pin on both pages.

## BUNDLE

**Applies to:** every multi-conductor connection

One trunk with lanes at wire pitch; one fan per end toward the far end; a lane swap is one crossing; a black-box end stops at the outline. Each conductor of the trunk is a line of its own net from its first tap to its last tap. Lane ends: BUNDLE-LANE-END; the cut arrow: BUNDLE-ARROW.

## FAN-HUB-ONE-CONDUCTOR

**Applies to:** every free-sided element on a net of a fan

A free-sided element stands inline between two ends it has conductors to; with one conductor to a leg's head pin it stands over the trunk at that leg, as a hub does, only when the fan hangs (has no driver at its foot; in a driven fan it is a leaf); with none it is a leaf with its own lane (CHAIN-FROM-HEAD). In a fan with no driver the hub is the first through wired to a leg's head pin, whichever it is in the net's order, so that every lane of the fan meets its one trunk at the same stack index.

## BUNDLE-ARROW

**Applies to:** every cut trunk

At a cut one arrow for the bundle. Every end of one reference names a pin of one net, the arrow's lane; a cut that no lane crosses draws no arrow. The arrow's lane is the first net of the fan's pole order with a pin on each page its arrow joins. A fan cut twice draws two stars, one per cut. Fans that meet a common symbol form one bundle for a marker's stand: it may stand beside their lanes. An arrow stands at both its ends or at neither (BUNDLE-LANE-END). A lane runs to an end when it has a pin on that end's page, on that end's side of the cut; a lane with no pin on the page keeps its place. A fan whose hub is copied has no arrow at a page cut (PAGE-CUT), so at a row cut only the pins on that page count. A lane joins `also` only when it runs to both ends that name a pin. No cut end of a lane lists the far pins of its net: the wires and the pairs between a lane's pieces show them (CUT-CONTINUATION).

## BUNDLE-LANE-END

**Applies to:** every lane of a trunk

A lane runs to the cut end when its net continues; it stops at its last tap when it only branches. No trunk line is drawn where its lane has no tap beyond that point, and none touches the footprint of a symbol its fan does not attach to. The cut end of an arrowed lane lies outside the footprints its fan attaches to, and reachable along clear track from its fan's own symbols. An arrow pair stands at both ends or at neither; a lane whose arrow does not stand ends at its hull. A lane its cut end bundles runs on to the cut end past a leg of its own. A bundle lane with one tap on a row, drawn with no length while another lane of the trunk is drawn, draws no drop: the tap joins nothing on that row (CL1). A leg-class stub end that stood no leg line is a trunk end from the next cut (MARKER-FREE-SIDE).

## CONNECTOR-HEAD

**Applies to:** every mated connector's pin table

A mated connector's pin table carries one connector-head above its cells, drawn as a cable head is. The head's lines print the connector box text: designation, MPN, and the name when it differs. A connector head is five slots high: designation, part, name, description and where, each left blank when its text is empty; it does not stretch.

## BUNDLE-LEGS

**Applies to:** every bundle cut with one-sided legs

A bundle with one-sided legs: each leg leaves at the cut and drops; the bundle arrow moves right by one marker step per leg, its box after the last leg drop. Amends the single-arrow stand of BUNDLE-ARROW (lane pitch 8 is below the box half 8). A leg never starts inside its own trunk run: a one-lane leg whose stand lies at or past the trunk end starts at the trunk end. A leg past that room is no leg: its end stands at the trunk end (TRUNK_END).

## TRUNK-Y-APART

**Applies to:** every two trunks of one row whose spans overlap

Two trunks of one row whose spans overlap never share a y, whatever side of the row their fans stand on. The edge between two levels holds the arrow room of the upper trunk's own markers, as drawn on the current cut: a tag counts only at a pin the trunk's fan attaches to.
