# NETS

The drawing rule NETS and its detail rules.

## NETS

**Applies to:** every net drawn

Read from the pages alone, each net is one piece and no piece holds two nets. A run ends on a pin only where a conductor lands, and every wired pin has its leg.

## DRAWN-NETLIST

**Applies to:** every net of a finished drawing

Read from the drawing alone, the ports of one net lie in one drawn piece (wires, dots, a bundle trunk, a link group's sides, a reference pair, the pages of a copied hub, a bridge in the terminal table), and no piece holds two nets. A marker joins its piece to another piece; it never joins the ports of one piece to each other. A hub copied onto another page is one device drawn on both, so the copy joins that page to the hub's, keyed on its copy's where-text. A terminal is one point on the page; its inner and outer side print in the terminal list.

## NET-END-THROUGH

**Applies to:** every element with both pins on one wiring net

A free-sided element (a terminal) with both pins on the net passes it through: one through end. A pole with both pins on the net is a short, and each pin is its own end. A linked pole (an overload's main pole) stands between two nets, as its conductors run, so no pole passes a net through.

## CONDUCTOR-INK

**Applies to:** every junction and every run of a drawing

A dot or a trunk says one net; a run that ends on a pin says a conductor lands on that pin. A pin with several conductors is a fan with dots, never a chain of runs. A net's ends on a page join along every conductor the cut draws there, and only along those (layout-0634). A dot is a connection between different wires; its physical place is the electrician's choice.

## BUNDLE-LANE-END

**Applies to:** every lane of a trunk

A lane runs to the cut end when its net continues; it stops at its last tap when it only branches. No trunk line is drawn where its lane has no tap beyond that point, and none touches the footprint of a symbol its fan does not attach to. The cut end of an arrowed lane lies outside the footprints its fan attaches to, and reachable along clear track from its fan's own symbols. An arrow pair stands at both ends or at neither; a lane whose arrow does not stand ends at its hull. A lane its cut end bundles runs on to the cut end past a leg of its own. A bundle lane with one tap on a row, drawn with no length while another lane of the trunk is drawn, draws no drop: the tap joins nothing on that row (CL1). A leg-class stub end that stood no leg line is a trunk end from the next cut (MARKER-FREE-SIDE).

## LEG-REACHES-REFERENCE

**Applies to:** every pin of a placed symbol

A placed symbol draws its leg to every pin that a wire or a reference reaches; a pin with neither has no leg.
