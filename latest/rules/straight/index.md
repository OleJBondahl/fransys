# STRAIGHT

The drawing rule STRAIGHT and its detail rules.

## STRAIGHT

**Applies to:** every connection

What a pin connects to stands on that pin's line, so the conductor runs straight and never turns back. Parallel parts share a top where the wiring allows. One cable or pole path is one line.

## PARALLEL-FIRST-PLUMB

**Applies to:** every parallel of a series-parallel tree and every fan of loads off one net

The first branch of a parallel stands in its series predecessor's lane, plumb under it. Each further branch stands parallel_pitch (G) right of the branch before it, or further when the keep-out pitch needs more: parallel_pitch is a floor under KEEP-OUT's pitch, not a second rule. A symbol after the parallel stands below the tallest branch. The first branch is the first of Parallel.parts; the tallest has no privilege. A fan of loads off one net below a series foot: the first load by designation stands plumb under the driver (off a box pin: `topology_fans:plumbed`, drawn once by the fan), each next load parallel_pitch right of the one before, or further. The next loads and a fan off a lane foot are pending FAN-PLUMB-2. A box in parallel below another box stands level with the span's first box, beside it, and its head hop is a cross-link the router draws. Loads on a net that is drawn as a tag pair are not folded: each stands in its own lane.

## ALIGN-PARALLEL

**Applies to:** every Parallel and every row of side-by-side circuits

Circuits side by side start at one top line; a row is as tall as its tallest part; the parts of one Parallel share a top, so a fan's source stands above its legs. Two parts rigid to each other at different heights can never be level, so the later one is no member of the row group's level. A stagger of parallel parts is a bug in this row's home.

## BOX-BY-ITS-PINS

**Applies to:** every box wired to one function with more ports

A part stands next to the box pins it is wired to: under or over them at their x when it hangs on one box. A box hangs on a host of its own unit when all its wired far ends are on one function with strictly more ports (`derive.hangs_on`); equal counts never hang, and a box whose host hangs does not. It stands on its pins when both are boxes, it has no column, its pins are on one edge and its host pins on the other, the host pins rise in its marking order and the boxes of one host edge fit the page without interleaving; else it stands as a card. A host and its hung rows stand on one page, a row never mixing tiers.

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

The neighbour stands on the port's side and line; the lead is straight; no turn-back, else a reference pair. The turn-back exception is LEAD-STRAIGHT; second-throw terminals: M1. A free card pin stands clear of its neighbour column's reach (owner 10-26).

## BUNDLE

**Applies to:** every multi-conductor connection

One trunk with lanes at wire pitch; one fan per end toward the far end; a lane swap is one crossing; a black-box end stops at the outline. Each conductor of the trunk is a line of its own net from its first tap to its last tap. Lane ends: BUNDLE-LANE-END; the cut arrow: BUNDLE-ARROW.

## FAN-HUB-ONE-CONDUCTOR

**Applies to:** every free-sided element on a net of a fan

A free-sided element stands inline between two ends it has conductors to; with one conductor to a leg's head pin it stands over the trunk at that leg, as a hub does, only when the fan hangs (has no driver at its foot; in a driven fan it is a leaf); with none it is a leaf with its own lane (CHAIN-FROM-HEAD). In a fan with no driver the hub is the first through wired to a leg's head pin, whichever it is in the net's order, so that every lane of the fan meets its one trunk at the same stack index.

## BARE-CARD-2

**Applies to:** every card block with no column and no fan host that is wired by box pins to one card block

A card block with no column and no fan block that reaches it stands right after the one card block, bare or not, all its box-pin ends go to, and the cards of one host stand in the host's pin order. A bare host counts only when its other peers are all one-peer cards; a card of a chain, wired to two or more boxes, keeps its order and the unit's end.

## LONE-STRIP-SEAT

**Applies to:** every column block of strip terminals alone that meets no box pin and no fan

A lone column block stands right after the one card or fan block that shares its strip; when none or several, the one that shares its net. With several or none of those, it keeps its place.

## ALIGN-RETRY

**Applies to:** every page's level alignments and foreign clearances

A page whose foreign clearances the alignments refuse is solved again, its tangled trunks' legs hanging loose under them and a pushed attached column hanging at least the shortest wire below. A level alignment or leg alignment that cannot hold is dropped and reported as ALIGN_DROPPED, naming it; a page no retry solves is refused, naming the ring of symbols.

## BUNDLE-LEGS

**Applies to:** every bundle cut with one-sided legs

A bundle with one-sided legs: each leg leaves at the cut and drops; the bundle arrow moves right by one marker step per leg, its box after the last leg drop. Amends the single-arrow stand of BUNDLE-ARROW (lane pitch 8 is below the box half 8). A leg never starts inside its own trunk run: a one-lane leg whose stand lies at or past the trunk end starts at the trunk end. A leg past that room is no leg: its end stands at the trunk end (TRUNK_END).

## CARD-PIN-PAST-NEIGHBOUR

**Applies to:** every card pin that has a free neighbour column

A free card pin stands a grid past its neighbour column's reach, so the card is wider; the relays are never lowered to make room.

## CARD-PIN-PAIR

**Applies to:** every row with a pin_pairs option (a card's N and S pins)

A packed row counts and pairs only the pins a column holds; a pin no column holds, drawn or hidden, never moves a held pin.

## COIL-UNDER-CHANNEL

**Applies to:** every coil a PLC channel pin switches

A coil that a PLC channel pin switches stands above or below that channel's box edge, as the box's side rule places its circuit, in the box's pin order, on whichever coil terminal the channel wires, and never beside its contacts; the contacts stay in the circuits they switch. Every pin of a part-less external device counts as a channel.

## LANE-CLEAR

**Applies to:** every pair of neighbouring lanes beside one shared symbol

Beside one shared symbol, the lanes and the multi-pole symbols (each as one block) on one side are pushed right until their keep-outs clear, never body to body. A lane's wire counts as a body: a lane's own body stands clear of a neighbour lane's wire at any height, as no height is known where the lanes are set.

## FUNCTION-BLOCK-DRAWS-ITS-WIRES

**Applies to:** every function of a device with two functions or more, wired in a function block

A function whose wires were all made in one function block B, not its device's block, is drawn in B when B draws a function of its own by home membership; wired in two blocks, or in a block that draws nothing, it stays in its device's block. An authored d.layout.draw_in wins. A function block that holds only a connection draws nothing of its own. A function of kind TERMINAL, SUPPLY, CONNECTOR or PLC_CHANNEL is drawn with its item and never follows its wires (derive.drawn_groups._DRAWN_WITH_ITEM).

## TRUNK-Y-APART

**Applies to:** every two trunks of one row whose spans overlap

Two trunks of one row whose spans overlap never share a y, whatever side of the row their fans stand on. The edge between two levels holds the arrow room of the upper trunk's own markers, as drawn on the current cut: a tag counts only at a pin the trunk's fan attaches to.

## PIN-PITCH-OWN

**Applies to:** every generic box

A generic box keeps one pitch, from the longest marking among its pins printed under no connector; a pin printed under a connector (`-U2-X1:1`) takes more when its marking needs it, for itself only (cites STRAIGHT).
