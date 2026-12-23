# G04-FLOW-DOWN

The drawing rule G04-FLOW-DOWN and its detail rules.

## G04-FLOW-DOWN

**Applies to:** every column, box and turned symbol

A column runs down from its supply end; every entry port faces N; cells stack from the top; a symbol turns as one; a box's pins sit on the side its circuit is on, pin over pin; a power symbol continues its pin's direction.

## BOX-SIDES

**Applies to:** every box

Flow in N, out S; a signal box supply N, return S; a box whose pins are all power pins puts them all on N with a straight riser for the return; a box whose every function is a connector puts every pin on N (CBA6), drawn as the all-power box; the rest in halves; pin over pin: pin k of the foot edge stands under pin k of the head edge, up to the shorter edge, a pin on a column that spans two pins excepted (enforced in `fransys_layout.core.pack_row:_card` through the `card_edges` option, BT-3). A part whose function states `box_side = "top" | "bottom"` puts every pin of that function on N or S, before all of these. Next, in a box whose every function states a line and a load side and takes no energy (a pass-through module), line is N and load S, before the rank split and the power rule. A pin that no bundle holds is a loose pin: when the halves put every pin on one side and a loose pin exists, one loose pin moves to the other side (the last when all stand N, the first when all stand S), so such a box never stands one-sided. When some pins of a box are placed by a part's `box_side` or the line and load pair and the rest are not split by rank, the rest stand S. A box that hangs on another box (BOX-BY-ITS-PINS) turns every pin to face its host's pins, a stated `box_side` winning.

## FLOW-DOWN

**Applies to:** every column and turned symbol

The series runs down from its supply end; the entry faces N; poles side by side; end points in one row (M1); cells stack from the top. A chain end at a box-drawn function anchors it: the pin wired to the box faces the box (layout-0181); a head box anchors nothing, its circuit stays above the box. A symbol turns as one. An anchored chain still wins. Otherwise, if any chain of the symbol stands in a bundle, every chain of that symbol takes the bundle's turn. Otherwise all chains take the column's sum.

## COIL-UNDER-CHANNEL

**Applies to:** every coil a PLC channel pin switches

A coil that a PLC channel pin switches stands above or below that channel's box edge, as the box's side rule places its circuit, in the box's pin order, on whichever coil terminal the channel wires, and never beside its contacts; the contacts stay in the circuits they switch. Every pin of a part-less external device counts as a channel.
