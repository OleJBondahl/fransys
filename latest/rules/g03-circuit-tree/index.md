# G03-CIRCUIT-TREE

The drawing rule G03-CIRCUIT-TREE and its detail rules.

## G03-CIRCUIT-TREE

**Applies to:** every two-ended symbol on a wire

Per region of the wiring (rails, open ends and hubs end it) the symbols form one tree: a series is one column, source first; a parallel's first branch stands plumb under its predecessor and each further branch one parallel_pitch right (a floor under the keep-out pitch), the parts sharing a top; what follows stands under the tallest.

## SERIES-PARALLEL

**Applies to:** every two-ended symbol on a wire

Symbols stand as one series-parallel tree per region of the wiring: a series in one column, source first; a parallel side by side, joined at both ends (its plumb and pitch: PARALLEL-FIRST-PLUMB; its shared top: ALIGN-PARALLEL). Rails, open ends and hubs end a region; a non-series-parallel region gets NOT_SERIES_PARALLEL.

## PARALLEL-FIRST-PLUMB

**Applies to:** every parallel of a series-parallel tree and every fan of loads off one net

The first branch of a parallel stands in its series predecessor's lane, plumb under it. Each further branch stands parallel_pitch (G) right of the branch before it, or further when the keep-out pitch needs more: parallel_pitch is a floor under KEEP-OUT's pitch, not a second rule. A symbol after the parallel stands below the tallest branch. The first branch is the first of Parallel.parts; the tallest has no privilege. A fan of loads off one net below a series foot: the first load by designation stands plumb under the driver (off a box pin: `topology_fans:plumbed`, drawn once by the fan), each next load parallel_pitch right of the one before, or further. The next loads and a fan off a lane foot are pending FAN-PLUMB-2. A box in parallel below another box stands level with the span's first box, beside it, and its head hop is a cross-link the router draws. Loads on a net that is drawn as a tag pair are not folded: each stands in its own lane.

## CHAIN-COLUMN

**Applies to:** every chain of devices and every path taller than its column

A chain of devices (each hop wires one device to the next) draws as one box per device down a column, the pins facing the previous device on top and those facing the next below. A chain holds each symbol at most once; a net that would bring it back to a symbol it holds is an ordinary net (layout-0576). Two-net boxes in series stand as a run whatever the run's ends wire; a closed loop opens before its first box. A tall chain: CHAIN-COLUMN-TALL; a selector: M1.

## NET-END-THROUGH

**Applies to:** every element with both pins on one wiring net

A free-sided element (a terminal) with both pins on the net passes it through: one through end. A pole with both pins on the net is a short, and each pin is its own end. A linked pole (an overload's main pole) stands between two nets, as its conductors run, so no pole passes a net through.

## ALIGN-PARALLEL

**Applies to:** every Parallel and every row of side-by-side circuits

Circuits side by side start at one top line; a row is as tall as its tallest part; the parts of one Parallel share a top, so a fan's source stands above its legs. A stagger of parallel parts is a bug in this row's home.

## PART-POLE-SIDE

**Applies to:** every protecting function whose part states a conductive link between pins

A pole is a CONDUCTIVE link between a line pin and a load pin, as the part states its sides. A protecting function's conductive link without sides is an ERROR (PART_POLE_WITHOUT_SIDE).
