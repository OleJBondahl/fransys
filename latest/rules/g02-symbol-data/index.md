# G02-SYMBOL-DATA

The drawing rule G02-SYMBOL-DATA and its detail rules.

## G02-SYMBOL-DATA

**Applies to:** every drawn thing

Every symbol, box, table, marker, frame, wire style, stroke width and dash pattern is symdef or electrical_symbols data with its size, keep-out, ports and slots; layout moves and turns them, render calls symdef; a function draws its part's `symbol=`, else the es table's key, else a box.

## SYMDEF-DATA

**Applies to:** every drawn thing

Every drawn thing is symdef data with its size, keep-out, ports and slots; layout positions and turns, render calls symdef. For every DrawnSymbol on the example pages, the symbol render draws equals the one layout measured (same ports at the same positions).

## LIBRARY-SYMBOL

**Applies to:** every drawn function

The part's `symbol=`, else the es table's key, else a box; a library symbol beats a box; each symbol follows IEC 60617.

## ACTUATOR-PLACEMENT

**Applies to:** every device with a manual actuator and several contacts or poles

One switching path is one function with N poles. Functions moved together (the actuator group of one operated_by, or the contacts of one coil) that stand side by side in one circuit block draw as one symbol with one actuator and one linkage; drawn apart they keep their own symbols and cross-references.

## SWITCH-SYMBOLS

**Applies to:** every position switch, e-stop and overload relay

A position (limit) switch draws a dashed line from the moving contact ending in a small circle (a roller), with no triangle or solid lever. The e-stop is the full symbol: mushroom head on the left, positive-opening mark and latching mark. An overload relay's main path draws one thermal-overload box per pole, no breaker-style crosses; only 95-96 opens. A motor uses the library symbol motor-3ph-pe on both engines.

## M1

**Applies to:** every changeover contact and every contact whose common closes to two make throws

A contact with a common stands with the common (11) on top and its throws below, like 13-14 and 95-96; a common with two make throws draws as the two-make contact, the first make straight below the common as `no`, the second 2 M to its right as `no2`, in the natural order of the throws' markings; a changeover keeps `nc` and `no`; the fix is in the symbol data.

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
