# G04-FLOW-DOWN

The drawing rule G04-FLOW-DOWN and its detail rules.

## G04-FLOW-DOWN

**Applies to:** every column, box and turned symbol

A column runs down from its supply end; every entry port faces N; cells stack from the top; a symbol turns as one; a box's pins sit on the side its circuit is on, pin over pin; a power symbol continues its pin's direction.

## BOX-SIDES

**Applies to:** every box

Flow in N, out S; a signal box supply N, return S; a box whose pins are all power pins puts them all on N with a straight riser for the return (CROSS-HALF-TAGS); the rest in halves; pin over pin: pin k of the foot edge stands under pin k of the head edge, up to the shorter edge, a pin on a column that spans two pins excepted (enforced in `fransys_layout.core.pack_row:_card` through the `card_edges` option, BT-3). A part whose function states `box_side = "top" | "bottom"` puts every pin of that function on N or S, before all of these.

## FLOW-DOWN

**Applies to:** every column and turned symbol

The series runs down from its supply end; the entry faces N; poles side by side; end points in one row (SECOND-THROW-ROW); cells stack from the top. A chain end at a box-drawn function anchors it: the pin wired to the box faces the box (layout-0181); a head box anchors nothing, its circuit stays above the box. A symbol turns as one. An anchored chain still wins. Otherwise, if any chain of the symbol stands in a bundle, every chain of that symbol takes the bundle's turn. Otherwise all chains take the column's sum.

## POWER-SYMBOL-DIRECTION

**Applies to:** every anchored power or contact symbol

An anchored power or contact symbol continues its pin's direction, and the symbol itself may be turned 180 degrees as needed; the lead never bends (no 180 bending). The straight pose's box is reserved at placement.

## CHANGEOVER-SELECTOR

**Applies to:** every changeover whose throws state side = "line"

A changeover whose throws state side = "line" is a selector: the series enters at the throws, the common is below, toward the load. CHANGEOVER-COMMON-TOP stays the default of an unturned changeover.

## COIL-UNDER-CHANNEL

**Applies to:** every coil a PLC channel pin switches

A coil that a PLC channel pin switches stands above or below that channel's box edge, as the box's side rule places its circuit, in the box's pin order, on whichever coil terminal the channel wires, and never beside its contacts; the contacts stay in the circuits they switch and the coil's contact table lists them. Every pin of a part-less external device counts as a channel.
