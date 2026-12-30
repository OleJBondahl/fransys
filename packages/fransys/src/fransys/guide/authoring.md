# Authoring a design

> Offline copy. Read the official docs for your version at https://fransys.bondahl.no/X.Y.Z/ (X.Y.Z is `fransys.__version__`), or https://fransys.bondahl.no/X.Y.Z/llms.txt. Use this copy only offline.

This page teaches how to write a design with `fr.design`: places, group blocks, devices, terminal
strips, wires, cables, supplies and layout advice. Each task has one spelling, shown
first written out and then with Python around it.

Needs: `import fransys as fr` and a part library ([Use a part library](parts.md)).

A `Design` is one object with no global state. Every call returns a handle, never a string, and later calls take it. A design is a draft: `fr.build(d)` freezes it (see `build.md`).

## Easy and efficient

Each task is shown twice and builds the same model both times. The easy level writes the circuit out,
one device and one wire per line. The efficient level uses the same calls with Python around them: a
loop over a table, a function for a circuit that repeats. Both use the same calls.

The pair below is a group block with devices. The pairs for series and branches are on `series.md`.
The sections after them list the one-call tasks.

## Name a place and a group block

A place is where units and field devices stand: a room, a site, a ship's hold. `d.location("HOLD", text)`
names it and returns its `fr.Location`; `location=` on `d.device` takes that handle and puts devices there. `fr.design(location="HOLD")` declares the default place, and `d.location("HOLD", "")` then returns its handle. A cabinet is not a place.
It is a unit that holds components, units and wires (see `units.md`). A group block is one circuit,
such as one pump's or one string's. `with d.group("LAMPS", text):` puts every device and terminal strip made inside it
in that block. A circuit is never a place. Tags are bare: `"HOLD"`, never `"+HOLD"`, and a prefixed
tag raises. A name is a plain label (`"Main hall"`) or a code (`"C1"`). A name with a sign, `-`, `.`, outer spaces or a padded number (`"C01"`) raises. The error says how to write it.

What `location=` changes, on every call that takes it.

| value | effect |
|---|---|
| `...` (the default) | The item takes the design's place, the one `fr.design(location=)` named. With none named, it has no place. |
| `hold` | The `fr.Location` that `d.location("HOLD", text)` returned. The item stands in that place. Its designation gains the prefix `+HOLD`, or `+HOLD+BATT` in a nested place. A name string raises an error, and so does a handle for a place this design has not declared; the error lists the declared places. |
| `None` | The item has no place, even when the design names one. |

A place sorts the lists by place and sets the `+` part of the printed designation. It does not move a cell on a drawing: `fr.series` does.

`d.device(tag, part, location=, parent=, mounted_on=, interface=, unused=, name=, description=)` adds one device. `description=` prints under the designation in the head of a box the device is drawn as, wrapped to the box. Make it a short descriptive name such as `Contactors` or `Current Sensor`. The part's catalogue description never prints there.
`unused=` works on a boundary device and on an internal one.
On an internal device, `unused=True` declares its unwired functions as spares. A spare is left off the page and counted in `SPARE_FUNCTIONS` (INFO). Without it, a function on no net gives `FUNCTION_NOT_WIRED` (WARNING). `d.unused(...)` is another call: it declares open boundary points of a nested unit.
A contact block with `parent=` an operator head prints the head's tag, as `-S1:11` (guide `part-file-fields.md`).
`part` is a manufacturer part number such as `"DEMO-LAMP-24"`.

A second call with a tag already used by a device or a strip raises, naming both calls: keep the handle from the first call.
Floating tags: `d.device` and `d.harness` take `None` for the tag and number the item from its class code; a strip or cable needs its tag.
Pass `name=`, the identity a released number holds to; a floating call with no `name=` raises.
An accessory takes its holder's designation, no number of its own.

`external=True` marks an item supplied by others. Every call that makes an item takes it: `d.device`,
`d.terminal_strip` and `d.cable`. The item has no BOM line. A strip's terminals are external
with it; a cable's conductors carry no flag. Schematic pages frame its symbols with a solid, untitled outline. Cable drawings and block diagrams draw it like any other. Only a by-others cable's heading says "by others".

An external device or strip may take `None` for its part, when only its terminal names are known. It needs a tag. A part-less device names its terminals with `terminals=`, and a device with a part takes none. A part is an MPN string or a part class (its `mpn`, else its key). A part-less strip offers only `.outer`: see `detail.md`, "Equipment others supply".

```python title="design.py"
# easy: group block
import fransys as fr
from fransys.colours import BU

d = fr.design("demo_parts")
dc = d.dc_supply("24VDC", d.device("G1", "DEMO-PSU-24").output)
with d.group("RUN", "Pump run"):
    k1 = d.device("K1", "DEMO-CTR-3P-24")
    k2 = d.device("K2", "DEMO-CTR-3P-24")
    h1 = d.device("H1", "DEMO-LAMP-24")
    h2 = d.device("H2", "DEMO-LAMP-24")
    fr.series(dc.plus, k1.aux, h1.lamp, dc.minus, wire=(BU, 0.75))
    fr.series(dc.plus, k2.aux, h2.lamp, dc.minus, wire=(BU, 0.75))
```

```python title="design.py"
# efficient: group block
import fransys as fr
from fransys.colours import BU

LAMPS = {"H1": "K1", "H2": "K2"}  # lamp tag -> the contactor whose auxiliary contact lights it

d = fr.design("demo_parts")
dc = d.dc_supply("24VDC", d.device("G1", "DEMO-PSU-24").output)
with d.group("RUN", "Pump run"):
    for tag, contactor in LAMPS.items():
        k = d.device(contactor, "DEMO-CTR-3P-24")
        lamp = d.device(tag, "DEMO-LAMP-24")
        fr.series(dc.plus, k.aux, lamp.lamp, dc.minus, wire=(BU, 0.75))
```

`getattr(dev, f"DI{n}")` is the one spelling for a computed name. A name the device lacks raises an
error that `hasattr` reads as absent.

A pin is always reached through its function: `h1.lamp[1]`.

### A place inside a place

`d.location("BATT", text, within="HOLD")` puts the place `BATT` inside `HOLD`, named by its tag.
`HOLD` must exist already, or the call raises and lists the places. A device placed in `BATT`
prints `+HOLD+BATT`. Without `within=` a place sits at the root.

### Read a function or pin

A device has functions, and a function has pins. Both are plain attributes and brackets.

`Q1.coil` is a function by name, `Q1.coil.A1` a pin by name, and `Q1.coil[2]` a pin by number (a string in brackets is refused: write the attribute or the integer). Your type checker sees that on a generated part, not on a plain `fr.Fn` or a device made from an MPN string; the run refuses both.
A name or
marking the part lacks raises and lists the choices. The vocabulary is the electrotechnical one: a
make contact closes when its coil is on, a break contact opens, a line conductor is `L1`.

A printed marking that is not a Python name is read by its Python name. `dev.XLA_plus` reaches a function, and `dev.coil.XLA_plus` a pin, named `XLA+`: `+` gives `_plus`, `-` gives `_minus`,
any other non-word character `_`, and a leading digit gets `P_`, so `24V+` is `P_24V_plus` and the pin `1/L1`
is `P_1_L1`. On a part-less box the pin is on the device: `ext.P_24V_plus`.

## Wiring and cables

The series, branches, changeovers, wire colours and earth pins are on `series.md`, cables on `cables.md`.

## Strips, bridges and supplies

Terminal strips, runs, bridges and power rails are on [strips.md](strips.md). `d.dc_supply` and `d.ac_supply` are on [supplies.md](supplies.md).

## Plug a connector

`fr.mate(a, b)` plugs connector `a` into connector `b`, each a device with one function, in two different units.
A connector mated with the interface connector of a unit below it is drawn touching, pin on pin, inside
that unit's frame. A connector shown as single pins does not touch. Nor does a pair that cannot stand, one
too wide for the page or with pins that do not face it. Nor does a connector of a unit below that is wired
outside its unit. Any other mated pin whose partner stands on another page prints the partner pin as
a reference; on one page the mate is drawn as wires. The connector list has a Mate column.

Two mates are refused (`MATES_DISABLED`): inside one unit, on a connector with two mates. A wired
pin with no partner pin is an ERROR (`MATE_PIN_MISSING`).

## Interlock two contactors

`fr.interlock(k1, k2)` states a mechanical interlock between two devices with one coil each, in one unit. It is no conductor and adds no list line; a bought interlock is a device of its own.
Each coil's tag prints the other, `interlock -K2`, and links to the other coil when it is drawn. The word is the `[words]` key `interlock`.
The same device twice, a device without exactly one coil, two units and a pair stated twice are refused.

## Add a harness

A harness (`d.harness`) holds its plugs (`parent=`), its cables and the single wires between its plugs. The `SYSTEM` document draws it on a harness page. It lists the wires in the core list and `cores.csv`. A single wire has no core number, and its size stands with its colour. A harness or cable that no document draws or lists by core gives the WARNING `CABLE_NOT_SHOWN`. Its wires are not in the wire list, and it has no BOM line of its own. A harness inside a unit is read in that unit: the unit's document draws and lists it, and the `SYSTEM` document does not.

## PLC channels

Requesting, naming and numbering PLC channels are in [plc-channels.md](plc-channels.md).

## Title block, revision

`d.project(title=, number=, customer=, ...)` fills the title block and `d.revision(1, date=, text=)`
adds a history line. Both are optional.

## Bad values

A value that cannot be meant raises `fr.AuthorError` where you write it. Each of these is refused.

- A wire size or `length_m` of 0 or less.
- A strip `count` below 1, or a negative `position`.
- A blank name or title-block text.
- A text where a tuple of names belongs, as in `terminals="AB"`.
- A handle of another `fr.design` in `parent=` or `mounted_on=`.
- A part that is no terminal on a strip.
- `d.unused` on a nested unit's point that is no interface point of it.

Two faults are findings at build. A date that names no calendar day is `REVISION_DATE_FORMAT`.
A history entry higher than the current revision and after it by date, then number, is `REVISION_AFTER_CURRENT`.

## Related

- [Wiring a design](series.md): the calls that join what this page places.
- [Cables](cables.md): a cable in a series and `fr.pair`.
- [Strips and bridges](strips.md): terminal strips, runs and rails.
- [Supplies](supplies.md): DC and AC supplies.
- [Request a PLC channel](plc-channels.md): channels and the rack XML.
- [Write a unit](units.md): a released part of a design.
