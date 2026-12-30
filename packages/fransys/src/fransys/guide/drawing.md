# How layout reads a design

> Offline copy. Read the official docs for your version at https://fransys.bondahl.no/X.Y.Z/ (X.Y.Z is `fransys.__version__`), or https://fransys.bondahl.no/X.Y.Z/llms.txt. Use this copy only offline.

Layout draws the structure you author and invents none. This page says what layout reads, how to author a cabinet that draws readably, which numbers change its size, and which findings mean the design lacks structure.

## How layout reads the model

- **Function blocks.** `with d.group("P1", "Pump 1"):` groups the devices made inside it. Layout packs whole blocks onto pages, left to right, in order, and never reorders them to fill a gap. A block wider than a page is split between columns. `fr.layout.order` sets the order.
- **Page ends.** A page holds the blocks whose widths sum to the content width, 1312 grid units on the house A3 sheet. A column's width is the room it took when placed: symbols, pin labels, cross-page references and the column gap. Read how many pages a build took from `fr.readability(result)` (`fill_percent` of each page), not from positions. A page ends at the first block that does not fit, where the groups of one `fr.layout.sheet` call begin or end, or at the end of a drawing set.
- **Current paths.** Layout finds a current path where each net between two devices holds exactly two poles. A pole is the pair of pins a symbol passes current through, such as a coil or one contact. The path stands as one column, top to bottom, with straight wires. A net of three or more poles ends a path.
- **How to author a path.** Author each path with `fr.series`. `fr.series(a, b, c, wire=...)` wires every hop pole to pole, so its elements form a path.
- **Block edges end a path.** A path never crosses from one group block into the next. When the two blocks land on different pages, the wire between them is cut into a reference pair. Keep each circuit inside one block. A device with two or more functions can split across blocks, a coil here and a contact there. A function of such a device, written in another block's `fr.series`, draws in that block.
- **Tall paths.** A path taller than the page continues at the top of the next column, on the same sheet while there is room, then on the next sheet. The wire across each cut becomes a reference pair. The path keeps its order, and nothing runs off the page.
- **Coils on PLC channels.** A coil that a PLC channel drives stands under that channel's pin, always, whatever the row spacing. A column too tall for the page continues as tall paths do.
- **Box pins in marking order.** A box prints its pins in marking order, whatever order its wired partners stand in, and the columns hung under it follow those pins.
- **Device chains.** Some devices draw no symbol of their own, such as modules with an IN and an OUT connector. When such devices in one block are wired hop to hop, each wire alone, they form a chain. Each device then draws as one box with its wired pins only, and the chain stands as one column. A box's top pins face the device above and its bottom pins the device below, so each hop's wires run straight down. A chain starts at its end that sorts first by designation. A ring opens at its device that sorts first, and the wire that closes the ring becomes a reference pair.
- **Supplies.** A declared DC supply (`d.dc_supply`) draws a power symbol at each pin on its rails, with no wire or reference. `d.ac_supply` keeps AC rails as terminals, drawn at each pin they feed. An undeclared rail is a plain net: wires and cross-page references.
- **References.** A reference pair stands where one wire's two ends land on different pages. A net of three or more ports that is not drawn as wires gets one reference per port. A terminal is drawn at each of its wires instead. A net reference is filled with one of eight colours; every reference of the same net in the PDF has the same colour, and the text is the reference.
- **Nothing connected, nothing drawn.** A symbol with nothing connected is not drawn; its list holds it.
- **An actuator on every contact.** Every contact of a manually operated device draws its own actuator symbol.
- **Flat designs.** A design of devices joined by point-to-point `fr.series` calls is drawn from its nets alone. Circuits that share no net fill pages one after the other. One large connected circuit with no declared supply piles onto a single page and overflows it. Declare the supply and write each path as a series (see `detail.md`).

The `draw` helper below builds a cabinet and reads its findings. The block after it builds twelve relays on
a bridged 24 V strip and a bridged 0 V strip fed from one declared supply on the strips' first terminals.

```python title="design.py"
from pathlib import Path
from typing import NamedTuple

import fransys as fr
from fransys.colours import BU


class Cabinet(NamedTuple):
    pass


Path("cover.md").write_text("# Cabinet\n", encoding="utf-8")


def draw(body, top=None):
    """Build one cabinet with a schematic; return its finding codes and its page count."""

    @fr.unit(
        "cab",
        revision=1,
        interface_version=1,
        date="2026-01-01",
        text="First",
        by="XX",
        title="Cabinet",
        number="C-1",
    )
    def cabinet(c):
        body(c)
        return Cabinet()

    d = fr.design("demo_parts")
    d.add(cabinet, "U1")
    if top:
        top(d)
    doc = fr.document("cab", "cab", pages=(fr.PageKind.COVER, fr.PageKind.SCHEMATIC), cover=Path("cover.md"))
    result = fr.build(d, doc)
    return [f.code for f in fr.check(result)], len(result.drawings)
```

```python title="design.py"
def supply(c):
    """The supply feeds a bridged 24 V strip and a bridged 0 V strip; each consumer takes a free point of each."""
    psu = c.device("G1", "DEMO-PSU-24")
    plus = c.terminal_strip("X1", "DEMO-TB-2.5").run("24V", bridged=True)
    minus = c.terminal_strip("X2", "DEMO-TB-2.5").run("0V", bridged=True)
    fr.series(getattr(psu.output, "+"), plus, wire=(BU, 0.75))
    fr.series(minus, getattr(psu.output, "-"), wire=(BU, 0.75))
    return plus, minus


def relays(c):
    plus, minus = supply(c)
    c.dc_supply("24VDC", plus=plus[1], minus=minus[1], voltage=24)
    for i in range(1, 13):
        with c.group(f"F{i}", f"Relay {i}"):
            k = c.device(f"K{i}", "DEMO-RLY-2CO-24")
        fr.series(plus, k.coil, minus, wire=(BU, 0.75))


fed, _ = draw(relays)
```

## A checklist for a readable cabinet

Write the circuits with the method in `engineer.md` first. Layout stands a path's elements in series order, with the first terminal on top and the last at the bottom.

1. Set `hide_unused_pins=True` to leave unwired pins of box-drawn devices off the drawings. The lists keep them, and a function with no conductor still warns FUNCTION_NOT_WIRED unless it is declared `unused=`: the option hides, it never silences. A device by others (`external=True`) always leaves them off. A function in a unit's interface with no wire keeps its pins, also beside a wired one in the same box.
2. A terminal that only the parent wires is left off the unit's own pages; its table lists it.
3. Build, then read `fr.check(result)`. `findings-render.md` lists the layout findings and their fixes.

Take each consumer's terminal inside the consumer's own block, since a terminal joins the block it is first taken in. A terminal shared by blocks adds no reference.

## Printed sizes and grid pitch

Authored numbers live on the profile. A unit sets its own in its body, and a unit with none uses the house values. `layout-numbers.md` lists every profile keyword with its house value and effect.


```python title="design.py"
def circuits(c, hide):
    plus, minus = supply(c)
    for i in range(1, 34):
        with c.group(f"F{i}", f"Relay {i}"):
            k = c.device(f"K{i}", "DEMO-RLY-2CO-24")
            fr.series(plus, k.coil, minus, wire=(BU, 0.75))
    c.layout.profile(hide_unused_pins=hide)


for hide in (False, True):
    draw(lambda c: circuits(c, hide))
```

## Which hint to use

Each hint advises the layout and invents nothing. Every name below is in `fr.layout`.

| You want | Tool | What it does to the drawing |
| --- | --- | --- |
| This order | `fr.layout.order(g1, g2)` | Moves `g2` after `g1`. The other groups keep their places. |
| This order in a group | `fr.layout.order(s1, k1.coil)` | Draws the circuits of `s1` before that of `k1.coil`. |
| Circuits on pages of their own | `fr.layout.sheet(g1, g2)` | The groups stand together on a run of pages no other group enters. See [Tweak a drawing](tweak-a-drawing.md). |

`fr.series` is a wiring call, not a layout hint, so it has no row.

The block below applies each row to three relay blocks and reads the result.

```python title="design.py"
def drawn(body):
    """Build one cabinet; return the block names on each drawn page and the finding codes."""
    @fr.unit(
        "cab",
        revision=1,
        interface_version=1,
        date="2026-01-01",
        text="First",
        by="XX",
        title="Cabinet",
        number="C-1",
    )
    def cabinet(c):
        body(c)
        return Cabinet()

    d = fr.design("demo_parts")
    d.add(cabinet, "U1")
    doc = fr.document("cab", "cab", pages=(fr.PageKind.COVER, fr.PageKind.SCHEMATIC), cover=Path("cover.md"))
    result = fr.build(d, doc)
    pages = [
        [f"F{fr.tag(result, x).rpartition('-K')[2]}" for row in page.rows for x in row.devices if "-K" in fr.tag(result, x)]
        for page in result.drawings.values()
    ]
    return pages, [f.code for f in fr.check(result)]


def blocks(c, hint=None, count=3):
    groups = {}
    for i in range(1, count + 1):
        with c.group(f"F{i}", f"Relay {i}") as group:
            k = c.device(f"K{i}", "DEMO-RLY-2CO-24")
            feed = c.terminal_strip(f"X{i}", "DEMO-TB-2.5", 2)
            fr.series(feed, k.coil, feed, wire=(BU, 0.75))  # a symbol with nothing connected is not drawn
        groups[f"F{i}"] = group
    if hint:
        hint(fr.layout, groups)
    return groups


assert drawn(blocks)[0] == [["F1", "F2", "F3"]]
ordered, _ = drawn(lambda c: blocks(c, lambda hints, g: hints.order(g["F3"], g["F1"])))
assert ordered == [["F2", "F3", "F1"]]
sheeted, _ = drawn(lambda c: blocks(c, lambda hints, g: hints.sheet(g["F2"])))
assert sheeted == [["F1"], ["F2"], ["F3"]]
```

## What overrides what

The profile sets the numbers, and the hints set the page order.

- **A profile reaches only its own unit.** The top design's profile does not reach a unit, and a unit with no profile of its own uses the house numbers. A unit or the top design has at most one profile, and a second one with other values raises `AuthorError`.
- **A keyword left out** keeps its house value.
- **An order the drawing does not show** gives the WARNING finding `ORDER_NOT_DRAWN`. One circuit may hold both. Both may stand in two groups: order the groups, `fr.layout.order(pumps, valves)`. A sheet or another order call may say otherwise. No drawing set may hold both. A card may have no circuit of its own. It then stands beside the card it is wired to, last in its unit, or in its own place. Order the group it stands beside, or remove the pair. A group order that a sheet or such a card overturns gives it too.
- **Order hints that form a cycle** give the ERROR finding `ORDER_HINT_CYCLE`, which names the file and line of each hint in the cycle.
- **A chain names a box-drawn function only at its head or its tail.** A PLC channel or a supply output stands there and anchors the path at its pin. In the middle the build raises `fr.AuthorError` that says where box-drawn functions may stand.

```python title="design.py"
def numbers(c):
    plus, minus = supply(c)
    for i in range(1, 34):
        with c.group(f"F{i}", f"Relay {i}"):
            k = c.device(f"K{i}", "DEMO-RLY-2CO-24")
            fr.series(plus, k.coil, minus, wire=(BU, 0.75))


draw(lambda c: (numbers(c), c.layout.profile(hide_unused_pins=True)))

ranked = lambda hints, g: hints.order(g["F3"], g["F2"], g["F1"])
assert drawn(lambda c: blocks(c, ranked))[0] == [["F3", "F2", "F1"]]


def cycle(hints, g):
    hints.order(g["F1"], g["F2"])
    hints.order(g["F2"], g["F1"])


draw(lambda c: numbers(c), top=lambda d: d.layout.profile(hide_unused_pins=True))  # the top design's profile reaches no unit

try:
    draw(lambda c: (c.layout.profile(hide_unused_pins=True), c.layout.profile(hide_unused_pins=False)))
except Exception as error:
    assert type(error).__name__ == "AuthorError"
else:
    raise AssertionError("a second profile must raise")

assert "ORDER_HINT_CYCLE" in draw(lambda c: blocks(c, cycle))[0]
```

## Readability findings

The numbers that tell whether the printed pages can be read are in `fr.readability`: `readability.md`. The text heights are the library's fixed heights.

## Related

- [Layout profile keywords](layout-numbers.md): the numbers named above.
- [Layout and render findings](findings-render.md): the readability findings.
