# Use the detail calls

> Offline copy. Read the official docs for your version at https://fransys.bondahl.no/X.Y.Z/ (X.Y.Z is `fransys.__version__`), or https://fransys.bondahl.no/X.Y.Z/llms.txt. Use this copy only offline.

Each call here is for a case no core call writes. Try the core call first (`authoring.md`): a
series pairs poles and takes the next free terminal or core, and layout reads its structure.

Needs: the core calls ([Authoring a design](authoring.md), [Wiring a design](series.md)).

## When a detail call is right

| call | only for |
|---|---|
| `X1[3]`, `.inner`, `.outer` | a terminal whose number or side is fixed: a published pinout, or several wires on one terminal |
| `fr.pair(a, w1, b)` | a signal pair through a cable, pin for pin, with no line or load side; it is a verb, not a detail |
| `W1.core(BN, a, b)` | a core whose colour or number a termination plan fixes |

A real circuit that no core call and no row here can write is a gap in Fransys. Report it with its
smallest shape.

## Bare pins in a series

`fr.series(a, b, wire=(BU, 0.75))` draws one wire between two named pins. `wire=` takes a size, a table of rows,
a `(colour, size)`, or one `(colour, size)` per pole in a tuple. A size or a table takes the row of the net.
More than two pins draw a chain, one wire per neighbouring pair, and a pin stands anywhere in a series. A strip
or a run as a pin stands for its next free terminal. Use a bare-pin series only for a wire no core call can write: a pinout the plan fixes, a swap, or a bridge between two named pins. For a supply, a rail or a function with a line side, use the ordinary `fr.series`.

### A wire with no row

A bare number is always a size. A row's value in a table is a colour or a `(colour, size)`, never a
bare number. When `fr.series` cannot give a wire its row as written, the row is
read at build end from the rails its net carries. Only rails of the wire's own unit and the units
below it count. A rail never crosses a unit boundary from its container.

A net that holds a PLC channel's signal takes `DC_SIGNAL`. A pin whose part states `source_row`
(a drive's `U`, `V` and `W`) gives its row. A net with none of these is the error
`WIRE_ROW_UNRESOLVED`, which names the net and the wire; give `wire=(colour, size)` on that series.
A series of only cables, strips and loads needs no `wire=`.

```python title="design.py"
import fransys as fr
from fransys.colours import BU

d = fr.design("demo_parts")
x1 = d.terminal_strip("X1", "DEMO-TB-2.5", 4)
h1 = d.device("H1", "DEMO-LAMP-24")
h2 = d.device("H2", "DEMO-LAMP-24")
fr.series(x1[1], h1[1], wire=(BU, 0.75))
fr.series(x1[2], h1[2], h2[2], wire=(BU, 0.75))
```

### Equipment others supply

A part-less external strip offers only `.outer`. A field wire on it is a fixed terminal.

```python title="design.py"
import fransys as fr
from fransys.colours import BK

d = fr.design("demo_parts")
x8 = d.terminal_strip("X8", None, 4, external=True)
q8 = d.device("Q8", None, external=True, terminals=("L1", "L2", "L3", "N", "PE"))
d.ac_supply("S", 400, q8["L1"], q8["L2"], q8["L3"], n=q8["N"])
fr.series(x8[1].outer, d.device("M1", "DEMO-MOTOR-4KW")["U"], wire=(BK, 1.5))
```

### Fixed terminals

`X1[3]` takes terminal 3 and `.inner` or `.outer` names its side. A series enters a strip at the
right side by itself: a bare `x[i]` lands on the side facing the unit that holds the other end, and `x[i].outer` writes a field end. `.outer` and `.inner` decide which column of the terminal CSV a wire lands in. Name a side only when the plan fixes the field end; `fr.series(x1[3].outer, f1.element)` takes it too. Otherwise the series picks the side that faces another unit's pin or terminal; next to a device or function, it keeps the default side. A series may also start at a pin: `fr.series(k1.coil["A1"], a1.di_1)`.

```python title="design.py"
import fransys as fr
from fransys.colours import BU

d = fr.design("demo_parts")
x1 = d.terminal_strip("X1", "DEMO-TB-2.5", 3)
h1 = d.device("H1", "DEMO-LAMP-24")
with d.group("FEED", "Lamp feed"):
    fr.series(x1[1], h1[1], wire=(BU, 0.75))
fr.series(x1[2].outer, h1[2], wire=(BU, 0.75))
```

Two conductors on one terminal side are two series to the same side: `fr.series(x1[1].outer, h1[1])` and `fr.series(x1[1].outer, h2[1])` give one terminal whose outer cell prints both far ends. A bridged run takes a new terminal per connection and does not fill points; one terminal per point waits for the junction and harness work (0.24).

An inline splice is a one-terminal strip off any rail: one series to `s1[1].inner` and one from `s1[1].outer`.

```python title="design.py"
import fransys as fr
from fransys.colours import RD

d = fr.design("demo_parts")
psu = d.device("PSU1", "DEMO-PSU-24-PM")
h1 = d.device("H1", "DEMO-LAMP-24")
s1 = d.terminal_strip("X1", "DEMO-TB-2.5").run("S1", 1)
fr.series(psu.output["P"], s1[1].inner, wire=(RD, 1.5))
fr.series(s1[1].outer, h1[1], wire=(RD, 1.5))
fr.series(h1[2], psu.output["M"], wire=(RD, 1.5))
```

Both wires print in the connection table and the strip prints in the terminal list; the part is a terminal strip, class X (IEC 81346-2, as in `parts.md`). A splice line in the BOM waits for the junction and harness work.

### A device's connection to PE

Declare it with `fr.earth(m1.motor["PE"])`. The pin draws its earth symbol with no designation; the mechanical drawing or the electrician decides where the wire lands. Author a PE terminal strip only when one is really built.

### One wire to a PE terminal

A cable's green-yellow core is the core way (`earth.md`). A single wire is a detail. The wire draws to an unflagged terminal with no earth symbol on it; flag the strip (`rail=fr.PE`) to draw the rail symbols.

```python title="design.py"
import fransys as fr
from fransys.colours import GNYE

d = fr.design("demo_parts")
x1 = d.terminal_strip("X1", "DEMO-TB-2.5", pe="DEMO-TB-PE-2.5")
pe = x1.run("PE", 2, bridged=True)
m1 = d.device("M1", "DEMO-MOTOR-4KW")
fr.series(m1.motor["PE"], pe[1], wire=(GNYE, 2.5))
fr.earth(m1.motor["PE"], pe[1])
```

## W1.core

`W1.core(BN, a, b)` wires one core between two pins, named by its colour or its number. The core
colours come from the cable part. Only the green-yellow core may land on a protective-earth pin.

```python title="design.py"
import fransys as fr
from fransys.colours import BK, BN, GY

d = fr.design("demo_parts")
x1 = d.terminal_strip("X1", "DEMO-TB-2.5", 8)
pe = d.terminal_strip("X2", "DEMO-TB-PE-2.5", 2)
h1 = d.device("H1", "DEMO-LAMP-24")
w1 = d.cable("W1", "DEMO-CBL-4G1.5", length_m=5)
w1.core(BN, x1[1], h1[1])
w1.core(BK, x1[2], h1[2])
w1.spare(GY, at=x1[7])
w1.spare()
w2 = d.cable("W2", "DEMO-CBL-2X2X0.75-SP", length_m=25)
w2.core(1, x1[3], h1[1])
w2.spare()
```

A core you leave unused is `w1.spare(GY)`, or `w1.spare()` for every conductor core not wired so far.
`at=x1[7]` parks one on a pin. The cable drawing prints "spare" on its row. A screen (`SH`) is not a
core: `CABLE_CORES_FEWER` and `spare()` skip it. A product with an `SH` colour prints "shielded" in its
heading. A screen cannot be connected for now: `w2.core(5, pe[1])` is refused with `SCREEN_DISABLED`
(an ERROR), and a screen you leave open needs no call. A part with `pairs` in its `[cable_product]` table gets a bracket
and a P1, P2 label over each pair's rows.

`fn.terminals` gives a function's pins as a tuple, in the order the connector list prints (`1, 2, 10, A1`).
To land a cable's cores on two connectors pin by pin, loop over it. The pairing rule stays yours.

```python title="design.py"
import fransys as fr

d = fr.design("demo_parts")
a = d.device("J1", "DEMO-CONN-4P")
b = d.device("J2", "DEMO-CONN-4P")
w3 = d.cable("W3", "DEMO-CBL-4G1.5", length_m=2)
for core, (pin_a, pin_b) in enumerate(zip(a.x1.terminals, b.x1.terminals, strict=True), start=1):
    w3.core(core, pin_a, pin_b)
```

## Worked example: star-delta winding ends

A star-delta starter wires the six winding ends of a motor. The demo parts have no six-end motor, so
a strip stands for its terminal box: `X2` terminals 1 to 6 are U1, V1, W1, U2, V2, W2. K1 feeds
U1, V1, W1 through a series. K3 joins U1-W2, V1-U2 and W1-V2. K2 shorts U2, V2, W2.

```python title="design.py"
import fransys as fr
from fransys.colours import BK

WIRE = (BK, 2.5)
d = fr.design("demo_parts")
x0 = d.terminal_strip("X0", "DEMO-TB-2.5")
ac = d.ac_supply("400V", 230, x0[1], x0[2], x0[3])
k1, k2, k3 = (d.device(tag, "DEMO-CTR-3P-24") for tag in ("K1", "K2", "K3"))
xm = d.terminal_strip("X2", "DEMO-TB-2.5", 6)
fr.series(ac, k1.main, xm, wire=WIRE)
for pole, delta_load in enumerate((6, 4, 5)):  # K3 pole 1 joins U1-W2, 2 V1-U2, 3 W1-V2
    line, load = str(2 * pole + 1), str(2 * pole + 2)
    fr.series(xm[pole + 1], k3.main[line], wire=WIRE)
    fr.series(k3.main[load], xm[delta_load], wire=WIRE)
    fr.series(xm[pole + 4], k2.main[line], wire=WIRE)
fr.series(k2.main["2"], k2.main["4"], k2.main["6"], wire=WIRE)
```

The winding ends are written as pin series for two reasons. Each end is a fixed terminal, since the motor
plate fixes which end is U2. The star bridge joins three load-side pins that no path pairs.

## Reversing starter

`fr.parallel` of two contactors shares the poles in order, so it makes no phase swap. Until an option
for a swap lands, write the reverse contactor's crossing with a pin series: K2's line poles 2
and 3 take L3 and L2.

```python title="design.py"
import fransys as fr
from fransys.colours import BK

WIRE = (BK, 2.5)
d = fr.design("demo_parts")
x0 = d.terminal_strip("X0", "DEMO-TB-2.5")
ac = d.ac_supply("400V", 230, x0[1], x0[2], x0[3])
k1, k2 = (d.device(tag, "DEMO-CTR-3P-24") for tag in ("K1", "K2"))
xm = d.terminal_strip("X2", "DEMO-TB-2.5", 3)
fr.series(ac, k1.main, xm, wire=WIRE)
for line, crossed in (("1", "1"), ("3", "5"), ("5", "3")):
    fr.series(k1.main[line], k2.main[crossed], wire=WIRE)
for pole, terminal in enumerate((1, 2, 3)):
    fr.series(k2.main[str(2 * pole + 2)], xm[terminal], wire=WIRE)
```

## Flat wiring and fixed terminals on a page

Two drawing effects need a detail call to show, and `drawing.md` states the rules. Point-to-point
`fr.series` hops of bare pins with no declared supply give layout nets only, and one large connected circuit
crowds a page. Declare the supply and write each path as a series. Check the result through
`fr.readability` and the listings, not by position. A terminal point takes only the conductors its part
states, so two lamps share one terminal of a two-conductor part (`DEMO-TB-2.5-TWIN`). Both layouts, two lamps to a terminal or one each, draw no link marker. The supply feeds a bridged 24 V strip and a bridged 0 V strip, and each lamp lands on a free point of each.
Every conductor is drawn whole.
The drawing leaves out a bridge: each terminal draws its own wires, and the terminal table shows the bridge.

```python title="design.py"
from pathlib import Path
from typing import NamedTuple

import fransys as fr
from fransys.colours import BU


class Cabinet(NamedTuple):
    pass


Path("cover.md").write_text("# Cabinet\n", encoding="utf-8")


def built(body):
    @fr.unit(
        "cab", revision=1, interface_version=1, date="2026-01-01", text="First", by="XX",
        title="Cabinet", number="C-1",
    )
    def cabinet(c):
        body(c)
        return Cabinet()

    d = fr.design("demo_parts")
    d.add(cabinet, "U1")
    doc = fr.document(fr.DocumentPreset.CABINET_SCHEMATIC, "cab", cover=Path("cover.md"))
    return fr.build(d, doc)


def markers(own):
    """Count the link markers of 30 lamp blocks fed from a 24 V and a 0 V run, two lamps to a terminal or one each."""

    def body(c):
        psu = c.device("G1", "DEMO-PSU-24")
        run = c.terminal_strip("X1", "DEMO-TB-2.5-TWIN").run("24V", 40, bridged=True)
        zero = c.terminal_strip("X2", "DEMO-TB-2.5-TWIN").run("0V", 40, bridged=True)
        fr.series(psu.output["+"], run[1], wire=(BU, 0.75))
        fr.series(zero[1], psu.output["-"], wire=(BU, 0.75))
        c.dc_supply("24VDC", plus=run[1], minus=zero[1], voltage=24)
        for i in range(1, 31):
            with c.group(f"F{i}", f"Lamp {i}"):
                lamp = c.device(f"H{i}", "DEMO-LAMP-24")
                fr.series(run[i + 1] if own else run[2 + (i - 1) // 2], lamp.lamp["1"], wire=(BU, 0.75))
                fr.series(lamp.lamp["2"], zero[i + 1] if own else zero[2 + (i - 1) // 2], wire=(BU, 0.75))

    tables = built(body).model.tables
    assert "layout.page" in tables
    return len(tables.get("layout.link_marker", ()))


assert markers(own=False) == 0
assert markers(own=True) == 0
```

## Layout profile

`d.layout` advises the drawing and connects nothing: `chain`, `order`,
`sheet` and `profile`. Add it last, only where the structure
leaves the drawing a choice.
A net from a pin on one half of a box to a column hung on the other half draws as a tag pair, not a wire round the box. It gives one `TAG_ACROSS_BODY` warning per box. Wire the parts to the box pins in one path with `fr.series`.

The profile keywords, and the rule that a unit sets its own, are in [`layout-numbers.md`](layout-numbers.md#profile-keywords).

```python title="design.py"
import fransys as fr

d = fr.design("demo_parts")
with d.group("RUN", "Pump run") as run:
    d.device("K1", "DEMO-RLY-2CO-24")
with d.group("LAMPS", "Lamps") as lamps:
    d.device("H1", "DEMO-LAMP-24")
fr.layout.order(run, lamps)
d.layout.profile(hide_unused_pins=True)
```

## Related

- [Wiring a design](series.md): the core call to try first.
- [Layout profile keywords](layout-numbers.md): every profile number.
