# WHERE-WIRED

The drawing rule WHERE-WIRED and its detail rules.

## WHERE-WIRED

**Applies to:** every thing wired into more than one set

A thing is drawn in every set that wires it; for a unit's own set UNIT-SCOPE decides, this rule holds for every other set. A symbol whose pins are one node is drawn again wherever a wire of it needs one. A black box and a device on one page are joined by a wire.

## SAME-PAGE-BLACK-BOX-WIRE

**Applies to:** every black-box unit on the page of a device it is wired to

A unit's black box and a device on the same page are joined by a drawn wire; arrows and stubs only for an end on another page.
