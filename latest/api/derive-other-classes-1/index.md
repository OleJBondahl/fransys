# Other `fr.derive` names, classes: Aspect – UnitRelease

The `fr.derive` names that no guide page names on its own.

## Classes

### Aspect

```python
class Aspect
```

The tree a level belongs to; the value is its sign.

The first three are on in the shipped scheme; declaration order is the rank tie-break.

### AspectNode

```python
class AspectNode
```

A node in one IEC 81346 aspect tree.

Example: `+C1` is a `LOCATION` node with `label="C1"`; a `PRODUCT` tree node
`-K1` groups the relay example under an enclosure. Guarded by
`validators.structure` (`ASPECT_CROSS_PARENT`); a parent cycle is refused at freeze.

### BoardNetlist

```python
class BoardNetlist
```

A board's parts, footprints and nets: one more Fransys output.

`without_footprint` are the board's descendants with a part whose part carries no
`footprint`: the parts a netlist cannot place, which the query omits from `parts`. An accessory,
which prints its holder's designation, is no part of its own and is never listed.

### BomLine

```python
class BomLine
```

One BOM line, by `Part`, `installed` non-external items only; or one nested unit.

`mpn`/`manufacturer`/`description` are `Part`'s own fields, projected here
so a formatter never looks the part back up. A unit line has `part=None`,
the unit's name in `mpn`, an empty `manufacturer`, and its own `revision`, printed as
`revision_text` (`"1.1"`); `revision` is `""` on every part line. A unit line's
`designations` are per instance: its one root item's designation, else its location
(`"+C1"`), else its root items' (`bom_lines`).
Every designation a line prints carries its sign (`"-K1"`, `"-U2"`, `"-X1:L1:1"`,
`"+C1"`).

### Boundary

```python
class Boundary
```

A function that is part of a unit's interface.

Example: `u.boundary(x1)` in `io_board` makes connector `X1` the board's
interface. One function may be the boundary of several units, for a board
connector that is also its cabinet's external connector.

`name` is the NamedTuple field name the unit's interface gave this function, or None; it is
for the box's name line.

### CableListRow

```python
class CableListRow
```

One top-level cable of the system document's cable list.

`mpn`, `description`, `core_count`, `cross_section` and `length_mm` are `HarnessCable`'s own
facts, `None` where the part or facet is absent. `designation` is the cable's
`printed_designation` (`"-W1"`). Ends are ordered by `cable_end_rank` (a unit member first),
so a cable authored either way round reads the same way round. `from_label` is the first end's
`HarnessEnd.designation`, the text the drawing prints. `to_label` lists every other end's
designation in that order, joined by `", "`. With one end `to_label` is `""`, with none
both are. `cross_section` is the cross_section text: `""` with no product, the `[words]`
"unknown" for a stated unknown, else the decimal. `pairs` is the number of twisted pairs of the product, `None` for a product with none.

### CableRow

```python
class CableRow
```

One core of one cable, both ends.

### Carried

```python
class Carried
```

A required row that stands undrawn for `reason`: a conductor `end` or a function `symbol`.

A kernel value holds no union, so the row is two fields; exactly one is set.

### CarriedReason

```python
class CarriedReason
```

Why a required row stands undrawn on purpose; the finding or ruling that names it follows.

### ChannelScaling

```python
class ChannelScaling
```

The `scaling` facet of a field device, projected so a formatter never looks it up.

### Conductor

```python
class Conductor
```

Realisation: an exactly-two-ended physical connection.

Example: one core of the invented cable `W012` example is
a `Conductor(kind=CORE, carrier=<the cable item>)` between a transmitter's port and
a terminal's `EXTERNAL` port. `a`/`b` are stored in id order; direction is not a
fact.

Net membership lives only in `Net.ports`: a conductor carries
no net of its own. Guarded by `validators.connectivity` and `validators.cables`.

### ConductorEnd

```python
class ConductorEnd
```

One end of a conductor: it leaves `port` and reaches `far`, the conductor's other end.

### ConductorKind

```python
class ConductorKind
```

What physical realisation a `Conductor` is.

Example: a panel wire is `WIRE`; one core of the invented cable `W012` example
is `CORE`; a bridge between two terminals is `BRIDGE`.
`BRIDGE`, `MOUNT` and `BUSBAR` are links: a bridge between terminals,
plug-on contacts, a rack's power bridge.
A link joins its net and is never a wire: it has no `WireFacet`.

### ConnectorPin

```python
class ConnectorPin
```

One pin of a board connector, the net on it and the pin it mates with.

`marking` is the port's name. `net` is the name of the declared net that lists the port,
named as `board_netlist` names its nets; `None` when no declared net lists it. The mate's
pin is the port of equal name on the mated function (a `Mate` carries no pin map).
`ends` are the far ends of every conductor on the pin or its mate, as `far_ends` prints them.

### ConnectorRow

```python
class ConnectorRow
```

One connector of a board, as listed by `connector_rows`.

`designation` and `mate_designation` are `connector_designation`: the connector's own item's
designation, plus `-<label>` when that item carries two or more labelled connector functions
(`-JB1-J1`; a device's connectors print as sub-parts); an item with one never shows it.
`style`, `pincount` and `gender` are
the `connector` facet of the function's template, projected here so a formatter never looks
them up; `gender` is `None` when the part file states none. `mate` is
the connector plugged into this one, `None` when unmated.

### ContentsRow

```python
class ContentsRow
```

One cable of a document's CONTENTS page.

`mpn`, `description`, `core_count`, `cross_section` and `length_mm` are `HarnessCable`'s own
facts, as in `CableListRow`. `designation` is the cable's `printed_designation` (`"-W1"`).
`ends` is every end's `designation` in the cable's end order, joined by an en dash, a blank
end (outside a nested unit) dropped with its dash; unlike `CableListRow` it keeps
every end. It is text, not a tuple, so `cell_text` cannot join it with `CELL_SEPARATOR`.

### CoreListRow

```python
class CoreListRow
```

One line of the core list: a core with its ends, its pair word and its spare mark.

Every text is a field of a `CableRow` or an `OpenCoreRow` or `core_pair_word`; `""` is none.

### DesignationRow

```python
class DesignationRow
```

One line of the tag/designation list (`designation_list`).

### Function

```python
class Function
```

One electrical function of one item: the unit Fransys draws as a symbol.

Example: the relay `-K1` example has a `coil` `Function` drawn on the control
page and a `co_1` `Function` drawn on the power page; both reference the same
`item`. Guarded by `part_conformance` when `template` is set.

### FunctionKind

```python
class FunctionKind
```

What kind of `Function` an item exposes.

Example: the relay `-K1` example has one `COIL` function and `CONTACT_MAKE`/
`CONTACT_CHANGEOVER` functions for its contacts.

### FunctionSymbol

```python
class FunctionSymbol
```

A function the schematic must draw as a symbol.

### HarnessCable

```python
class HarnessCable
```

One cable of a harness with its product facts, cores and ends.

`mpn` and `description` are the cable `Part`'s; `core_count`, `cross_section` and `shielded` are
its `cable_product` facet; `length_mm` is the item's `cable` facet. Each is `None` where the
part or the facet is absent. `designation` is the cable's `printed_designation` (`"-W1"`),
the text the drawing's cable node title prints. `open_cores` are the cable's spares and
one-ended screens (`open_core_rows`), which have no conductor and so are not in `cores`.

### HarnessCore

```python
class HarnessCore
```

One core of a harness cable: the facts of a `CableRow`, plus the label its wire carries.

`label` is the label of the `wire` facet of the core's conductor, `None` when it has none.
`end_a`/`end_b` are `CableRow`'s own -- `cable_rows` itself orients every core of one cable
to run from its one lower-ranked end to its one higher-ranked end
(`cable_end_rank`, a unit member first; `cable_end_owner`), not `Conductor.a`/`.b`'s raw
port-id order, so `end_a` is always the same physical end for every core that lands on it.

### HarnessEnd

```python
class HarnessEnd
```

One item a core lands on: a connector housing, a plain device, or a strip of terminals.

A core that lands on a terminal with a parent lands on that terminal's strip instead:
`item` is the strip and `pins` holds one `HarnessPin` per landed
terminal port, marked by the terminal's own bare designation (`"L1:1"`,
not dashed or strip-prefixed here) rather than a raw port name. `designation` is the item's
`product_designation` for every end: a strip, a connector plug
or a plain device alike, e.g. `"-X1"` unplaced, `"+C1-X1"` or `"+EXT-M1"` placed, never with
a function segment; the same text the terminal list prints and the cable list's
`from_label`/`to_label` repeat. The connector fields (`connector`, `style`, `pincount`,
`gender`) are filled from the `connector` facet of a connector function of the item that a
core lands on, and are `None` for a plain device or a strip alike (a strip is never itself a
`connector`-kind function). Any other end -- a connector or a plain device -- has `item` the
device itself and `pins` one per landed port, marked by the port's own name.

### HarnessLineEnd

```python
class HarnessLineEnd
```

One end of a harness or cable line: `plug` is its connector function, else `ports` fan out.

`branch` is the 1-based n of `-W13.n`. `mates` is the function `fr.mate` joins `plug` to, or
`None` for a fan-out or an unmated plug.

### HarnessPin

```python
class HarnessPin
```

One port of a harness cable's end that a core of that cable lands on.

`marking` is the port's own name, except for a port of a terminal with a parent (its end
is grouped by strip): there it is the terminal's own bare `group:index`
designation (`"L1:1"`), never dashed or strip-prefixed -- the end's
own `designation` already names the strip, dashed (`product_designation`), and every
consumer that draws a pin next to its end joins the two itself, so a dashed, strip-prefixed
marking here would print the strip twice.

### Item

```python
class Item
```

One physical thing.

Example: the invented relay `-K1` example is one `Item` with `part` set to the
relay `Part`; terminal strip `X03` is an `Item` whose four terminals are child
`Item`s via `parent`. `position` is the physical order within the parent (PLC
slot, place on the rail); it is a fact about the build, not a drawing coordinate.
`tag` is the engineer's authored tag; `tag=None` means "number me". The numbered text
lives in `facet.assigned_designation`, never here. `installed=False` keeps it in drawings and
reservations but drops it from the BOM. `unit` is the unit this item belongs to by
membership, not by key or location; `None` is the integrating
script's own wiring. `external=True`: someone else supplies and owns it; an item is
external if it or any parent-chain ancestor is, see `derive.external`. `drawn_with`: the unit whose
document prints a by-others item. Guarded by `part_conformance` and `validators.structure`.

### MateEnd

```python
class MateEnd
```

One end of a mate pair: it leaves `port` and reaches `far`, the pin the mate joins it to.

A mate is no conductor, so it is no `ConductorEnd`; `far_pins.reach` gives both kinds.

### MateRow

```python
class MateRow
```

One `Mate` of the model, at any level: its two CONNECTOR or TERMINAL functions, with texts.

`a` and `b` keep the authored order of `fr.mate`. A designation is the text the connector list
prints for that connector at system level (`connector_designation`).

### Net

```python
class Net
```

Declared intent: a set of ports that are one potential or one signal.

Example: a 24V supply net names the PSU `+` port and every load's supply port.
N-ary; `ports` is a set, stored sorted by id. `potential` names the rail this net
is (`"L1"`, `"24V"`, `"0V"`, `"PE"`); `None` is an ordinary net. It is a fact about
the plant, read by wire-colour rules and ladder discovery.

Guarded by `validators.connectivity` (`NET_UNREALISED`, `NET_SHORTED`,
`NET_POTENTIAL_CONFLICT`).

### NetClass

```python
class NetClass
```

What kind of potential or signal a `Net` carries.

Example: a 24V supply rail is `POWER`; a 4-20mA transmitter loop is `SIGNAL`.

### NetlistNet

```python
class NetlistNet
```

One net of a `board_netlist`, by the pins it joins.

### NetlistPart

```python
class NetlistPart
```

One placed part on a `board_netlist` (connectivity.md: the board's netlist replaces SKiDL).

`installed` is the item's own flag: a part not installed stays listed, and the output
decides what to do with it.

### OpenCoreRow

```python
class OpenCoreRow
```

One open core of one cable: the facts of a `CableRow`, with at most one end.

`at` is the port the one end lands on, `None` when it lands nowhere; `at_designation` is its
printed designation, `""` for none. `spare` is false for a screen (an `SH` core), true for
any other open core.

### PartFunctionRow

```python
class PartFunctionRow
```

One function a part declares, with the rating it has.

A part with no function template has one row: `template` is `None`, `name` is `""`, `kind` is
`None`, and `rating` is the part's own. Otherwise `rating` is the template's, else
the part's. `rating_from` says which (a `RatingFrom`, `None` with no rating) and
`rating_origin` is where that rating was authored. `operating` is the template's operating envelope, `None`
with none. `signal` is the elecdef `Signal` of a PLC channel or `signal` function, else `None`.

### PhysicalNet

```python
class PhysicalNet
```

One physical net: a maximal set of ports joined by real connectivity.

Distinct from `vocab.connectivity.Net`, which is declared intent. `ports` is sorted
by id, so two closures over the same physical wiring compare equal regardless of
which port the union-find happened to visit first.

Attributes:
    ports: The net's ports, sorted by id.

### Placement

```python
class Placement
```

An item occupying an aspect node; at most one per item per aspect.

Example: the relay example's `Item` is placed at product node `-K1` and location
node `+C1` (two `Placement`s, different aspects). Guarded by
`validators.structure` (`PLACEMENT_DUPLICATE`).

### PlcChannelRow

```python
class PlcChannelRow
```

One pin of a PLC channel.

`pin` is its printed designation (`-A2:5`), `channel_name` the
channel's own number, `wired_to` the printed far ends at that port joined with `CELL_SEPARATOR`
(`None` for none). The device fields, `signal_name` and `description` are `None` for an unbound channel.

### PlcRackChannel

```python
class PlcRackChannel
```

One channel of a rack module, bound or spare.

`label` is the raw name of its first pin in natural order, the text the drawing prints.
The field fields are `None` for a spare channel, as in `PlcChannelRow`; `scaling` is also
`None` when the requesting function carries no `scaling` facet. `signal_name` is the bound
device's request name, else a spare's own name. `routing` and `configured` are its `plc_request`
settings (`None` and `True` when it has none).

### PlcRackModule

```python
class PlcRackModule
```

One PLC module of a rack with its channels, for an output that walks the rack in order.

`mpn` and `description` are the `Part`'s, projected as `BomLine` does; `catalogue_description` is
its maker's wording, `None` when it has none. `position` is the item's own `position`, `None`
when it was never authored.

### PlcTable

```python
class PlcTable
```

One table of the PLC list: the channels of one controller or module.

`item` carries the channels, `designation` is its printed designation, the table's heading;
`rows` are its `PlcChannelRow`s in list order, never empty.

### Port

```python
class Port
```

A connection point on a `Function`.

Example: the coil `Function` of the relay example has ports `A1` and `A2`.
Guarded by `part_conformance` when `template` is set. `marking` is the part's own
pin marking: `None` means "print the port's name", `""`
means "print nothing", any other string is printed as given. `source_row` is the
part's stated wiring row for the pin, copied from its template, or `None`.

### PowerKind

```python
class PowerKind
```

What a physical net is on the drawing: a supply, ground, protective earth or none.

Example: a declared 24 V DC rail is `SUPPLY`, its 0 V rail `GROUND`, a net of class `PE`
is `PE`, an AC rail or a net in no supply is `NONE`.

### RatingFrom

```python
class RatingFrom
```

Which record states a function's rating: its template (`FUNCTION`) or its part (`PART`).

### SupplySystem

```python
class SupplySystem
```

A named supply with its rails, a plant fact beside `Net`.

Example: `SupplySystem(name="400V", current=Current.AC, rails=...)` holds rails `L1`,
`L2`, `L3` and `N`, each named as `Net.potential` names it. Protective earth is not a
supplied rail: a rail carried by a `PE`-class net is earth, at 0 V to earth in every supply.
`unit` is the unit that declares it, as `Item.unit` is; `pins` are the ports its call puts
its rails on, sorted by id (RATINGS-3 R6).
Not a `Part`, not an `Item`: it has no designation and no place.

### TerminalRow

```python
class TerminalRow
```

One terminal of a strip's connection list.

An unused terminal has empty `internal`/`external` tuples; bridged terminals share one
`bridged_run` number. `internal_ends` and `external_ends`
are the rendered far-end port designations of those conductors, aligned index for index
with `internal` and `external`: `internal_ends[i]` is where `internal[i]` goes. After those come
the open cores landing there (`-W1 GY spare`), which have no conductor. Given a
`context` location, `terminal_rows` prints an end outside it with its location path in
front (`+EXT-M1:U1`) and one inside it short (`-B12:2/T1`).

### TopLevelScope

```python
class TopLevelScope
```

The type of `TOP_LEVEL`: a `bom_lines` scope distinct from `None` and every `Id[...]`.

### Unit

```python
class Unit
```

One instance of a released, independently-built component.

Example: `io_board` instantiates one `Unit` per call, all pointing at the one
`UnitRelease` for `demo-io-board`, so a cabinet holding two boards has two `Unit`
records and one release. `release` carries the name, version, revision, interface,
title and number. `parent` is the unit this instance sits in; a subtree is the
unit and every unit whose `parent` chain reaches it. A parent cycle is refused at freeze.
`release`'s own `interface` is now checked at release
(`INTERFACE_NOT_BUMPED`). `tag` is the instance's written tag (`U1`),
`None` to be numbered; `derive.unit_tag` reads the tag. `from_release` marks an instance whose
interior its own release prints (`d.add(fn, tag, from_release=True)`); `derive.printed_by_release`
reads it, and the system document shows the unit as its boundary only.

### UnitRelease

```python
class UnitRelease
```

A released, independently-built component: a product as a part is.

Example: `UnitRelease(name="demo-io-board", version=1, revision=3, interface="7",
title="Relay interface board", number="SKX-RIB-2")` is one record however many `Unit`s
instantiate it; its instances are placements, as items are. Its key is `("unit_release",
name, str(version), str(revision))`, so two releases that differ in another field conflict.
`version` and `revision` are ints of 1 or more (`release_version`), printed as
`derive.revision_text` (`1.3`). `interface` is the boundary's version, bumped by hand and
checked at release against every other revision of the name (`INTERFACE_NOT_BUMPED`).
`title` and `number` are the unit's own; both default to `""`. Read through `derive.unit_release`.
