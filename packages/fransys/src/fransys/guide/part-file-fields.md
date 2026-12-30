# Describe a part in a part file

> Offline copy. Read the official docs for your version at https://fransys.bondahl.no/X.Y.Z/ (X.Y.Z is `fransys.__version__`), or https://fransys.bondahl.no/X.Y.Z/llms.txt. Use this copy only offline.

A part file states what a part is, one field at a time. Each section here is one field or
one case, and the last lists what a part file cannot state.

Needs: a part library ([Use a part library](parts.md)) and [Function names](part-names.md).

The examples on this page start from one design.

```python title="design.py"
import fransys as fr

d = fr.design("demo_parts")
```

## A terminal with two clamping units a side

A terminal port may state `clamping_units = 2`: the clamping units on that side of one terminal, as on a four-conductor terminal. Each port states its own side, for example `{ name = "internal", role = "internal", clamping_units = 2 }`. Unstated is one, and a value below 1 is refused with `FIELD_TYPE`. A bridged run fills the units before it takes the next terminal (see [Strips and bridges](strips.md#bridges)).

## A module's catalogue wording

A PLC module part may state `catalogue_description = "2-channel analog input; For Pt100/RTD resistance sensors"` in `[part]`: the maker's catalogue text, apart from `description`, which stays BOM text. The Wago rack XML writes it as the module's `Description`; a part without it writes `description`.

## A part's value

A part may state `value = "10k"` in `[part]` (text, default empty): a resistor's resistance or a capacitor's capacitance. A symbol of that part prints it as the second line of its tag, under the designation (`-R1` over `10k`). A number is refused with `FIELD_TYPE`; write it in quotes.

## A part with no MPN

A part may leave out `mpn` and `manufacturer` in `[part]`: give both or neither, never one. An empty string is refused; omit the key. The part is then found by its library and file name: `d.device("X1", ("<library name>", "<file name without .toml>"))`, or by the generated class, which carries `key` in place of `mpn`. Its class name is the file name. The BOM and every list print an empty MPN cell.

## A supplier's own part number

A part may carry one `[[supply]]` table per supplier it is sold by: `supplier` and `supplier_part_number` are required, `note` is optional text. A supplier appears once in a part: a second table of the same `supplier` is the lint error `SUPPLY_DUPLICATE`. The BOM prints the number when a project names the supplier and lists the column (see [Settings](settings.md)).

```toml title="part.toml"
[[supply]]
supplier = "Demo Supply"
supplier_part_number = "DS-0001"
note = "Stocked"
```

## A contact a person or a machine operates

A push button, an emergency stop, a selector or a limit switch states what operates its
contacts in `[part]`: `operated_by = "push"`, `"mushroom"`, `"turn"` or `"position"`. Its
contacts are `switch` functions, and the drawing picks the symbol from the operator and the
rest state: a push button closed at rest draws `push-button-break`. A part that wants one
actuator over several contacts states one `switch` function per contact. Name a make contact's function `make` and a break contact's `brk`; the device reads it as `s1.make` and `s1.brk`.

A complete device, such as a limit switch, states it on itself. A head sold apart from its
contact blocks states it and has no function. Each block holds one `switch` and joins the head
with `parent=`:

```python title="design.py"
s1 = d.device("S1", "DEMO-HEAD-ESTOP")
first = d.device(None, "DEMO-BLOCK-1NC", name="nc-1", parent=s1)
second = d.device(None, "DEMO-BLOCK-1NC-21", name="nc-2", parent=s1)
```

Both blocks print `-S1`, and each draws the emergency-stop symbol.

## A valve with two end switches on one common

A part whose one common closes to either of two throws states one `contact_changeover` function with a `common` port and two `make` ports, and a `switched` link from the common to each throw. The drawing picks `two-make-contact`: two make contacts with their upper ends joined at a dot. The first throw in marking order (`B2`) draws on the left, the second (`B3`) on the right.

```toml title="part.toml"
[[function]]
name = "sw"
kind = "contact_changeover"
ports = [
    { name = "B1", role = "common" },
    { name = "B2", role = "make" },
    { name = "B3", role = "make" },
]
links = [{ a = "B1", b = "B2", kind = "switched" }, { a = "B1", b = "B3", kind = "switched" }]
```

A throw with a `break` role beside the common draws the change-over symbol instead.

## Two functions of one part joined by a conductor

Two functions of one part can share a conductor, such as a two-pole connector and its terminal strip in one housing. The part states the join once as a top-level `links`, before the first table. Each end is `<function>.<port>`, so a function name holds no ".". The kind is `conductive` only. A `switched` path is a contact inside one function, so it stays in that function's `links`.

```toml title="part.toml"
links = [{ a = "one.2", b = "two.3", kind = "conductive" }]
```

The two ports then sit on one net. Each port name is unique across the part, as for any port.

## A transformer drawn as a box

A transformer part states `symbol = "transformer-box"` on its primary and its secondary function. Each function names only its own pins with `symbol_port`: `p1` and `p2` for the primary, `s1` and `s2` for the secondary. The item then draws as one box with a two-winding sign, the primary pins above and the secondary pins below. A part without `symbol` draws as before.

## A fire or gas device drawn with its own symbol

A part picks a library symbol with `symbol = "<slug>"` on its function and binds each of that function's ports to a symbol port with `symbol_port`. Every port of a function drawn with a symbol must bind to a symbol port, or the build gives `SYMBOL_TERMINAL_MISSING`. The symbol prints no extra pins, so a pin the symbol has no port for goes in a function of its own, drawn without the symbol. Never bind two ports to one symbol port.

`detector-loop-point` and `call-point-manual` have the same four ports. The loop comes in on top and goes on below.

| Port | Where | Meaning |
|---|---|---|
| `in_plus` | top left | loop in, positive |
| `in_minus` | top right | loop in, negative |
| `out_plus` | bottom left | loop out, positive |
| `out_minus` | bottom right | loop out, negative |

`detector-loop-point-2out` is the detector with two loops out. Its in pair is on top, as above.

| Port | Where | Meaning |
|---|---|---|
| `in_plus` | top left | loop in, positive |
| `in_minus` | top right | loop in, negative |
| `out1_plus`, `out1_minus` | bottom, left pair | first loop out |
| `out2_plus`, `out2_minus` | bottom, right pair | second loop out |

`transmitter-3-wire` stands in a supply column: the supply above, 0 V below it.

| Port | Where | Meaning |
|---|---|---|
| `supply_plus` | top | supply, positive |
| `zero_volt` | bottom left | supply and signal reference, 0 V |
| `signal` | bottom right | signal output |

The examples build each part into a cabinet and check that no port is left without its symbol port. They share one helper.

```python title="design.py"
from pathlib import Path


def built(design, cabinet):
    Path("cover.md").write_text("# Cabinet\n", encoding="utf-8")
    sheets = fr.document("cabinet", cabinet, pages=(fr.PageKind.COVER, fr.PageKind.SCHEMATIC), cover=Path("cover.md"))
    result = fr.build(design, sheets)
    assert not [f for f in result.findings if f.severity is fr.Severity.ERROR], fr.report(result)
    return result
```

A detector with one loop in and two out binds its six pins to the six ports of `detector-loop-point-2out`.

```toml title="part.toml"
[[function]]
name = "loop"
kind = "sensor"
symbol = "detector-loop-point-2out"
ports = [
    { name = "1", role = "generic", symbol_port = "in_plus" },
    { name = "2", role = "generic", symbol_port = "in_minus" },
    { name = "3", role = "generic", symbol_port = "out1_plus" },
    { name = "4", role = "generic", symbol_port = "out1_minus" },
    { name = "5", role = "generic", symbol_port = "out2_plus" },
    { name = "6", role = "generic", symbol_port = "out2_minus" },
]
```

```python title="design.py"
d = fr.design("demo_parts", location="C1")
cabinet = d.location("C1", "Cabinet")
x1 = d.terminal_strip("X1", "DEMO-TB-2.5", 2)
x2 = d.terminal_strip("X2", "DEMO-TB-2.5", 4)
b1 = d.device("B1", "DEMO-DET-LOOP-2OUT")
fr.series(x1[1].inner, b1.loop[1], wire=("BK", 0.75))
fr.series(x1[2].inner, b1.loop[2], wire=("BK", 0.75))
for row, pin in enumerate(range(3, 7), 1):
    fr.series(b1.loop[pin], x2[row].inner, wire=("BK", 0.75))
built(d, cabinet)
```

A transmitter with two +24 V terminals binds one to `supply_plus`. The second is a function of its own, drawn without the symbol. A top-level `links` joins the two on one conductor.

```toml title="part.toml"
links = [{ a = "power.1", b = "feed.2", kind = "conductive" }]

[[function]]
name = "power"
kind = "sensor"
symbol = "transmitter-3-wire"
ports = [
    { name = "1", role = "generic", symbol_port = "supply_plus" },
    { name = "3", role = "generic", symbol_port = "zero_volt" },
    { name = "4", role = "generic", symbol_port = "signal" },
]

[[function]]
name = "feed"
kind = "load"
ports = [{ name = "2", role = "generic" }]
```

```python title="design.py"
d = fr.design("demo_parts", location="C1")
cabinet = d.location("C1", "Cabinet")
x1 = d.terminal_strip("X1", "DEMO-TB-2.5", 4)
b2 = d.device("B2", "DEMO-TX-3W-2V")
for row, port in enumerate((b2.power[1], b2.power[3], b2.power[4], b2.feed[2]), 1):
    fr.series(x1[row].inner, port, wire=("BK", 0.75))
built(d, cabinet)
```

A part whose pins sit in two functions states the same `symbol` on both. Each function binds only its own pins, as the transformer does, and the two draw as one box.

```python title="design.py"
d = fr.design("demo_parts", location="C1")
cabinet = d.location("C1", "Cabinet")
x1 = d.terminal_strip("X1", "DEMO-TB-2.5", 2)
x2 = d.terminal_strip("X2", "DEMO-TB-2.5", 2)
t1 = d.device("T1", "DEMO-TRAFO-BOX")
fr.series(x1[1].inner, getattr(t1.primary, "1U"), wire=("BK", 0.75))
fr.series(x1[2].inner, getattr(t1.primary, "1V"), wire=("BK", 0.75))
fr.series(getattr(t1.secondary, "2U"), x2[1].inner, wire=("BK", 0.75))
fr.series(getattr(t1.secondary, "2V"), x2[2].inner, wire=("BK", 0.75))
built(d, cabinet)
```

## A device's signal input or output

A device that is no PLC module can still have a control input or a status output: a supply's remote-on pin, a drive's ready output. Give its function `kind = "signal"` and a `[function.signal]` table naming the `signal` (`"di"`, `"do"`, ...) and, for an output, its `output` kind (`"transistor"`, `"relay"` or `"triac"`). It draws as a generic box pin and is never a PLC channel: the PLC list and `plc` requests do not see it.

```toml title="part.toml"
[[function]]
name = "remote"
kind = "signal"
ports = [{ name = "REM", role = "generic" }]

[function.signal]
signal = "di"
```

## Ratings from a datasheet

A part's rating fields are read straight off its datasheet. But a battery or cell datasheet
often states its rating as a C-rate against the part's capacity rather than as a current: 1C
on 310 Ah is 310 A. Do that multiplication yourself before writing the part file. A
`[function.operating]` table's `max_current` is a current figure in amps, never a C-rate.
Fransys stores whatever number you give it and does not compute this conversion.

A protective device's datasheet gives its breaking capacity as points: the voltage, the current it breaks there
and, for DC, the circuit's time constant. A part states them as the `breaking_capacity` list of a function's `[function.block]`.
Each figure has `max` and the conditions it holds `at`, such as `["DC", "1000 V", "15 ms"]`. A figure with only `min` gives the
lowest current a partial-range fuse breaks. A breaker (`type = "mcb"` or `"motor_breaker"`) states `icn`, `icu` and `ics`, each one
figure, instead of the list. A source's datasheet gives its fault current and time constant in `[function.operating]`.

A contact figure may state its use category in `at`, such as `["AC", "AC-15"]` (an elecdef `Utilisation`). A rating check reads the figure that states no category; a request for a category reads only that category's figure.

```toml title="part.toml"
# a DC fuse function
[function.rating]
voltage = [{ nom = "1000 V", at = ["DC"] }]
current = [{ nom = "125 A", at = ["DC"] }]

[function.block]
type = "fuse"
breaking_capacity = [{ max = "15000 A", at = ["DC", "1000 V", "15 ms"] }]

# a battery function
[function.operating]
voltage = [{ nom = "51.2 V", at = ["DC"] }]
fault_current = [{ max = "6000 A", at = ["DC"] }]
fault_time_constant = "2 ms"
```

A replaceable part, such as a fuse link in its holder, is its own part file. It states a top-level
`[rating]` and has no `[[function]]`. The holder keeps the pads and the footprint.

```toml title="part.toml"
[part]
mpn = "DEMO-FUSE-LINK-4A-T"
manufacturer = "Demo"
description = "Replaceable fuse link for a PCB holder, 4 A time-lag, 1000 V DC"
category = "protection"
class_code = "F"

[rating]
voltage = [{ nom = "1000 V", at = ["DC"] }]
current = [{ nom = "4 A", at = ["DC"] }]
```

Put the link in its holder with `parent=`, as `authoring.md`
shows. A link states a breaking minimum only in a part-level `[block]`: it takes none from its holder, and bounds no current.

## An accessory in its holder

A part with no function and no footprint, put in another device with `parent=`, is an accessory. A fuse link in its PCB
holder is one: the link prints `F1` and has no number or row. An authored tag makes it an ordinary item.
`parent=` also takes a terminal strip, for a bridge bar on a bridged run.

An untagged device with `parent=` and `unused=True` is an accessory whatever its part holds, a function or a footprint.
It prints its holder's designation and has no row or netlist line, and draws nothing. One BOM line counts the part's tagged and accessory uses.
An accessory takes no connection: `fr.earth` on its pins is refused with `UNUSED_POINT_WIRED`. To earth a frame, declare it without `unused=True`, so it is a device with its own designation, and earth its pins.

```python title="design.py"
import fransys as fr

d = fr.design("demo_parts")
f1 = d.device("F1", "DEMO-FUSE-HOLDER-PCB")
link = d.device(None, "DEMO-FUSE-LINK-4A-T", name="link", parent=f1)
x1 = d.terminal_strip("X1", "DEMO-TB-2.5")
x1.run("L", 3, bridged=True)
bar = d.device(None, "DEMO-BRIDGE-BAR-3P", name="bar", parent=x1)
result = fr.build(d)
assert fr.tag(result, link) == "-F1"
assert fr.tag(result, bar) == "-X1"
```

The BOM prints one line per part: count is its installed items, designations are the holders'. F1 is shown; with F2 alike, four bars give one line for the bar part, count 4, F1 F2; a name is unique, and the bars draw nothing.

```python title="design.py"
import fransys as fr

d = fr.design("demo_parts")
f1 = d.device("F1", "DEMO-FUSE-HOLDER-PCB")
d.device(None, "DEMO-BRIDGE-BAR-3P", name="f1_bar_a", parent=f1)
d.device(None, "DEMO-BRIDGE-BAR-3P", name="f1_bar_b", parent=f1)
```

## A cable part whose cross-section is not known

A `[cable_product]` table states `cross_section_mm2` as a quoted number, `"1.5"`. A fitted cable with no known cross-section in any source states the literal `"unknown"`: `cross_section_mm2 = "unknown"`. The cable list prints the word `unknown` (a `[words]` entry) in the cross_section cell,. Add the number from the datasheet when it is known. A missing `cross_section_mm2` key stays `FIELD_MISSING`.

## A PE terminal part states that it is one

A protective earth terminal part says so on its `terminal` function, `potential = "PE"`. Both ports then read as protective earth pins, and a core that is not GNYE on them is refused. Keep `role = "internal"` and `role = "external"` on the ports: `role = "pe"` on a terminal port is the lint error `PE_ROLE_ON_TERMINAL`.

```toml title="part.toml"
[[function]]
name = "terminal"
kind = "terminal"
potential = "PE"
ports = [
    { name = "internal", role = "internal", symbol_port = "n" },
    { name = "external", role = "external", symbol_port = "s" },
]
```

## The marking printed for a port

A `[[function.port]]` has a `name` and may state a `marking`. The marking is the text printed for the port; from 0.22.5 it prints on the drawing and in every list. A port without `marking` prints its `name`, here `port_4_1`. A short label on the as-built part is a `marking`; set it on every port that has one.

```toml title="part.toml"
[[function.port]]
name = "port_4_1"
marking = "1"
```

This port prints `1`, not `port_4_1`. A role function (plc_channel, supply, load) prints the marking of its port and no connector designation. 

A port of a role function names the connector pin it sits at. The key reads like `joins`: a connector function of the same part, a dot, the pin.

```toml title="part.toml"
[[function.port]]
name = "A1"
connector = "j3.1"
```

This port prints as pin `1` of connector `j3`, for example `-U2-J3:1`. The pin is one of the connector's `poles`. One port names it. A header pin does not also `joins` the port. `TERMINAL_NOT_ON_CONNECTOR`, `CONNECTOR_TERMINAL_TAKEN` and `TERMINAL_CONNECTOR_AND_JOIN` (ERROR) refuse the rest. `connector` closes no net; `joins` does.

## One side of the box for every pin

A function drawn as a generic box splits its pins over the top and the bottom. A part pins every pin of a function to one side with `box_side`, whatever the pin count:

```toml title="part.toml"
[[function]]
name = "io"
kind = "load"
box_side = "top"
ports = [{ name = "p1", role = "generic" }, { name = "p2", role = "generic" }]
```

`box_side` is `top` or `bottom`. Any other value is an `ENUM_VALUE` error that names the function.

It decides before the power rule and the halves. A function without it keeps them.

## Not expressible in a part file

A part file has no key for three things. Author each on the design, or leave it out.

- Cross-function pass-through: a part cannot state a path that runs from one function to another.
- Standby current: a part cannot state the current it draws while idle.
- Heat capacity: a part cannot state how much heat it stores.

## Related

- [Use a part library](parts.md): loading and linting.
- [Function names](part-names.md): how to name a part's functions.
