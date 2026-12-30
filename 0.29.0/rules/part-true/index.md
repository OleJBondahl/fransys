# PART-TRUE

The drawing rule PART-TRUE and its detail rules.

## PART-TRUE

**Applies to:** every symbol of a part

A symbol shows the part as built: a contact at rest with its common, a pole line to load as the part states, a fuse inside a terminal as one symbol with its two nets apart.

## M1

**Applies to:** every changeover contact, every contact whose common closes to two make throws, and every changeover whose throws state side = "line" or go to different strips, every actuator group or coil with several contacts, and every position switch, e-stop, overload relay and motor

A contact with a common stands with the common (11) on top and its throws below, like 13-14 and 95-96; a common with two make throws draws as the two-make contact, the first make straight below the common as `no`, the second 2 M to its right as `no2`, in the natural order of the throws' markings; a changeover keeps `nc` and `no`; the fix is in the symbol data. A changeover whose throws state side = "line" is a selector: drawn turned, its commons toward the load and its line-side throws toward the source. The throw terminals of a changeover stand in one row under their pole, with no marker. Functions moved together (the actuator group of one operated_by, or the contacts of one coil) that stand side by side in one circuit block draw as one symbol with one actuator and one linkage; drawn apart they keep their own symbols and cross-references. A limit switch draws the position switch once; the e-stop draws as the full symbol; an overload relay draws one thermal-overload box per pole and only 95-96 opens; a motor draws as the three-phase motor with PE.

## BOX-CONTACT

**Applies to:** every box device that also has a contact function

The box keeps its box-drawn functions (inputs on top, output below); the contact stands in the circuit it switches, labelled with the device tag and the box's position.

## STRIP-LANDING-SIDE

**Applies to:** every series hop on a terminal strip

A hop lands on the strip terminal's side that faces the unit holding the other end: a bare x[i] lands outer toward another unit and inner toward its own unit; x[i].outer names a field end.

## PART-POLE-SIDE

**Applies to:** every protecting function whose part states a conductive link between pins

A pole is a CONDUCTIVE link between a line pin and a load pin, as the part states its sides. A protecting function's conductive link without sides is an ERROR (PART_POLE_WITHOUT_SIDE).

## FUSE-TERMINAL

**Applies to:** every terminal function with a protective link between its two ports

A terminal whose ports a protective link joins (a fuse in the path) draws the es symbol `terminal-fuse`: one symbol, terminal, fuse, terminal (a connection circle at each end of the fuse), with the tag and the ports `n` and `s`, so its two nets stay apart on the drawing. It follows from the part's link kind; a part that authors `symbol=` keeps its own choice, refused with an ERROR when it draws two ports of the part at one point and no conductive link of the part joins them.

## GANG-LEAD-BOXED

**Applies to:** every pole gang

A pole gang is drawn as its lead's one symbol, holding the later members as its poles; the later members have no symbol of their own.
