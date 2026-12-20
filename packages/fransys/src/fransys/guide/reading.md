# Reading a model

> Offline copy. Read the official docs for your version at https://fransys.bondahl.no/X.Y.Z/ (X.Y.Z is `fransys.__version__`), or https://fransys.bondahl.no/X.Y.Z/llms.txt. Use this copy only offline.

`fransys.derive` is the read side of a model: every designation, table, row and rating a
script might need already has a function here. This page is a short tour of it.

Needs: a built model ([Building a design](build.md)).

Layout, render and every output call the same functions, and each docstring is its full reference.

Two facts hold across the whole surface:

- Ids are opaque keys. A script looks a record up by its id (in a table, or by passing the id
  to a `derive` function); it never builds, parses or prints an id itself.
- An item's name is `item.key[-1]`. There is no separate `.name` field.

## The tables

`fransys.derive.units(model)` returns every `Unit` of `model` as a
`frozendict[Id[Unit], Unit]`. The other tables follow the same shape: one function per record kind, keyed by id.

- `fransys.derive.nodes(model)`: every `Node` of `model`, by id.
- `fransys.derive.unit_releases(model)`: every `UnitRelease` of `model`, by id. A
  `UnitRelease` is the product a `Unit` instantiates (its name, version, revision, interface,
  title and document number); several `Unit`s can share one release.
- `fransys.derive.supply_systems(model)`: every `SupplySystem` of `model`, by id. A
  `SupplySystem` is a declared supply and its rails (a potential name, its maximum voltage and,
  for AC, its phase).

## One unit's release

`fransys.derive.unit_release(model, unit)` reads the one `UnitRelease` record a `Unit`
instance is of. It is the one reader of a unit's release facts.

`fransys.derive.unit_location(model, unit)` returns the location node `unit` is placed at:
its root items' own location, or their nearest common ancestor; `None` when no root is placed.

## Rails, boundaries and function kinds

`fransys.derive.port_potential_rank(model, port)` is the rank of the potential a pin carries, or `None`.
A smaller rank is drawn higher up. It reads the supply's facts, never a rail's name. The order is AC phases,
DC above 0 V, AC at 0 V, DC at 0 V, DC below 0 V, then PE. A pin behind a switch keeps its
rail's rank. A pin reached from two rails takes the lower.

`no_conductor_at(model, port)` is `True` when no conductor (wire, bridge, cable core
or link) ends at `port`. Unlike `unconnected_ports`, a declared net does not count.

`port_is_unused(model, port)` is `True` when no conductor ends at `port` and no declared
net has it. `function_is_idle_terminal(model, function)` is `True` for a terminal no wire in its drawing reaches.
`function_scopes(model, function)` returns the `(unit, place)` sets that draw `function`: its own, then each set holding a copy of a terminal.

`port_power_kind(model, port)` returns a `PowerKind` for the wired net of a port: `SUPPLY`,
`GROUND`, `PE` or `NONE`. A net of class `pe` is `PE`. A potential of a DC supply is `GROUND` at
0 V and `SUPPLY` otherwise. An AC rail, a potential in no supply, no potential, or two
potentials on one wired net is `NONE`. So is a wired net of exactly two ports. A point-to-point
connection is a wire; only a net of three or more ports is a rail. A PE net stays `PE`. A DC supply declares its 0 V rail (`rails={"24V": ("24", None), "0V": ("0",
None)}`). Without it, the 0 V net gets references, not a ground symbol. `port_power_text(model, port)` gives the text a power symbol prints at a port. A declared rail prints its own name. Else it is the supply's name, else its potential, with the declaring unit's tag where several supplies feed one potential. It is `None` for `GROUND`, `PE` and `NONE` outside a declared rail.
`is_rail_terminal(model, terminal)` is true for a terminal in a group flagged with `rail=`. A declared rail's `PowerKind` follows its conductor, not a supply.
A flagged terminal draws as its power symbol, an unflagged one as a terminal. A pin wired to one, or to another pin on a power net, draws the rail's power symbol. No wire joins two such pins. The terminal table and connection table hold every landing and wire.
A terminal is drawn at the pin it serves, once per page. So is a single-wire contact or a coil on a PLC output channel, with a reference back to its device. A rail symbol faces away from its box: up above a top pin, down below a bottom one.
A terminal with no wire on a page is not drawn there. One wired to nothing is only in the terminal list.

`fransys.derive.wire_rows(model, *, unit=None)` returns the connection table: one `WireRow` per
wire, with `from_`, `to`, `colour`, `cross_section_mm2` and `ends`. The `ends` are the two end
designations joined by one space in a fixed order, the text the connection table and sleeves print. A schematic page prints no wire label.
`fr.write` writes these rows as `<set>-wires.csv`.

`fransys.derive.boundary(model, unit)` returns a unit's interface functions
as a tuple of function ids in id order. Any function kind can be a boundary.

`fransys.derive.FunctionKind` is the enum of a `Function`'s `kind`: `COIL`,
`CONTACT_MAKE`, `TERMINAL`, `CONNECTOR`, `SUPPLY`, and so on. `FunctionKind.carries_energy` is true for `SUPPLY` and `LOAD`, the kinds that may declare an energy direction.

## Rows

`fransys.derive.bom_lines(model, scope=None, *, without=())` returns the parts list, one `BomLine` per
installed, non-external part (by mpn, revision and part), or one line per nested unit when
`scope` is a unit. `scope` narrows what is counted. `None` is the whole model; an item id, that item's subtree; an aspect-node id, what is placed there. A unit id gives that unit's
own items and its directly nested units. And `fransys.derive.TOP_LEVEL` for items with no
unit plus one line per top-level unit. `without=` names items that an item, aspect-node or
whole-model scope leaves out; a unit or `TOP_LEVEL` scope ignores it. `TOP_LEVEL`'s type,
`fransys.derive.TopLevelScope`, is exported only for annotations. A line's `designations` list a
terminal strip once (`-X15`), and its `count` stays the number of terminals.

A BOM line's `designations` sort by a terminal's strip, group and index, any other item by its whole
designation. Every printed list sorts designations in `natural_key` order, so `-K2` sorts before `-K10`.

`fransys.derive.is_cable(model, item)` returns whether `item` is a cable: whether its part
carries a `cable_product` facet (decision model-0108). `fransys.derive.cable_items(model)`
returns every such item, as a `frozenset[Id[Item]]`. Neither reads `item`'s `category` or
its `cable` facet (only the as-installed length). Every cable-selecting function
on this page (`top_level_cables`, `cable_list_rows`) reads
through one of these two, so none disagrees on what a cable is.

`fransys.derive.is_plc_module(model, item)` returns whether `item`'s part has category
`PLC_MODULE`. A rack is an item with at least one such child.

`fransys.derive.plc_tables(model, unit=None)` returns the PLC list as one `PlcTable` per controller or module, in the row order of `plc_channel_rows`.

`fransys.derive.terminal_items(model)` returns every item that carries a `terminal` facet, as a
`frozenset[Id[Item]]`. Select terminals through it, so no script rebuilds the set.

The connector list and the overview list pins by marking in natural order (`1, 2, 10, A1`), and `fn.terminals` follows it. Read pins in the order a row gives them, so no script keeps a second order.

`fransys.derive.harness_wires(model, harness)` returns the `WireRow`s of the wires on the harness's plugs.

`fransys.derive.cable_list_rows(model, unit=None)` returns one `CableListRow` per top-level cable,
or per cable of `unit`, with its product facts. `from_label` is the first end's designation; `to_label` lists the others,
in end order, joined by `, `. An end on a device that prints its connectors as sub-parts names the
connector behind the designation (`+C1-A1-X1`).
`cross_section` is the cross_section text: `""` without a product, the `[words]` `unknown` for `cross_section_mm2 = "unknown"`.
`pairs` is the number of twisted pairs of the cable's product, `None` for a product without pairs,
and `fransys.derive.cores_text(core_count, pairs)` is the Cores cell: `2x2` for two pairs, else the count.

## Designations

`fransys.derive.item_designation(model, item)` renders an item's own printed label, such as
`K1`, or `U1-K1` for one nested inside a board.

`fransys.derive.port_designation(model, port)` renders a port's label: the item's
designation plus the port's name, dash-prefixed like every physical tag (`-K1:13`).

`fransys.derive.reference_designation(model, item)` renders an item's full reference: its
location and its product designation together (`+C1-K1`).

`fransys.derive.reference_targets(model)` gives, per page and frame cell, the reference markers that stand there: each is the marker's id, its `#n` and the ports of its reference group. It is how a check reads a drawn marker back without parsing its text.

`fransys.derive.printed_designation(model, item)` renders an item the way a list prints it:
dash-prefixed, product part only, with no location segment.

Each of these takes further keyword-only options; their docstrings cover the exact rules.

`fransys.derive.item_label(model, item)` takes the item's id and is `item_designation`'s no-raise twin: an item's own
text, or its authoring key joined by `/` when it has none yet.

`fransys.derive.item_of_port(model, port)` returns the item whose function owns `port`, the
lookup `port_designation` itself reads through.

## Ratings

`RatingFrom` says where a rating comes from: `FUNCTION` when the function states it, `PART` when it is the part's.

## A worked example

The design is authored with `fr.design`; every read below runs on `result.model` after the build.
A pin handle such as `housing[1]` has an `.id`; an item is found by its `tag` in
`fr.derive.items(model)`.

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
cable.core(BN, housing[1], loose[1])
cable.core(BK, loose[2], d.add(power_tap, "U1").P1[1])

supply = d.device("G1", "DEMO-PSU-24")
dc = d.dc_supply("main", supply)
x1 = d.terminal_strip("X1", "DEMO-TB-2.5", 1)
fr.series(dc.plus, x1, wire=(BN, 0.75))

result = fr.build(d)  # no document: no layout
model = result.model
ids = {item.tag.text: item.id for item in fr.derive.items(model).values() if item.tag}  # `tag` is a refdef `Level`; `.text` is the printed tag, `K1` without its sign

(unit_id,) = fr.derive.units(model)
release = fr.derive.unit_release(model, unit_id)
assert release.name == "power-tap"

(boundary_function,) = fr.derive.boundary(model, unit_id)
assert fr.derive.functions(model)[boundary_function].kind is fr.derive.FunctionKind.CONNECTOR

assert fr.derive.nodes(model)
assert len(fr.derive.bom_lines(model)) == 4  # connector, cable, supply, terminal
assert len(fr.derive.cable_list_rows(model)) == 1
assert len(fr.derive.contents_rows(fr.derive.top_level_cables(model))) == 1
assert fr.derive.printed_designation(model, ids["X11"]) == "-X11"

```

## Related

- [Rows, columns and printed texts](reading-rows.md): the column and row functions.
- [Records, lookups and ratings](reading-records.md): the records and lookups.
