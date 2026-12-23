# G08-POWER

The drawing rule G08-POWER and its detail rules.

## G08-POWER

**Applies to:** every pin on a power potential

A power net of three or more ports joined by wires ends in rail symbols at each pin. A bridge never counts and never draws. A bridge between two flagged terminals keeps the two joined by potential. A rail terminal inside a unit and the conductors that bond it are not drawn. A device pin wired to a rail terminal, or to another power pin, draws the rail's symbol. No wire joins two such pins, and the connection table keeps the wire (an anchored symbol's direction: LEAD-STRAIGHT). Two ports are a wire, PE as 24 V and GND. A conductor between two power pins stays symbols only when some drawing set draws both ends under one printed identity (`derive.power_identity`), else it and every conductor sharing a pin with it is a wire, routed with the reference fallback. A pin whose drawn conductor lands on a flagged rail terminal stays a stand (RAIL-CLOSURE). A rail is a declared group. `rail=` names its IEC 60445 conductor. The symbol follows the mark: PE the earth symbol, M the ground symbol, every other mark (L- with them) the supply symbol. A DC supply's `rail=fr.L_MINUS` states its minus is L-: the supply symbol with its name. A ground symbol is nameless only where the design has one 0 V potential; with two or more each prints its name. Earth is the protective conductor PE and ground is the zero-volt reference M, so the two never share a symbol. The rail prints the run's own name, nothing read from a supply or a voltage. Each flagged terminal and the pin wired to it take their own group's mark and name, so rails bonded to each other or to PE each print their own. An unflagged terminal draws as a terminal, a PE one too. Its two sides are no link, so a wire to it is a wire with no earth symbol. `d.earth` draws one symbol only on a pin that ends no conductor. A terminal only `d.earth` joins draws that one earth symbol and is never spare. Bridges are listed in the terminal table, never drawn. With `[export] hide_pe` every PE-net conductor, every unflagged PE terminal it reaches and the PE symbols on device pins, with their markings, are left off the drawing sheets and the lists keep them (a flagged PE terminal never draws) (HIDE-PE). Two unbonded nets that print one name in a cabinet are refused (RAIL_IDENTITY_SHARED). A unit boundary terminal on a power potential is the unit's interface and is drawn where its parent draws the boundary (layout-0120). The supply bar prints above the T; a ground symbol prints for a declared rail, under the source qualifier (`derive.rail_source_unit`) or beside a second 0 V potential (`derive.power.one_zero_volt`). A flagged PE rail's symbol prints its run name (PE when the run is unnamed). The bar's box is measured from the text (TEXT-BOX-MEASURED). The bar stays one size and a longer name is never refused. Every conductor sharing a pin is a wire. A conductor that ends at a flagged rail terminal is drawn by its drawn_by element at the pin and is never split away from the pin's stand. A power symbol stands only where a drawn conductor ends or `d.earth` lists the pin: a device pin or terminal side no drawn conductor reaches draws no symbol, of any kind (`derive.power.has_drawn_end`). A boundary rail wire ends at the receiving terminal with no power symbol; the reader finds the source at the wire's far end. A device's earth symbol carries no designation; the terminal it stands on keeps its own tag.

## BRIDGE-NO-WIRE-END

**Applies to:** every terminal reached only through a bridge

A terminal that only a bridge reaches draws no wire end for the bridge: the bridge is no wire, so the terminal is idle and listed in the terminal table, and only its real wires draw. Where one of its sides is reached by a wire, the bridge's side takes no stub of that wire.

## TEXT-BOX-MEASURED

**Applies to:** every slot that carries text

A slot's box is measured from its text by symdef (measure), read once in the layout symdef layer; the measured box is the obstacle: placement reserves it, and OVERLAP and OUT_OF_PAGE see its ink. A longer text widens its box and is never refused; no fixed-width slot box and no overflow finding. `slot_ink` is the slot text's ink (`symbols.ink_boxes`), not its measured room. Room is the measured size of what is drawn; no room is reserved for a text or mark that is not drawn. Until MEASURE-LOOP these still reserve: where_room, the block's reserved room, the arrow's reserved height, the anchored symbol's straight-pose box.

## BOX-HIDE-PE

**Applies to:** every generic box under `[export] hide_pe`

With hide_pe set, a pin on the PE net is left off a generic box, as a plain symbol leaves its PE pin off; without it the pin is drawn.
