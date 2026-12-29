# Wiring a design

> Offline copy. Read the official docs for your version at https://fransys.bondahl.no/X.Y.Z/ (X.Y.Z is `fransys.__version__`), or https://fransys.bondahl.no/X.Y.Z/llms.txt. Use this copy only offline.

This page teaches how to wire a design: `fr.series` along a current path, branches and changeovers and wire colours. Cables are on `cables.md`. Pole counts are on `poles.md` and earth on `earth.md`. It follows `authoring.md`, which holds the places, devices and strips these calls join.

Needs: devices, strips and supplies ([Authoring a design](authoring.md)).

## Wiring and cables

`fr.series` takes `wire=` in four shapes (Wire colours): a colour code and a cross-section in mm2,
a size, a table of rows, or a tuple of `(colour, mm2)`, one per pole.

### Wire along a current path

`fr.series(a, b, c, wire=(BU, 0.75))` wires elements end to end: each one's load side to the next
one's line side, one wire per pole. A supply rail, a run, a device function, a cable and a strip
are all elements. A function is a series element when its part names its line side; else the
series raises and names it (`no line/load pole pair`). A function with one port is not a series end: use `<function>.terminals`. A part-less external device may end a series: its pins meet the poles in
declared order; anywhere else it raises.

`fr.series(a, b, wire=(BU, 0.5), node="SDA")` also names the net the wired pins belong to. Every series in one scope that names "SDA" adds its pins to the one net `SDA`. A name is one net inside one scope. Two boards (two units) that each name "SDA" have two nets. A harness cable between them joins them physically through its cores, so name the net on both boards.

### Branch inside a series

`fr.parallel(a, b)` is an element of a series: each member sits between the previous load and the next
line. The connection table prints the loop an electrician builds: the feed to the first member, then member to
member. Members at one location are kept together, starting where the wire comes from. Inside a location they follow their designations, not the order you list them. A cable beside the group lands on the first member of that order, its protective core on the first that has a PE port. No pin takes more than two wires.

A branch across several elements is a second series, from the split to the join. Below, the second
series wires S1:NC to K3, K3 to K4 and K4 to the coil K2:A1 in WH 0.5.

```python title="design.py"
# easy: a branch across several elements
import fransys as fr
from fransys.colours import BU, WH

d = fr.design("demo_parts")
psu = d.device("G1", "DEMO-PSU-24")
dc = d.dc_supply("24VDC", psu.output)
s1 = d.device("S1", "DEMO-CTR-BLOCK-1NO1NC")
s2 = d.device("S2", "DEMO-CTR-BLOCK-1NO1NC")
k2 = d.device("K2", "DEMO-CTR-3P-24")
k3 = d.device("K3", "DEMO-CTR-3P-24")
k4 = d.device("K4", "DEMO-CTR-3P-24")
fr.series(dc.plus, s1.brk, s2.make, k2.coil, dc.minus, wire=(BU, 0.75))
fr.series(s1.brk, k3.aux, k4.aux, k2.coil, wire=(WH, 0.5))
```

```python title="design.py"
# efficient: a branch across several elements
import fransys as fr
from fransys.colours import BU, WH

d = fr.design("demo_parts")
psu = d.device("G1", "DEMO-PSU-24")
dc = d.dc_supply("24VDC", psu.output)
s1, s2 = (d.device(tag, "DEMO-CTR-BLOCK-1NO1NC") for tag in ("S1", "S2"))
k2, k3, k4 = (d.device(tag, "DEMO-CTR-3P-24") for tag in ("K2", "K3", "K4"))
fr.series(dc.plus, s1.brk, s2.make, k2.coil, dc.minus, wire=(BU, 0.75))
fr.series(s1.brk, *(k.aux for k in (k3, k4)), k2.coil, wire=(WH, 0.5))
```

### A changeover in a series

`k1.co_1.make` and `k1.co_1.brk` are the two throws of a changeover, each a series element: line at the
common, load at the throw. The first series that reaches the common wires it once, for both series.
Passing the whole changeover raises: a changeover is two throws, so use `K1.co_1.make` or `K1.co_1.brk`.
Between two fixed terminals a throw is entered and the common leaves: `fr.series(x6[2], k1.co_1.make, x7[2])`.
After a supply the common is wired to the supply's poles.

```python title="design.py"
import fransys as fr

d = fr.design("demo_parts")
dc = d.dc_supply("24VDC", d.device("G1", "DEMO-PSU-24"))
k1 = d.device("K1", "DEMO-RLY-2CO-24")
k2 = d.device("K2", "DEMO-CTR-3P-24")
k3 = d.device("K3", "DEMO-RLY-2CO-24")
fr.series(dc.plus, k1.co_1.make, k2.coil, dc.minus, wire=0.75)
fr.series(k1.co_1.brk, k3.coil, dc.minus, wire=0.75)
```

A selector part has its throws on the line side. The series enters it at its throws and draws it
turned.

### A bridged run in a series

The pair below feeds a coil from a supply through a bridged run.

```python title="design.py"
# easy: terminal strip and series
import fransys as fr
from fransys.colours import BU

d = fr.design("demo_parts")
psu = d.device("G1", "DEMO-PSU-24")
dc = d.dc_supply("24VDC", psu.output)
x1 = d.terminal_strip("X1", "DEMO-TB-2.5")
feed = x1.run("coil supply", 3, bridged=True)
k1 = d.device("K1", "DEMO-CTR-3P-24")
k2 = d.device("K2", "DEMO-CTR-3P-24")
fr.series(dc.plus, feed, k1.coil, dc.minus, wire=(BU, 0.75))
fr.series(dc.plus, feed, k2.coil, dc.minus, wire=(BU, 0.75))
```

```python title="design.py"
# efficient: terminal strip and series
import fransys as fr
from fransys.colours import BU

d = fr.design("demo_parts")
psu = d.device("G1", "DEMO-PSU-24")
dc = d.dc_supply("24VDC", psu.output)
x1 = d.terminal_strip("X1", "DEMO-TB-2.5")
feed = x1.run("coil supply", 3, bridged=True)


def feed_coil(tag: str) -> None:
    coil = d.device(tag, "DEMO-CTR-3P-24").coil
    fr.series(dc.plus, feed, coil, dc.minus, wire=(BU, 0.75))


for tag in ("K1", "K2"):
    feed_coil(tag)
```

### A busbar

`wire=fr.BUSBAR` joins each pair as a bolted path, a rack's internal bridge or a fuse holder's bar.
It is a conductor that closes the net and has no wire-list row, colour or size.
It takes the same elements as any series, so a contactor branch and a fuse can be one series. The same pin twice raises.

```python title="design.py"
import fransys as fr

d = fr.design("demo_parts")
x1 = d.terminal_strip("X1", "DEMO-TB-2.5", 4)
fr.series(x1[1], x1[2], wire=fr.BUSBAR)
```

## Wire colours

A colour is an IEC 60757 code imported from `fransys.colours`: `BK`, `BN`, `RD`, `OG`, `YE`, `GN`,
`BU`, `VT`, `GY`, `WH`, `PK`, `GD`, `SR`, `TQ`, and the two-colour `GNYE`. Write `wire=(BU, 0.75)` for
a blue 0.75 mm2 wire. After `import fransys as fr`, `fr.colours.<NAME>` works too.

### Colour by what a wire carries

A design has nine wire rows: `fr.DC_SUPPLY`, `fr.DC_GROUND`, `fr.DC_CONTROL`, `fr.DC_SIGNAL`, `fr.AC_L1`, `fr.AC_L2`,
`fr.AC_L3`, `fr.AC_N` and `fr.AC_CONTROL`. A row's value is a colour, or a colour and a size.
`fr.series` picks each wire's row from what it carries.

`fr.design(library, wiring={row: value})` sets rows for the design. A unit never inherits its parent's rows:
it draws the IEC 60204-1 default: AC phases `BK`, `AC_N` `BU`, `AC_CONTROL` `RD`, every DC row `BU`, no sizes.

`fr.series(..., wire=)` takes four shapes:

- a size, `wire=0.75`: every wire takes its row's colour at that size.
- a table, `wire={fr.DC_CONTROL: (WH, 0.75)}`: replaces only those rows for this series.
- a spec, `wire=(BU, 0.75)`: every wire gets that colour and size, and the rows are ignored.
- a link, `wire=fr.BUSBAR`: no wire is made (see A busbar).

A wire whose row has no size and no size on the series is `WIRE_ROW_UNRESOLVED`. A size alone, `wire=0.75`, leaves the colour to the row and gives the same error when no row resolves; write `wire=(BU, 0.75)`. A net has a row when the wire ends on a rail of its own unit, on a pin that states `source_row`, or on a PLC channel. A wire that ends only on strips, devices or the other unit's pins has none, so give it `wire=(colour, size)`. A rail never crosses a unit boundary.

A series that starts on one rail (`dc.plus`, `ac.L1`) is a control path. A wire at the rail's
potential takes the rail's row. A fuse or a contact ends that potential: the wires after it take
`DC_CONTROL` or `AC_CONTROL`. A series that starts on a whole supply (`dc`, `ac`) is a power path:
each pole keeps its conductor's row through every element. On a supply with `n=`, the first
element with poles decides: as many as the phases leaves N unwired, one more takes N. A series that
starts on no rail takes the rows the earlier series gave its net.

A wire with no row when written is resolved at build end (`detail.md`, "A wire with no row").

```python title="design.py"
import fransys as fr
from fransys.colours import BK, RD, WH

d = fr.design("demo_parts", wiring={
    fr.DC_SUPPLY: RD, fr.DC_CONTROL: WH, fr.DC_GROUND: BK,
})
dc = d.dc_supply("24VDC", d.device("G1", "DEMO-PSU-24"))
s1 = d.device("S1", "DEMO-CTR-BLOCK-1NO1NC")
k1 = d.device("K1", "DEMO-CTR-3P-24")
fr.series(dc.plus, s1.make, k1.coil, dc.minus, wire=0.75)  # RD, WH, BK, each 0.75 mm2
```

## The wrong way an agent writes it

An agent passes a whole device, or a chain of loads with a supply at neither end. The first raises, the second builds with an ERROR finding.

```text title="wrong: a whole device in a series"
fr.series(dc.plus, k1, dc.minus, wire=(BU, 0.75))
```

The call raises: `K1: aux and coil both have poles, say which: K1.<function> in the series`. Write `k1.coil`.

```text title="wrong: a chain that starts and ends on loads"
fr.series(k1.coil, h1.lamp, wire=(BU, 0.75))
```

The call builds and draws the far ends of the chain open. A current path runs from a supply pole through the loads and back to the other pole: `fr.series(dc.plus, k1.coil, h1.lamp, dc.minus, wire=(BU, 0.75))`.

## Related

- [Authoring a design](authoring.md): places, devices and strips.
- [Cables](cables.md): a cable in a series and `fr.pair`.
- [Poles](poles.md): the width of a series, how poles pair and the refusals.
- [Earth](earth.md): `fr.earth`, PE terminals and GNYE cores.
- [Use the detail calls](detail.md): the cases no core call writes.
- [Connection calls](keywords-connections.md): the keywords of each call.
