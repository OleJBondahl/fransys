# Add a board unit to a cabinet

> Offline copy. Read the official docs for your version at https://fransys.bondahl.no/X.Y.Z/ (X.Y.Z is `fransys.__version__`), or https://fransys.bondahl.no/X.Y.Z/llms.txt. Use this copy only offline.

A board with parts mounted on it is its own unit, nested in the cabinet unit.

Needs: units and their boundary ([Write a unit](units.md)).

## A board with parts mounted on it

A part installed on the board as part of its assembly (pressed or bolted onto its copper) is a
child of the board: `parent=board`. The enclosure receptacles are not part of the board, so they
stay in the enclosure. For the board's parts and nets to draw, the board must be the only top-level
device of its own unit. So make the board assembly its own unit: the board plus its mounted parts.
Nest that unit in the enclosure unit, which holds the receptacles. Join the board's interface
connector to the receptacles with `fr.series(..., wire=...)`; the wire crosses the unit
boundary and draws as a boundary connection. The board's parts draw on the board unit's pages, not
the enclosure's. A board that shares its unit with another top-level device is refused: `BOARD_SHARES_UNIT` is an ERROR
that names the board; give it a unit of its own.

## Task: a board unit in a cabinet

The cabinet is the unit that holds the boards. It holds two identical io boards, `U1` and `U2`. A
board has one connector the cabinet plugs into and one spare connector left open. Both boards share
one release; each instance prints its own tag, so no designation repeats. The same tag twice in one
unit gives `PRODUCT_DESIGNATION_DUPLICATE`. The cabinet is added to the top design.

```python title="design.py"
# easy: board units in a cabinet
from typing import NamedTuple

import fransys as fr


class Io(NamedTuple):
    X1: fr.Device


@fr.unit("demo-io-board", revision=1, interface_version=1, date="2026-01-01", text="first release", by="AB")
def board(d):
    x1 = d.device("X1", "DEMO-CONN-2P", interface=True)
    d.device("X2", "DEMO-CONN-2P", interface=True, unused=True)
    return Io(x1)


class Cabinet(NamedTuple):
    pass


@fr.unit(
    "demo-cabinet",
    revision=1,
    interface_version=1,
    date="2026-01-01",
    text="first release",
    by="AB",
    title="Demo cabinet",
    number="DC-1",
)
def cabinet(c):
    io1 = c.add(board, "U1")
    io2 = c.add(board, "U2")
    p1 = c.device("P1", "DEMO-CONN-2P")
    p2 = c.device("P2", "DEMO-CONN-2P")
    c.cable("W1", "DEMO-CBL-4G1.5").core(1, p1.x1[1], io1.X1.x1[1])
    c.cable("W2", "DEMO-CBL-4G1.5").core(1, p2.x1[1], io2.X1.x1[1])
    return Cabinet()


d = fr.design("demo_parts")
d.add(cabinet, "U1")
```

The efficient level builds the same model. The cabinet's boards and plugs come from one loop.

```python title="design.py"
# efficient: board units in a cabinet
from typing import NamedTuple

import fransys as fr


class Io(NamedTuple):
    X1: fr.Device


@fr.unit("demo-io-board", revision=1, interface_version=1, date="2026-01-01", text="first release", by="AB")
def board(d):
    x1 = d.device("X1", "DEMO-CONN-2P", interface=True)
    d.device("X2", "DEMO-CONN-2P", interface=True, unused=True)
    return Io(x1)


class Cabinet(NamedTuple):
    pass


@fr.unit(
    "demo-cabinet",
    revision=1,
    interface_version=1,
    date="2026-01-01",
    text="first release",
    by="AB",
    title="Demo cabinet",
    number="DC-1",
)
def cabinet(c):
    for n in (1, 2):
        io = c.add(board, f"U{n}")
        c.cable(f"W{n}", "DEMO-CBL-4G1.5").core(1, c.device(f"P{n}", "DEMO-CONN-2P").x1[1], io.X1.x1[1])
    return Cabinet()


d = fr.design("demo_parts")
d.add(cabinet, "U1")
```

A loop of boards takes a tag for each instance, and a `name=` is the identity its number holds to in later releases.

```python title="design.py"
@fr.unit(
    "demo-io-board",
    revision=1,
    interface_version=1,
    date="2026-01-01",
    text="first release",
    by="AB",
)
def numbered_board(d):
    return Io(d.device("X1", "DEMO-CONN-2P", interface=True, unused=True))


@fr.unit(
    "demo-numbered-cabinet",
    revision=1,
    interface_version=1,
    date="2026-01-01",
    text="first release",
    by="AB",
    title="Numbered cabinet",
    number="NC-1",
)
def numbered_cabinet(c):
    for n in (1, 2):
        c.add(numbered_board, f"U{n}", name=f"module{n}")
    return Cabinet()


floating = fr.design("demo_parts")
floating.add(numbered_cabinet, "U1")
```

Check that the cabinet build has no errors.

```python title="design.py"
result = fr.build(d)
assert not [f for f in fr.check(result) if f.severity is fr.Severity.ERROR]
```

## The wrong way an agent writes it

An agent puts a rack board and a relay it drives in one unit:

```text title="wrong: a board beside a relay in one unit"
rack = d.device("R1", "DEMO-PCB-IO")
card = d.device("KE1", "DEMO-PLC-DO-2", parent=rack, position=1)
relay = d.device("K1", "DEMO-RLY-2CO-24")
fr.series(card.do_1[1], relay.coil.A1, wire=(BU, 0.5))
return Io(rack)
```

The build reports `BOARD_SHARES_UNIT` (ERROR) naming the board. Move the board and its mounted parts into a unit of their own, and nest that unit in the one that holds the relay.

## Related

- [Write a unit](units.md): the boundary and the revisions.
- [Import the netlist into KiCad](kicad.md): the board's netlist.
