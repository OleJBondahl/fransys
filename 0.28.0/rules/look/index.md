# LOOK

The drawing rule LOOK and its detail rules.

## LOOK

**Applies to:** every symbol and line

A thing has one IEC symbol, the same on every page and document. Layout places, turns, gives room to and repeats every symbol by the same rules, reading only its size, pins, wires and texts, never what it is; where one symbol fits, any symbol of that size fits. A line's weight, style and colour state its class and nothing else. A multi-pole switching or protective symbol is its single-pole symbol repeated; symbols compose from symbols.

## SYMDEF-DATA

**Applies to:** every drawn thing

Every drawn thing is symdef data with its size, keep-out, ports and slots; layout positions and turns, render calls symdef. For every DrawnSymbol on the example pages, the symbol render draws equals the one layout measured (same ports at the same positions).

## SVG-IDENTITY

**Applies to:** every drawn thing on a page

Each symbol, wire and outline of a page SVG carries its drawn id, its class and `data-*` values that name model records by id; a text carries its owner; identity changes no ink. Every `data-item`, `data-function`, `data-group` and `data-port` value gives its source lines; no local path is in the SVG.

## LIBRARY-SYMBOL

**Applies to:** every drawn function

The part's `symbol=`, else the es table's key, else a box; a library symbol beats a box; each symbol follows IEC 60617.

## PCB-SYMBOLS

**Applies to:** every part whose symbol is an LED, inductor, Zener diode, NPN or PNP transistor, N or P MOSFET, crystal, polarized capacitor or op-amp

Each of these ten is its own electrical_symbols symbol in IEC style (a tag slot, the pins as marked ports, no rating field), reached by a part's `symbol = "<slug>"`; the drawn shape is the library file's

## THERMISTOR-SYMBOL

**Applies to:** every part whose symbol is a thermistor (NTC, PTC or Pt100)

It is the one electrical_symbols symbol `thermistor` (the resistor body with the temperature mark, a tag slot with a value line); a part binds `symbol = "thermistor"` and states the variant as its value

## REFERENCE-TINTS

**Applies to:** every net reference marker in the PDF

A net reference gets one of eight light tints (fill; black text), the same net the same tint on every page; the text is unchanged. The tint set is fixed (`[look] ref_tints`) and none may read as a wire colour of the WIRE-COLOUR table. The overview zooms to individual pins and highlights what a clicked pin connects to. Follow-up (known-issue entry): the check that a tint never reads as a wire colour, and the overview highlight in the tint (it uses the accent colour today).

## CONNECTOR-BOX

**Applies to:** every connector function

A connector is drawn as a generic box, unless the author shows it as single pins (`fr.layout.connector_view`, else its unit's profile; CONNECTOR-GENDER-SYMBOLS); a box is drawn as a PLC channel is, with every pin on N (BOX-SIDES); its used pins show, or every pin with hiding off. A wired pin prints its number in the box. A pin claimed by a drawn role function (`connector =`) shows once, on the port that is wired, else on the claiming one. A part-file function of kind connector takes no `symbol` (CONNECTOR_SYMBOL_NOT_ALLOWED).

## ONE-DATA-MANY-VIEWS

**Applies to:** every fact drawn in more than one document

Two documents may draw one fact differently (a unit's rail as a power symbol on its own pages, as black-box terminals on the container page); that is no disagreement. Do not unify the views.

## CABLE-DRAWING-LOOK

**Applies to:** every cable drawing

C1: no colour is written on a cable drawing. D2: the cable heading says screened, and no shield geometry is drawn. G2: an end by others draws solid and unmarked, like our own; a by-others cable's heading ends "by others". H2: a blank end is bare wire ends with short stubs and no text, only where the end is blank (a nested unit document). I1: a wire label stands in the core row only, when set, with no separator. J1: one drawing per harness, the cables' solid boxes inside one dashed harness box.

## TRANSFORMER-BOX-NAMES

**Applies to:** every transformer-box symbol

A winding's two pin names read outward from their pins (first end west, second end east), each in a 3.5 M slot, so names never overprint at the 2 M pin pitch.

## SWITCH-OPERATOR-SYMBOLS

**Applies to:** every switch function with an operator

A switch operated by push, turn or position draws the push-button, selector or position-switch symbol, the make form when the function's link state is operated and the break form when it is at rest. One operated by a mushroom head draws the emergency-stop symbol at rest and the plain make contact when operated.

## CONNECTOR-GENDER-SYMBOLS

**Applies to:** every connector function

A connector contact draws contact-female, contact-male or plain contact by the gender its part states; a connector with no gender draws the plain contact. It applies to a connector shown as single pins (CONNECTOR-BOX): each wired or mated pin is one contact, an unused pin is not drawn, and a mate reference stands at the contact's mating port.

## GENERIC-SWITCH-SYMBOLS

**Applies to:** every switch and generic function with no operator, and every protection function

A switch or generic function with no operator draws break-contact when its link state is at rest and make-contact when it is operated; a generic function with neither state draws a box. A protection function whose type names no symbol draws circuit-breaker.

## MOTOR-BY-PORT-NAMES

**Applies to:** every actuator function

An actuator draws the three-phase motor symbol when every port name is a motor terminal (U, V, W, U1, V1, W1, PE); one other port name makes it a box.

## PROTECTION-FIRST-SYMBOL

**Applies to:** every protection function

A protection function whose type has library symbols draws the first of them, before any table row.

## PORT-BINDING-PATHS

**Applies to:** every function bound to a symbol

A model port binds to the symbol port by its changeover throw, else by the part's port map, else by the same name, else to the symbol's single port, else through its pole pair; a changeover port in a port map is refused.
