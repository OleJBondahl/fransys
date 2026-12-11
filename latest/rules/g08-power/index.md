# G08-POWER

The drawing rule G08-POWER and its detail rules.

## G08-POWER

**Applies to:** every pin on a power potential

A power net of three or more ports joined by wires ends in rail symbols at each pin; a bridge never counts and never draws, except one between two flagged terminals, which stays joined by potential; two ports is a wire, PE as 24 V and GND; a conductor between two power pins stays symbols only when some drawing set draws both ends under one printed identity (`derive.power_identity`), else it and every conductor sharing a pin with it is a wire, routed with the reference fallback; a pin whose drawn conductor lands on a flagged rail terminal stays a stand (RAIL-CLOSURE); a rail is a declared group (`rail=True`); an unflagged terminal draws as a terminal, a PE one too: its two sides are no link, so a wire to it is a wire with no earth symbol, and `d.earth` draws one symbol only on a pin that ends no conductor; a terminal only `d.earth` joins draws that one earth symbol and is never spare; bridges are listed in the terminal table, never drawn; with `[export] hide_pe` every PE-net conductor, every unflagged PE terminal it reaches and the PE symbols on device pins, with their markings, are left off the drawing sheets and the lists keep them (a flagged PE terminal never draws) (HIDE-PE); a supply net behind a protective device prints its supply name and the tag of the nearest such device, `24 V -F2` (`derive.facts.protected`), and two nets that share one name with no unique device between them are refused (RAIL_IDENTITY_SHARED); a unit boundary terminal on a power potential is the unit's interface and is drawn where its parent draws the boundary (layout-0120); only the supply bar prints, above the T (and a ground symbol only under the source qualifier, `derive.rail_source_unit`), in a box measured from the text (TEXT-BOX-MEASURED); the bar stays one size and a longer name is never refused. Every conductor sharing a pin is a wire. A conductor that ends at a flagged rail terminal is drawn by its drawn_by element at the pin and is never split away from the pin's stand. A power symbol stands only where a drawn conductor ends or `d.earth` lists the pin: a device pin or terminal side no drawn conductor reaches draws no symbol, of any kind (`derive.power.has_drawn_end`). A boundary rail wire ends at the receiving terminal with no power symbol; the reader finds the source at the wire's far end.

## POWER-NET

**Applies to:** every pin on a power potential

A rail terminal inside a unit and the conductors that bond it are not drawn. A device pin wired to a rail terminal, or to another power pin, draws the rail's symbol, and no wire joins two such pins; the wire list keeps the wire. The anchored symbol's direction: POWER-SYMBOL-DIRECTION.

## BRIDGE-NO-WIRE-END

**Applies to:** every terminal reached only through a bridge

A terminal that only a bridge reaches draws no wire end for the bridge: the bridge is no wire, so the terminal is idle and listed in the terminal table, and only its real wires draw. Where one of its sides is reached by a wire, the bridge's side takes no stub of that wire.

## TEXT-BOX-MEASURED

**Applies to:** every slot that carries text

A slot's box is measured from its text by symdef (measure), read once in the layout symdef layer; the measured box is the obstacle: placement reserves it, and OVERLAP and OUT_OF_PAGE see its ink. A longer text widens its box and is never refused; no fixed-width slot box and no overflow finding. `slot_ink` is the slot text's ink (`symbols.ink_boxes`), not its measured room.
