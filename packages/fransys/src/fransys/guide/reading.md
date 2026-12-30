# Reading the written files

> Offline copy. Read the official docs for your version at https://fransys.bondahl.no/X.Y.Z/ (X.Y.Z is `fransys.__version__`), or https://fransys.bondahl.no/X.Y.Z/llms.txt. Use this copy only offline.

A script reads what `fr.write` wrote: the outputs are the read side of a model. The one question
a file cannot answer, the tag of a thing you hold, is `fr.tag`.

Needs: a built model ([Building a design](build.md)).

## Which file holds which fact

Every name starts with the set's prefix ([Export file names](build.md#export-file-names)); the CSV files stand in `data/`,
and each unit has its own set in `units/<unit name>/`. [Columns](reading-rows.md) tells how the columns are set. `nets.csv` and `listing.json` are written only with `"nets"` and `"listing"` in `[export] reports`.

| fact | file |
|---|---|
| the tag, reference designation and description of every item | `designations.csv` |
| the parts list, with each line's count and designations | `bom.csv` |
| every wire: both ends, colour, cross-section, label | `wires.csv` |
| the terminals of every strip, with what lands on each side | `terminals.csv` |
| the pins of every board connector | `connectors.csv` |
| the cables and their ends | `cables.csv` |
| the cores of every cable, both ends and pins | `cores.csv` |
| every PLC channel pin, its signal and what it is wired to | `plc.csv` and the Wago rack XML |
| a board's netlist | `netlist-<board>.net`, in `intermediates=` ([KiCad](kicad.md)) |
| a release's version | the file names and the title block of each PDF |
| the releases already made | `fr.releases(root)` ([Releasing](release-baseline.md)) |
| each item's place in the location and function trees | `designations.csv`, column `reference` |
| a PLC channel and its port | `plc.csv`, columns `channel_name` and `pin` |
| which pins are joined; an unconnected pin is alone on its net | `nets.csv` |
| the description of each location and group | `listing.json`, `facts`: subject `node <key>` |
| the authoring name of each item | `listing.json`, `items`: `key` |
| the unit releases, their instances and boundaries | `listing.json`: `unit`, `units` and `boundary` |
| each function's kind, a part's operating figures | `listing.json`, `facts`: subjects `<item>:<function>` and `part <mpn>` |
| links and rails | `listing.json`: `conductors` (`kind` is `bridge`, `busbar` or `mount`), `facts` (`rail group`) |
| declared supplies: name, current and rails | `listing.json`, `facts`: subject `supply <name>`. `rails` reads, per rail, its potential and in brackets what was stated, the voltage, then the phase and the mark: `0V (0 V) 24V (24 V)`; `0 V` is the zero rail |

With `"listing"` in `[export] reports`, `fr.write` also writes `data/<set>-listing.json`: the joints, mates, declared nets and boundary functions, with the bytes a release stores. Each set lists its own, the system's the system's records and `units/<name>/` the unit's, so a joint across a boundary stands in the set of its writer. Its nets are the declared ones, with the pins they were declared on; which pins are joined is in the nets list. `<set>-listing.json` is a supported file to read: a change of its sections or fields raises `listing_version` and is named in the release notes and on the moving-to page.

With `"nets"` in `[export] reports`, `fr.write` writes `data/<set>-nets.csv`, one row a pin: the net's number, its declared names, the designation and the pin name. A unit's list joins and names only by what is authored in the unit. So two pins that only the parent's wiring joins are one net in the design's list and two in the unit's. A number counts within one list and moves with the design, so compare names and pins between two writes, never numbers.

## The tag of a thing

`fr.tag(result, thing)` returns the tag of a device, terminal or cable as the drawings of the whole design print it.
`thing` is a device, terminal or cable handle, or a `data-item` or `data-port` value of a page SVG, as a row of `result.drawings` lists it.
The tag is the one of the whole design, with the dash (`-U1-K1`); a unit's own documents print it without the unit's part.
A function, a group or any other text raises `FransysError`.

## Power symbols and rails

The wired net of a port has a power kind: supply, ground, PE or none. A net of class `pe` is PE.
A potential of a DC supply is ground at 0 V, unless the supply states it L- (`rail=fr.L_MINUS`),
and supply otherwise. An AC rail, a potential in no supply, no potential, or two
potentials on one wired net is none. So is a wired net of exactly two ports. A point-to-point
connection is a wire; only a net of three or more ports is a rail. A PE net stays PE. A DC supply declares its 0 V rail (`rails={"24V": ("24", None), "0V": ("0",
None)}`). Without it, the 0 V net gets references, not a ground symbol. A power symbol's text at a port comes from its rail. A declared rail prints its own name. Else it is the supply's name, else its potential, with the declaring unit's tag where several supplies feed one potential. Outside a declared rail there is no text for PE and none, and for ground where the design has one 0 V potential.
A terminal in a group flagged with `rail=` is a rail terminal. A declared rail's power kind follows its conductor, not a supply.
A flagged terminal draws as its power symbol, an unflagged one as a terminal. A pin wired to one, or to another pin on a power net, draws the rail's power symbol. No wire joins two such pins. The terminal table and connection table hold every landing and wire.
A terminal is drawn at the pin it serves, once per page. So is a single-wire contact or a coil on a PLC output channel, with a reference back to its device. A rail symbol faces away from its box: up above a top pin, down below a bottom one.
A terminal with no wire on a page is not drawn there. One wired to nothing is only in the terminal list.

## A worked example

The design is authored with `fr.design`; the tags are read from the build.

```python title="design.py"
from typing import NamedTuple

import fransys as fr
from fransys.colours import BK, BN


class Io(NamedTuple):
    P1: fr.Device


@fr.unit("power-tap", revision=1, interface_version=1, date="2026-09-26", text="First", by="XX")
def power_tap(u):
    return Io(u.device("P1", "DEMO-CONN-2P", interface=True))


d = fr.design("demo_parts")
housing = d.device("X10", "DEMO-CONN-2P")
cable = d.cable("W1", "DEMO-CBL-4G1.5", length_m=2)
loose = d.device("X11", "DEMO-CONN-2P")
cable.core(BN, housing.x1[1], loose.x1[1])
tap = d.add(power_tap, "U1")
cable.core(BK, loose.x1[2], tap.P1.x1[1])

supply = d.device("G1", "DEMO-PSU-24")
dc = d.dc_supply("main", supply)
x1 = d.terminal_strip("X1", "DEMO-TB-2.5", 1)
fr.series(dc.plus, x1, wire=(BN, 0.75))

result = fr.build(d)  # no document: no layout
assert fr.tag(result, loose) == "-X11"
assert fr.tag(result, tap.P1) == "-U1-P1"
assert fr.tag(result, loose.x1[2]) == "-X11:2"
```

## Related

- [Columns](reading-rows.md): the columns of each list.
- [Ratings and part records](reading-records.md): what a part file states.
