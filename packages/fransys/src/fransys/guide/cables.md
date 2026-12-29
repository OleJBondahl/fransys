# Cables

> Offline copy. Read the official docs for your version at https://fransys.bondahl.no/X.Y.Z/ (X.Y.Z is `fransys.__version__`), or https://fransys.bondahl.no/X.Y.Z/llms.txt. Use this copy only offline.

This page teaches how to add a cable with `d.cable` and run a series or `fr.pair` through it. A cable is an assembly of insulated cores in one sheath, and each core carries one conductor.

Needs: devices and strips ([Authoring a design](authoring.md), [Strips and bridges](strips.md)).

## The circuit in words

A cable runs between two points, such as a strip in a cabinet and a motor in the field. Each conductor of the path lands on its own core, and a green-yellow (GNYE) core carries protective earth. A cable is never a load and never a supply: it sits between two other elements.


`d.cable("W1", part, length_m=)` adds a cable. Pass it to a series between two elements: each
path takes the next free core, coloured by the cable part, and needs no `wire=`.
A parallel group beside the cable is the exception: its members are joined by wires, so give `wire=`
or have a row default that fits.
`parent=W5` puts the cable in harness `W5`, as on `d.device`.

```python title="design.py"
import fransys as fr
from fransys.colours import BU

d = fr.design("demo_parts")
dc = d.dc_supply("24VDC", d.device("G1", "DEMO-PSU-24").output)
x1 = d.terminal_strip("X1", "DEMO-TB-2.5", 4)
w1 = d.cable("W1", "DEMO-CBL-8G0.75", length_m=5)
fr.series(dc.plus, x1, w1, d.device("H1", "DEMO-LAMP-24").lamp, dc.minus, wire=(BU, 0.75))
```

A core with a fixed colour or number is `W1.core(BN, a, b)`: see `detail.md`.
Use `fr.pair(x8[1:3], w1, b1.sig)` rather than `fr.series` when the ends state no line or load side: core `i` joins pin `i` to pin `i`. A PE terminal or PE pin among the ends takes the cable's GNYE core, as in a series; the other pins pair in order.

## The wrong way an agent writes it

An agent puts a cable at the start or the end of a series, or two cables side by side. A cable has a plain element on each side:

```text title="wrong: a cable at the end of a series"
fr.series(w1, h1.lamp, dc.minus, wire=(BU, 0.75))
```

The call raises: `a cable sits between two elements that are not cables`. Put a plain element, a strip or a device, on each side of the cable: `fr.series(dc.plus, x1, w1, h1.lamp, dc.minus, wire=(BU, 0.75))`.

A cable with no GNYE core cannot carry the earth of a load that has a PE pin. The series raises `W1 has no GNYE core for the PE end of the last element`. Pick a cable with a GNYE core, or connect PE with `fr.earth` ([Earth](earth.md)).

## Related

- [Wiring a design](series.md): the series that takes a cable as an element.
- [Earth](earth.md): where a cable's GNYE core lands.
- [Use the detail calls](detail.md): `W1.core(BN, a, b)` for a fixed colour or number.
