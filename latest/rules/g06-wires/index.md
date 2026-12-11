# G06-WIRES

The drawing rule G06-WIRES and its detail rules.

## G06-WIRES

**Applies to:** every wire

Right-angle crossings only; no running along another wire; a dot where and only where three or more ends of one net meet (a join of three or more ink directions has its dot or pin tip, else MISSING_JUNCTION_DOT; a dot never stands where two wires only cross, DOT_ON_CROSSING; a wire never passes over a pin tip with its interior, WIRE_OVER_PIN_TIP); a wire enters a keep-out only at its own port cell; every footprint, marker and anchor box is a closed obstacle; a pin's own anchored symbol never seals its pin: where the pin also ends a net its symbol takes a pose whose lead holds one free grid point, the tap, and its wire runs pin, tap, then along the tap row out of the footprint, a dot at the tap (STAND-TAP, layout-0645); a second wire into a pin is a reference pair, never a 180-degree route; a T is not a crossing: a foreign column that ends on the line stops the walk; a wire end or corner stands a cell clear of a foreign wire (Occupancy.conflicts), so a lane end crosses a foreign riser only where it then lies at least one cell past it; a marker box may touch another marker box (a stub beside a tag hanging, layout-0591), while wires, outlines and labels keep a closed edge. A marker with no clear slot stands at its first slot while its drawn box is inside the page, and asks room sized from the first slot that only lacks room, never from a cure that needs room. A marker's drawn box clears every label; a label no candidate holds stands at the first candidate only a marker blocks, so the next round's marker steps off it.

## CONDUCTOR-INK

**Applies to:** every junction and every run of a drawing

A dot or a trunk says one net; a run that ends on a pin says a conductor lands on that pin. A pin with several conductors is a fan with dots, never a chain of runs. A link's ends here join only along conductors the cut draws (layout-0634). A dot is a connection between different wires; its physical place is the electrician's choice.

## MARKER-BOX-CLOSED

**Applies to:** every reference marker box

No wire of any kind crosses a marker box; the box is closed on all four edges, and a wire ending on its edge raises WIRE_OVER_MARKER. A stub's box shares no interior with a sibling fan's wire. The owner enters it only at the port cell of the pin its wire ends at (own_end); except at the last stand of a fed end, or of a marker with no clear slot inside the page, counted by WIRE_OVER_MARKER/OVERLAP.

## REF-BOX-OWN-LENGTH

**Applies to:** every reference marker box

A reference box is as long as its own text needs, never as long as a worst case no tag prints. The widest line a layout reserves for a tag leads with no document scope, since every end of a reference stands in one set that one document prints. A tag's box is the box of the lines it prints, its count from the reference's other ends (every target distinct, so never undercounted), measured as the marker is stood in the routing loop; each line is as long as the widest line the layout reserves for a tag (KI ANNEX-TEXT-LENGTH).

## ROUTING

**Applies to:** every wire

Right-angle crossings only; no running along; a dot at three or more ends; the port cell closed. A wire enters a symbol's keep-out only at its own port; a body is a route obstacle. Every footprint and anchor box is closed on all four edges (a marker box: MARKER-BOX-CLOSED); the owner enters it only at the port cell of the pin its wire ends at (own_end); a fixed wire that meets only a marker or hanging keep stays as drawn and is warned. A second wire into a pin of a box is NO-180-ROUTE; a bundle conductor's dot is ROUTING-DOT; trunk lane ends are BUNDLE-LANE-END.

## NO-180-ROUTE

**Applies to:** every second wire into a pin of a box

A second wire into a pin of a box is a reference pair, never a 180-degree route round the device; joins on the same side stay. PORT-LINE and WHERE-WIRED cite this row for the turn-back exception.

## JOG-NEST

**Applies to:** every nested jog of one page

Nested jogs of one page take distinct grid rows; a group with no free row is a lost route and becomes a reference pair.

## ROUTING-DOT

**Applies to:** every T of a bundle conductor

A bundle conductor gets its dot at every T like any wire.

## ROUTING-SPACE

**Applies to:** every route step, run, port lane and crossing

A route step is admitted closed, so no obstacle touches it; an own end cell is left out of the touch and a step inside an own lane is exempt. A run crosses a box only through its interior (both axes strict); touching an edge or resting an end on the border is allowed, and lying along a side for a positive length is running along, never a crossing. A port's lane runs from the port along its facing to one grid step past the box's far edge. The search is uniform cost, leaves each end along its facing, and breaks ties on cost, position and heading rank, so the result never depends on insertion order. Two nets meet at a cell only across each other's straight wire, one horizontal and one vertical (grid_path.clean_crossing); the router and the coherence lint ask that one function. Old rule reserve_exits (step-7-route.md): "the cell in front of each port is kept for its net. A foreign wire may cross it, never seal it. A cell two nets claim is left out." Old rule crosses_unless_leaving (shared-support.md): "a run on the directed lane of its own port, leaving along the facing, is no crossing; one that starts behind the port is." Old rule port_exit (shared-support.md, home fransys_layout.geometry.exits:port_exit): "A port's wire leaves one wiring grid along its facing: the router's first cell, a lane's end, a power lead and the stems a supply text clears all call it."

## WIRE-MARKING

**Applies to:** every drawn wire

Every drawn wire carries one marking, the IEC colour code and size in mm2 ('BK 1'), along the wire near its middle; a conductor's colour and size come from its connection's wire=, else the design's wiring rows by its potential at rest (rest_rails); a project may mark only wires that differ from its default

## WIRE-ROW-PASSIVE

**Applies to:** every hinted wire

A wire's row comes from its nets in one order: a pin's stated row, PE on an earth net, the rail a power path carries with every contact closed, else the rail at rest, a DC channel's signal row, the control row of the rail with contacts closed, else OTHER; two stated rows or two rails are an ERROR, and a row with no size on a power path is refused with the fix wire= (spec WIRE-MARKING WM1)
