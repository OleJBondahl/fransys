# Request a PLC channel

> Offline copy. Read the official docs for your version at https://fransys.bondahl.no/X.Y.Z/ (X.Y.Z is `fransys.__version__`), or https://fransys.bondahl.no/X.Y.Z/llms.txt. Use this copy only offline.

A design asks for a PLC signal on a function, and a series binds it to a channel. This page
covers the request, the Wago rack XML and the channel numbers.

Needs: devices and supplies ([Authoring a design](authoring.md)) and series ([Wiring a design](series.md)).

## Request a PLC channel

`K1.coil.plc(fr.DO, "Pump run")` asks for a digital output named for the signal, and
`.scale(fr.elecdef.Unit.PCT, raw=(4, 20), eng=("0", "266"))` scales an analogue one. The range reaches the Wago rack XML only.
A scale on anything but an analogue channel is an ERROR: `SCALING_NOT_ANALOGUE`. A reversed range is written as written; a raw range with two equal values stops the WAGO export. The unit is a member of `fr.elecdef.Unit` and is written as its symbol (`Unit.DEG_C` as `degC`). A string raises (`unit=None` writes no unit).
A spare analogue channel takes the same call on its handle: `ai.ai_3.plc(name="unused").scale(fr.elecdef.Unit.PCT, raw=(0, 32767), eng=("0", "100"))`.
Two devices of one controller with one CDP name are an ERROR, `PLC_SIGNAL_NAME_TWICE`, CDP keeps letters, digits and underscores, so "Door" and "Door!" are one name. A channel with no signal name is written as its pin label (`DI3`). Two channels of one module under one name are refused too: a repeated label, or a label equal to a signal name. Rename one with `.plc(signal, name)`.
A series that ends or starts
at a PLC channel pin binds the request to that channel (see How channels are numbered, below). A request no series wires keeps the
build's own allocation.
`d.rack("U1")` adds the part-less rack the modules sit under with `parent=`; a `d.harness` rack stops with `HARNESS_HOLDS_PLC_MODULE`.

## The Wago rack XML follows the CDP reference

The `<Modules>` of the Wago rack XML is written as CDP's own reference file reads; no setting changes it.
- A module is named `<order>_<channels><kind>_<letter>`, with the kind DI, AI, DO or AO, or the bare order number when its channels mix kinds.
- A channel is named by its bare signal name from `.plc(signal, name)`. A channel with no name is `<kind><Nr>` (DO0, DI14), or the name set on its handle: `ai.ai_3.plc(name="unused")`.
- An analogue channel has no `Nr`. A mixed module lists outputs first and `Nr` restarts at 0 for each direction.
- `.plc(..., routing="Controller.Section.Tank")` writes the channel's `Routing`, `routing=""` writes it empty, and none writes none.
- `.plc(configured=False)` on a module's channel handle leaves that channel out; the others keep their `Nr`.
- A relay output reads "Digital output channel".
- When the channels of a module mix kinds, the first module of its part number is the bare order number and each later one is `<order>_<letter>`.
- The module's `Description` is the part's catalogue wording, else its description.
- A `.scale` is a fact of the installation, set on the channel and never on a part. The XML writes its unit and scaling points; the PLC list carries no range. A channel takes one `.scale`.

## How channels are numbered

Every PLC channel is a fixed pin: `a1.di_7` is the seventh digital input of module `A1`, as an
existing PLC program or IO list fixes it. A PLC module passed whole to `fr.series` is refused with
`PLC_CHANNEL_NOT_FIXED`, which names the call and the lowest free pin to write:
`A1 at design.py:12 is picked by series order; write the pin: A1.di_1`.

| rule | what happens |
|---|---|
| Fixed | `a1.di_7` is the channel. A fixed channel is taken; a path to the whole module is refused, and the refusal names the lowest free pin. |
| Direction | A pin that ends a path is an input. A pin that starts a path is an output. A module in the middle of a path raises. |
| Kind | The request on a function of the path, `s1.make.plc(fr.DI, name)`, names the kind the refusal looks for. With no request, the module's only kind for that direction. Two kinds and no request raises, naming both kinds and the request that settles it. |

Sixteen sensors from a table in IO-list order sit on channels 1 to 16:

```python title="design.py"
import fransys as fr
from fransys.colours import BU

d = fr.design("demo_parts")
psu = d.device("G1", "DEMO-PSU-24")
feed = d.terminal_strip("X1", "DEMO-TB-2.5").run("24V", bridged=True)
fr.series(getattr(psu.output, "+"), feed, wire=(BU, 0.75))
d.dc_supply("24VDC", plus=feed[1], minus=getattr(psu.output, "-"), voltage=24)
a1 = d.device("A1", "DEMO-PLC-DI-16")
io_list = [f"Sensor {n}" for n in range(1, 17)]  # the IO list, in channel order
for number, name in enumerate(io_list, start=1):
    sensor = d.device(f"S{number}", "DEMO-PB-NC")
    sensor.sw.plc(fr.DI, name)
    fr.series(feed, sensor.sw, getattr(a1, f"di_{number}"), wire=(BU, 0.75))  # S1 sits on -A1:1, S2 on -A1:2, ...
```

Write a channel that follows a gap as its own pin. A program that reads channel 5 after channel 1
puts `a1.di_5` on the second path.

```python title="design.py"
d = fr.design("demo_parts")
psu = d.device("G1", "DEMO-PSU-24")
feed = d.terminal_strip("X1", "DEMO-TB-2.5").run("24V", bridged=True)
fr.series(getattr(psu.output, "+"), feed, wire=(BU, 0.75))
d.dc_supply("24VDC", plus=feed[1], minus=getattr(psu.output, "-"), voltage=24)
a1 = d.device("A1", "DEMO-PLC-DI-16")
start, reset, stop = (d.device(tag, "DEMO-PB-NC") for tag in ("S1", "S2", "S3"))
fr.series(feed, start.sw, a1.di_1, wire=(BU, 0.75))  # channel 1
fr.series(feed, reset.sw, a1.di_5, wire=(BU, 0.75))  # channel 5, after a gap
fr.series(feed, stop.sw, a1.di_2, wire=(BU, 0.75))   # channel 2
```

## How a request is bound

A request wired to a channel binds by the wiring, before any queue. The candidates are the free channels on its net
whose own net holds no other request, else every free channel on its net. Of these it keeps those of the asked signal
(none: all stay, and `PLC_BINDING_SIGNAL_MISMATCH` fires), then those one conductor away, where terminals, links and
mates do not count. More than one left is `PLC_REQUEST_AMBIGUOUS`, and the request binds nothing. Two requests of the
channel's signal that pick one channel get one `PLC_CHANNEL_CONTESTED` and neither binds.

A request wired to no channel looks for the nearest unit that declares its signal: its own unit, then each parent,
the top level last. It takes that unit's first free channel, in rack, module and channel-number order.
Units beside it are never used.
With none free there, it is `PLC_REQUEST_UNSERVABLE`; a request wired out through the boundary of a standalone unit
gets no finding. A channel with its own settings (a name, routing, a scale or `configured=False`) is in no queue,
and a request wired to one is `PLC_CHANNEL_HAS_SETTINGS`.

## The wrong way an agent writes it

An agent asks for an output channel on a controller that has only input modules.

```text title="wrong: an output request with no output module"
a1 = d.device("A1", "DEMO-PLC-DI-16")
k1.coil.plc(fr.DO, "Lamp")
```

The build reports `PLC_REQUEST_UNSERVABLE` (ERROR): no free channel of that signal type is on the unit. Add a module with a free output channel.

## Related

- [Wiring a design](series.md): the series that binds a request to a channel.
- [Authoring a design](authoring.md): devices, strips and supplies.
