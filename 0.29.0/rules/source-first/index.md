# SOURCE-FIRST

The drawing rule SOURCE-FIRST and its detail rules.

## SOURCE-FIRST

**Applies to:** every page

Reading follows energy and signal from source to load, read from pins and wires. The axis is set per view level: down on circuit pages, across on block diagrams.

## SERIES-PARALLEL

**Applies to:** every two-ended symbol on a wire

Symbols stand as one series-parallel tree per region of the wiring: a series in one column, source first; a parallel side by side, joined at both ends (its plumb and pitch: PARALLEL-FIRST-PLUMB; its shared top: ALIGN-PARALLEL). Rails, open ends and hubs end a region; a non-series-parallel region gets NOT_SERIES_PARALLEL.

## CHAIN-COLUMN

**Applies to:** every chain of devices and every path taller than its column

A chain of devices (each hop wires one device to the next) draws as one box per device down a column, the pins facing the previous device on top and those facing the next below. A chain holds each symbol at most once; a net that would bring it back to a symbol it holds is an ordinary net (layout-0576). A box with more pins wired to parts than to its neighbour boxes is in no chain (layout-0695). Two-net boxes in series stand as a run whatever the run's ends wire; a closed loop opens before its first box. A tall chain: CHAIN-COLUMN-TALL; a selector: M1.

## BOX-SIDES

**Applies to:** every box

Flow in N, out S, each part of a split box by its own pins; a signal box supply N, return S; a box whose pins are all power pins puts them all on N with a straight riser for the return; a box whose every function is a connector puts every pin on N (CBA6), drawn as the all-power box; the rest in halves; pin over pin: pin k of the foot edge stands under pin k of the head edge, up to the shorter edge, a pin on a column that spans two pins excepted (enforced in `fransys_layout.core.pack_row:_card` through the `card_edges` option, BT-3). A part whose function states `box_side = "top" | "bottom"` puts every pin of that function on N or S, before all of these. Next, in a box whose every function states a line and a load side and takes no energy (a pass-through module), line is N and load S, before the rank split and the power rule. A pin that no bundle holds is a loose pin: when the halves put every pin on one side and a loose pin exists, one loose pin moves to the other side (the last when all stand N, the first when all stand S), so such a box never stands one-sided. When some pins of a box are placed by a part's `box_side` or the line and load pair and the rest are not split by rank, the rest stand S. A box that hangs on another box (BOX-BY-ITS-PINS) turns every pin to face its host's pins, a stated `box_side` winning.

## FLOW-DOWN

**Applies to:** every column and turned symbol

The series runs down from its supply end; the entry faces N; poles side by side; end points in one row (M1); cells stack from the top. A chain end at a box-drawn function anchors it: the pin wired to the box faces the box (layout-0181); a head box anchors nothing, its circuit stays above the box. A symbol turns as one. An anchored chain still wins. A box function that takes energy and meets both ends of a chain biases neither: the chain runs beside its supply input, and the side decides. Otherwise, if any chain of the symbol stands in a bundle, every chain of that symbol takes the bundle's turn. Otherwise all chains take the column's sum.
