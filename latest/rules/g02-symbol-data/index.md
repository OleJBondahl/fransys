# G02-SYMBOL-DATA

The drawing rule G02-SYMBOL-DATA and its detail rules.

## G02-SYMBOL-DATA

**Applies to:** every drawn thing

Every symbol, box, table, marker, frame, wire style, stroke width and dash pattern is symdef or electrical_symbols data with its size, keep-out, ports and slots; layout moves and turns them, render calls symdef; a function draws its part's `symbol=`, else the es table's key, else a box. A multi-pole switching or protective symbol is its single-pole symbol repeated; symbols compose from symbols.

## SYMDEF-DATA

**Applies to:** every drawn thing

Every drawn thing is symdef data with its size, keep-out, ports and slots; layout positions and turns, render calls symdef. For every DrawnSymbol on the example pages, the symbol render draws equals the one layout measured (same ports at the same positions).

## LIBRARY-SYMBOL

**Applies to:** every drawn function

The part's `symbol=`, else the es table's key, else a box; a library symbol beats a box; each symbol follows IEC 60617.

## M1

**Applies to:** every changeover contact, every contact whose common closes to two make throws, and every changeover whose throws state side = "line" or go to different strips, every actuator group or coil with several contacts, and every position switch, e-stop, overload relay and motor

A contact with a common stands with the common (11) on top and its throws below, like 13-14 and 95-96; a common with two make throws draws as the two-make contact, the first make straight below the common as `no`, the second 2 M to its right as `no2`, in the natural order of the throws' markings; a changeover keeps `nc` and `no`; the fix is in the symbol data. A changeover whose throws state side = "line" is a selector: drawn turned, its commons toward the load and its line-side throws toward the source. The throw terminals of a changeover stand in one row under their pole, with no marker. Functions moved together (the actuator group of one operated_by, or the contacts of one coil) that stand side by side in one circuit block draw as one symbol with one actuator and one linkage; drawn apart they keep their own symbols and cross-references. A limit switch draws the position switch once; the e-stop draws as the full symbol; an overload relay draws one thermal-overload box per pole and only 95-96 opens; a motor draws as the three-phase motor with PE.

## PCB-SYMBOLS

**Applies to:** every part whose symbol is an LED, inductor, Zener diode, NPN or PNP transistor, N or P MOSFET, crystal, polarized capacitor or op-amp

Each of these ten is its own electrical_symbols symbol in IEC style (a tag slot, the pins as marked ports, no rating field), reached by a part's `symbol = "<slug>"`; the drawn shape is the library file's

## THERMISTOR-SYMBOL

**Applies to:** every part whose symbol is a thermistor (NTC, PTC or Pt100)

It is the one electrical_symbols symbol `thermistor` (the resistor body with the temperature mark, a tag slot with a value line); a part binds `symbol = "thermistor"` and states the variant as its value

## TRANSFORMER-BOX-NAMES

**Applies to:** every transformer-box symbol

A winding's two pin names read outward from their pins (first end west, second end east), each in a 3.5 M slot, so names never overprint at the 2 M pin pitch.

## FUSE-TERMINAL

**Applies to:** every terminal function with a protective link between its two ports

A terminal whose ports a protective link joins (a fuse in the path) draws the es symbol `terminal-fuse`: one symbol, terminal, fuse, terminal (a connection circle at each end of the fuse), with the tag and the ports `n` and `s`, so its two nets stay apart on the drawing. It follows from the part's link kind; a part that authors `symbol=` keeps its own choice, refused with an ERROR when it draws two ports of the part at one point and no conductive link of the part joins them.

## SWITCH-OPERATOR-SYMBOLS

**Applies to:** every switch function with an operator

A switch operated by push, turn or position draws the push-button, selector or position-switch symbol, the make form when the function's link state is operated and the break form when it is at rest. One operated by a mushroom head draws the emergency-stop symbol at rest and the plain make contact when operated.

## CONNECTOR-GENDER-SYMBOLS

**Applies to:** every connector function

A connector contact draws contact-female, contact-male or plain contact by the gender its part states; a connector with no gender draws the plain contact. It applies to the single-pin view; a connector is drawn as a box until that view exists.

## GENERIC-SWITCH-SYMBOLS

**Applies to:** every switch and generic function with no operator, and every protection function

A switch or generic function with no operator draws break-contact when its link state is at rest and make-contact when it is operated; a generic function with neither state draws a box. A protection function whose type names no symbol draws circuit-breaker.

## MOTOR-BY-PORT-NAMES

**Applies to:** every actuator function

An actuator draws the three-phase motor symbol when every port name is a motor terminal (U, V, W, U1, V1, W1, PE); one other port name makes it a box.

## LEG-REACHES-REFERENCE

**Applies to:** every pin of a placed symbol

A placed symbol draws its leg to every pin that a wire or a reference reaches; a pin with neither has no leg.

## PROTECTION-FIRST-SYMBOL

**Applies to:** every protection function

A protection function whose type has library symbols draws the first of them, before any table row.

## PORT-BINDING-PATHS

**Applies to:** every function bound to a symbol

A model port binds to the symbol port by its changeover throw, else by the part's port map, else by the same name, else to the symbol's single port, else through its pole pair; a changeover port in a port map is refused.

## GANG-LEAD-BOXED

**Applies to:** every pole gang

A pole gang is drawn as its lead's one symbol, holding the later members as its poles; the later members have no symbol of their own.
