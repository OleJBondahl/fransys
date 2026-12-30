# Strips and bridges

> Offline copy. Read the official docs for your version at https://fransys.bondahl.no/X.Y.Z/ (X.Y.Z is `fransys.__version__`), or https://fransys.bondahl.no/X.Y.Z/llms.txt. Use this copy only offline.

This page teaches how to add a terminal strip, take its terminals, bridge them into a run and flag a run as a power rail. A strip is where one potential is shared out to many loads, one terminal each.

Needs: a design, devices and a supply ([Authoring a design](authoring.md), [Supplies](supplies.md)).

The word terminal carries the meaning the Terms page gives it: https://fransys.bondahl.no/X.Y.Z/rules/terms/index.md, at your version.

## The circuit in words

When many loads share one potential, the electrician screws a bridged strip: each load lands on its own terminal, and the bridges join the terminals. `d.terminal_strip` adds the strip, and `X1.run(label, n, bridged=True)` adds the bridged terminals of one potential.

## Strips and terminals

`d.terminal_strip("X1", part, count, description=, pe=)` adds a terminal strip of `count` terminals,
and `X1[3]` takes terminal 3. `pe` names the protective-earth part, and a run labelled exactly `"PE"` (`X1.run("PE", 2)`) takes it; without `pe=` that run raises. A terminal has two sides: wiring
inside the unit reaches its inner side, a field cable its outer side. A wire or a series enters a
strip at the right side without you saying so. A terminal of a nested unit's strip, named from the design that holds the unit,
lands on its outer side. A bridge sits on a terminal's inner side, or on the only side of a part-less external terminal.
A terminal is authored only on a strip: `d.item` of a terminal part raises, and its message names `d.terminal_strip`.
A series that starts on a strip and goes on to a function leaves the strip on its inner side.
One that goes on to a cable leaves it on the outer side.

With `count`, the strip makes all its terminals at once, so spares exist and count in the lists. A
terminal joins the group block where it is first taken, and a spare joins the strip's own group.
There is no `group=` keyword. A series picks the side itself. `x1[1].outer` is
the field side, and `W1.core(...)` lands there. `fr.series(x1[3].outer, f1.element)` pins the side.
A series of only fixed terminals takes its width from the first; one terminal is one pole.
A tuple takes one-terminal runs, `(x4.l1[1], x4.l2[1])`, and the colours of the net an earlier series made.
`interface=` and `unused=` on `d.terminal_strip` mark terminals a unit boundary: `True` marks every
terminal, and a tuple of numbers, `interface=(1, 2)`, only those; the others stay inside the unit. On
a run they take `True` or a tuple too: `x1.run("24V", 4, bridged=True, interface=(1, 2))` (see `units.md`).

```python title="design.py"
import fransys as fr
from fransys.colours import BU

d = fr.design("demo_parts")
x1 = d.terminal_strip("X1", "DEMO-TB-2.5", 3)
h1 = d.device("H1", "DEMO-LAMP-24")
with d.group("FEED", "Lamp feed"):
    fr.series(x1, h1.lamp, x1, wire=(BU, 0.75))
```

### Bridges

`X1.run(label, n, bridged=True)` takes `n` terminals as a named run, joined by bridges when
`bridged=True`. A run's `bridged=` bridges a named run, and a strip's bridges plain terminals. Two terminals are a run of two.
Made inside a group block, a run puts all its terminals in that block. Made outside every block, it puts
none: each terminal joins the block it is first wired in.

`bridged=(first, last)` bridges terminals `first` to `last` only, one bridge between each
consecutive pair. A pair outside 1 to `n`, or with `first >= last`, raises and names the range.

A strip with a `count` bridges plain terminals with no run and no label:
`d.terminal_strip("X4", part, 6, bridged=(2, 6))` bridges terminals 2 to 6, `bridged=((2, 3), (5, 6))`
makes two bridges, and `bridged=True` bridges them all. A bad range raises and names the fix.

`X1.run(label, bridged=True)` takes no size. The run grows as connections take its terminals, and
each new one is bridged to the one before. A bridged run fills its terminals. A conductor takes the
internal side of the lowest terminal with a free one, then the external side, then the next terminal.
A series that passes through needs both sides of one terminal; an `interface=` run keeps its side.
A side holds one conductor, or the `clamping_units` its part states (see [Describe a part in a part file](part-file-fields.md)).
On an `interface=` run each side fills on its own: the container takes a terminal while its outer side has a unit left.
`x1.count` and `feed.count` give the terminals a strip or a run holds: its size, else how many it has made so far.
Read it after the last connection. A strip's count does not include the terminals of its runs.
`feed[n]` names a terminal already taken; a higher `n`
raises. A strip or a run is also a core's end: each place takes its next free terminal, a series on the
inner side and `W1.core` on the outer side.

```python title="design.py"
# a growing bridged run fed by fr.series
import fransys as fr
from fransys.colours import BU

d = fr.design("demo_parts")
psu = d.device("G1", "DEMO-PSU-24")
feed = d.terminal_strip("X1", "DEMO-TB-2.5").run("24V", bridged=True)
back = d.terminal_strip("X2", "DEMO-TB-2.5").run("0V", bridged=True)
fr.series(getattr(psu.output, "+"), feed, wire=(BU, 0.75))
fr.series(back, getattr(psu.output, "-"), wire=(BU, 0.75))
d.dc_supply("24VDC", plus=feed[1], minus=back[1], voltage=24)
for tag in ("H1", "H2", "H3"):
    fr.series(feed, d.device(tag, "DEMO-LAMP-24").lamp, back, wire=(BU, 0.75))
```

## Power rails

A power rail is declared, never guessed. `rail=` names the IEC 60445 conductor a bridged run or strip is: `fr.L1`, `fr.L2`,
`fr.L3`, `fr.N`, `fr.L_PLUS`, `fr.L_MINUS`, `fr.M` or `fr.PE`. Write it on a run (`x1.run("24V", 4, bridged=True, rail=fr.L_PLUS)`) or on
`d.terminal_strip(..., bridged=True, rail=fr.M)`. A flagged terminal draws as a power symbol, and `PE` draws the earth symbol.
`M` draws the ground symbol and `PE` the earth symbol; the others, `L_MINUS` too, draw the supply symbol. The symbol prints the run's own name (`"24V"`).
A strip's own rail prints the conductor's marking (`M`, `L+`). Nothing is read from a supply or a voltage.
Each terminal prints its own strip's mark and name, so rails bonded to each other or to PE each keep theirs; the bond shows in the terminal table.
An unflagged terminal draws as a terminal, even on a power net, and its bridges show in the terminal table only.
A group of several terminals must be bridged; give a run its count. Two unjoined rails that print one name in a cabinet are `RAIL_IDENTITY_SHARED`.

```python title="design.py"
# an N bar of an RCD group, a 24 V rail behind a fuse and its 0 V rail
import fransys as fr

d = fr.design("demo_parts")
n_bar = d.terminal_strip("N1", "DEMO-TB-2.5", 4).run("N", 4, bridged=True, rail=fr.N)
fused = d.terminal_strip("X12", "DEMO-TB-2.5", 8).run("24V", 8, bridged=True, rail=fr.L_PLUS)
zero = d.terminal_strip("X13", "DEMO-TB-2.5", 8).run("0V", 8, bridged=True, rail=fr.M)
```

## The wrong way an agent writes it

An agent that sees the graph of a net wires every load to the same supply pin. That builds with no finding, and it is wrong: the pin now takes three conductors.

```text title="wrong: one pin takes every load"
for tag in ("H1", "H2", "H3"):
    lamp = d.device(tag, "DEMO-LAMP-24").lamp
    fr.series(getattr(psu.output, "+"), lamp, getattr(psu.output, "-"), wire=(BU, 0.75))
```

Bridge a run instead and give each load its own terminal, as the growing bridged run above does: `fr.series(feed, lamp, back, wire=(BU, 0.75))`.

A bridged run also shorts its terminals' poles. Give each pole its own run and pass one terminal of each as a tuple, `(x1.run("L1", n, bridged=True)[1], ...)`.

## Related

- [Authoring a design](authoring.md): places, devices and group blocks.
- [Supplies](supplies.md): the poles a bridged run is fed from.
- [Wiring a design](series.md): the series that takes a strip as an element.
- [Use the detail calls](detail.md): fixed terminal sides and equipment others supply.
