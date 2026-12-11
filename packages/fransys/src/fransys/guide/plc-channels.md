# Request a PLC channel

> Offline copy. Read the official docs for your version at https://olejbondahl.github.io/fransys/X.Y.Z/ (X.Y.Z is `fransys.__version__`), or https://olejbondahl.github.io/fransys/X.Y.Z/llms.txt. Use this copy only offline.

A design asks for a PLC signal on a function, and a series binds it to a channel. This page
covers the request, the Wago rack XML and the channel numbers.

Needs: devices and supplies ([Authoring a design](authoring.md)) and series ([Wiring a design](series.md)).

## Request a PLC channel

`K1.coil.plc(fr.DO, "Pump run")` asks for a digital output named for the signal, and
`.scale("%", raw=(4, 20), eng=("0", "266"))` scales an analogue one. The range reaches the Wago rack XML only.
A bad range is an ERROR: `SCALING_RANGE_INVALID` or `SCALING_NOT_ANALOGUE`. A float in `eng` raises, and so does a blank unit (`unit=None` writes none).
A spare analogue channel takes the same call on its handle: `ai.ai_3.plc(name="unused").scale("%", raw=(0, 32767), eng=("0", "100"))`.
Two devices of one controller with one CDP name are an ERROR, `PLC_SIGNAL_NAME_TWICE`, CDP keeps letters, digits and underscores, so "Door" and "Door!" are one name. A channel with no signal name is written as its pin label (`DI3`). Two channels of one module under one name are refused too: a repeated label, or a label equal to a signal name. Rename one with `.plc(signal, name)`.
A series that ends or starts
at a PLC module binds the request to a channel (see How channels are numbered, below). A request no series wires keeps the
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

## How channels are numbered

A PLC module passed whole to `fr.series` takes its lowest-numbered free channel, as a strip takes
its next free terminal.

| rule | what happens |
|---|---|
| Order | A call takes the lowest free channel when it runs. Calls take channels in the order they run. |
| Direction | A module that ends a path gives an input. A module that starts a path gives an output. A module in the middle of a path raises. |
| Kind | The request on a function of the path, `s1.make.plc(fr.DI, name)`, names the kind. With no request, the module's only kind for that direction. Two kinds and no request raises, naming both kinds and the request that settles it. |
| Fixed | `a1.di_7` is a fixed channel, for one that an existing PLC program or IO list fixes. A fixed channel is taken, and the lowest-free rule skips it. |

Sixteen sensors from a table in IO-list order get channels 1 to 16:

```python title="design.py"
import fransys as fr
from fransys.colours import BU

d = fr.design("demo_parts")
psu = d.device("G1", "DEMO-PSU-24")
feed = d.terminal_strip("X1", "DEMO-TB-2.5").run("24V", bridged=True)
fr.series(psu.output["+"], feed, wire=(BU, 0.75))
d.dc_supply("24VDC", plus=feed[1], minus=psu.output["-"], voltage=24)
a1 = d.device("A1", "DEMO-PLC-DI-16")
io_list = [f"Sensor {n}" for n in range(1, 17)]  # the IO list, in channel order
for number, name in enumerate(io_list, start=1):
    sensor = d.device(f"S{number}", "DEMO-PB-NC")
    sensor.sw.plc(fr.DI, name)
    fr.series(feed, sensor.sw, a1, wire=(BU, 0.75))  # S1 takes -A1:1, S2 takes -A1:2, ...
```

To reproduce an existing channel map, write the paths in channel order. Use the fixed form for a
channel that call order cannot reach, such as one after a gap. A program that reads channel 5 after
channel 1 needs `a1.di_5` for the second path. The paths after it continue from channel 2.

```python title="design.py"
d = fr.design("demo_parts")
psu = d.device("G1", "DEMO-PSU-24")
feed = d.terminal_strip("X1", "DEMO-TB-2.5").run("24V", bridged=True)
fr.series(psu.output["+"], feed, wire=(BU, 0.75))
d.dc_supply("24VDC", plus=feed[1], minus=psu.output["-"], voltage=24)
a1 = d.device("A1", "DEMO-PLC-DI-16")
start, reset, stop = (d.device(tag, "DEMO-PB-NC") for tag in ("S1", "S2", "S3"))
fr.series(feed, start.sw, a1, wire=(BU, 0.75))      # channel 1
fr.series(feed, reset.sw, a1.di_5, wire=(BU, 0.75))  # fixed: channel 5, after a gap
fr.series(feed, stop.sw, a1, wire=(BU, 0.75))       # channel 2: the lowest free one
```

## Related

- [Wiring a design](series.md): the series that binds a request to a channel.
- [Authoring a design](authoring.md): devices, strips and supplies.
