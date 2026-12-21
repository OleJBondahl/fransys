# G05-PIN-LINE

The drawing rule G05-PIN-LINE and its detail rules.

## G05-PIN-LINE

**Applies to:** every port, neighbour and placed symbol

The symbol a pin is wired to stands on the port's side and line; the lead is straight and never turns back; a symbol's keep-out is its body and leads, with no text inside; the pitch is the widest keep-out plus clearance, and a conflict pushes along the lead by whole grids; on a generic box the pitch holds the pin's measured marking, and a box whose widened pins would pass the page row turns its markings and keeps the plain pitch.

## LEAD-STRAIGHT

**Applies to:** every lead at a pin: an anchored power or contact symbol's, a box pin's wire

A lead continues its pin's direction and never turns back (no 180 bending). An anchored power or contact symbol may itself be turned 180 degrees as needed, and the straight pose's box is reserved at placement. A second wire into a pin of a box is a reference pair, never a 180-degree route round the device; joins on the same side stay. PORT-LINE and WHERE-WIRED cite this row for the turn-back exception.

## SHARED-POLE-TURN

**Applies to:** every symbol two lanes share (a pole box)

A symbol two lanes share has one turn, its first chain's. Each lane's net end claims the lane end where its pin stands under that turn; a pin never reaches its far end through a cross-link when it stands free at a lane end.

## KEEP-OUT

**Applies to:** every placed symbol, column, pin row

Keep-out is body plus leads; pitch is the widest keep-out plus clearance; no text inside; a conflict pushes along the lead by whole grids, clearance wire_min plus box_gap (a stub and its room), and two cells an alignment levels keep no order; a parallel's parallel_pitch is a floor under this pitch (PARALLEL-FIRST-PLUMB).

## BOX-GAP-BELOW

**Applies to:** every box, above and below its edge, for anything hanging from or passing its pins

Clear of the box edge above and below for anything hanging from or passing its pins: one value, Options.box_gap, or the reach of the box's keep-out or footprint if more.

## PORT-LINE

**Applies to:** every port and its neighbour

The neighbour stands on the port's side and line; the lead is straight; no turn-back, else a reference pair. The turn-back exception is LEAD-STRAIGHT; second-throw terminals: SECOND-THROW-ROW. A free card pin stands clear of its neighbour column's reach (owner 10-26).

## SECOND-THROW-ROW

**Applies to:** every changeover whose throws go to different strips

Both throws go straight down; the break-throw terminals stand in the first row and the make-throw terminals in the second, each in its lane, with no reference; second-throw terminals stand in one row unless their labels collide.

## CARD-PIN-PAST-NEIGHBOUR

**Applies to:** every card pin that has a free neighbour column

A free card pin stands a grid past its neighbour column's reach, so the card is wider; the relays are never lowered to make room.

## CARD-PIN-PAIR

**Applies to:** every row with a pin_pairs option (a card's N and S pins)

A packed row counts and pairs only the pins a column holds; a pin no column holds, drawn or hidden, never moves a held pin.

## LANE-CLEAR

**Applies to:** every pair of neighbouring lanes beside one shared symbol

Beside one shared symbol, the lanes and the multi-pole symbols (each as one block) on one side are pushed right until their keep-outs clear, never body to body.
