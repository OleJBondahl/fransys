# JOINTS

The drawing rule JOINTS and its detail rules.

## JOINTS

**Applies to:** every dot and crossing

A dot stands where, and only where, conductors of one net join; wires cross at right angles without a dot. No wire runs along another, over a pin tip or through a body.

## ROUTING

**Applies to:** every wire

Right-angle crossings only; no running along; a dot at three or more ends; the port cell closed. A wire enters a symbol's keep-out only at its own port; a body is a route obstacle. Every footprint and anchor box is closed on all four edges (a marker box: MARKER-FREE-SIDE); the owner enters it only at the port cell of the pin its wire ends at (own_end); a fixed wire other than a trunk that lies on another net's reference takes a free way round it, else stays as drawn and is warned, as one that meets only a hanging keep does. A second wire into a pin of a box is LEAD-STRAIGHT; a bundle conductor's dot is ROUTING-DOT; trunk lane ends are BUNDLE-LANE-END.

## ROUTING-DOT

**Applies to:** every T of a bundle conductor

A bundle conductor gets its dot at every T like any wire.

## ROUTING-SPACE

**Applies to:** every route step, run and crossing

A route step is admitted closed, so no obstacle touches it; an own end cell is left out of the touch. A run crosses a box only through its interior (both axes strict); touching an edge or resting an end on the border is allowed, and lying along a side for a positive length is running along, never a crossing. The search is uniform cost, leaves each end along its facing, and breaks ties on cost, position and heading rank, so the result never depends on insertion order. Two nets meet at a cell only across each other's straight wire, one horizontal and one vertical (grid_path.clean_crossing); the router and the coherence lint ask that one function. Old rule reserve_exits (step-7-route.md): "the cell in front of each port is kept for its net. A foreign wire may cross it, never seal it. A cell two nets claim is left out." Old rule crosses_unless_leaving (shared-support.md): "a run on the directed lane of its own port, leaving along the facing, is no crossing; one that starts behind the port is." Old rule port_exit (shared-support.md, home fransys_layout.geometry.exits:port_exit): "A port's wire leaves one wiring grid along its facing: the router's first cell, a lane's end, a power lead and the stems a supply text clears all call it."

## WIRE-NEVER-THROUGH-BODY

**Applies to:** every drawn wire

A wire ends inside a symbol box only at its own pin; a run from its pin across the body, or any wire sharing a body's interior, is an overlap.

## DOT-OVER-MARKER

**Applies to:** every junction dot

A junction dot centred on its own symbol's pin point is a connection, not an overlap; a dot off the pin point, or on another symbol's pin, overlaps.
