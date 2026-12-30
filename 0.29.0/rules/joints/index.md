# JOINTS

The drawing rule JOINTS and its detail rules.

## JOINTS

**Applies to:** every dot and crossing

A dot stands where, and only where, conductors of one net join; wires cross at right angles without a dot. No wire runs along another, over a pin tip or through a body. The drawn wires of one net close no loop.

## ROUTING

**Applies to:** every wire

Right-angle crossings only; no running along; a dot at three or more ends; the port cell closed. A wire enters a symbol's keep-out only at its own port; a body is a route obstacle. Every footprint and anchor box is closed on all four edges (a marker box: MARKER-FREE-SIDE); the owner enters it only at the port cell of the pin its wire ends at (own_end); a fixed wire other than a trunk that lies on another net's reference takes a free way round it, else stays as drawn and is warned, as one that meets only a hanging keep does. A second wire into a pin of a box is LEAD-STRAIGHT; a bundle conductor's dot is ROUTING-DOT; trunk lane ends are BUNDLE-LANE-END. Room held for a label is not a keep-out for wires; a seated label is.

## ROUTING-DOT

**Applies to:** every T of a bundle conductor

A bundle conductor gets its dot at every T like any wire.

## WIRE-NEVER-THROUGH-BODY

**Applies to:** every drawn wire

A wire ends inside a symbol box only at its own pin; a run from its pin across the body, or any wire sharing a body's interior, is an overlap. A wire the router searches a path for stands at least one grid from every flag and obstacle but its own, where a path at that distance is free.
