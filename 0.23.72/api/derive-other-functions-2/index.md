# Other `fr.derive` names, functions: list_pdf_columns – units

The `fr.derive` names that no guide page names on its own.

## Functions

### list_pdf_columns

```python
def list_pdf_columns(model: Model, name: str) -> tuple[str, ...]
```

The row fields the PDF of list `name` prints (`pdf_columns`); raises when it has none.

### list_pdf_heading

```python
def list_pdf_heading(model: Model, name: str, field: str) -> str
```

The PDF heading of `field` in list `name`: the `[words]` text of its `pdf` key.

### mates

```python
def mates(model: Model) -> tuple[MateRow, ...]
```

One `MateRow` per mate in `model`, sorted by `(a_designation, b_designation)`.

A mate joins two connector or terminal functions, kept in id order (a mate has no direction). A
mate on a board and one between a plug and a unit's interface connector both appear, where
`connector_rows` covers board connectors only. Each designation is the text the connector list
prints at system level. Reach an item through the function.

Raises:
    SchemaError: a mated function is not of `model`, or its item has no designation.

### natural_key

```python
def natural_key(text: str, *, case_sensitive: bool=True) -> NaturalKey
```

A sort key: digit runs by value, text runs as text, numbers first, then the raw text.

### net_of

```python
def net_of(model: Model, port: Id[Port]) -> PhysicalNet | None
```

The `PhysicalNet` containing `port`, or `None` if `port` is not a port of `model`.

Args:
    model: The model to read.
    port: The port whose physical net is looked up.

Returns:
    `port`'s `PhysicalNet`, or `None` when `port` is not a port of `model`.

### no_conductor_at

```python
def no_conductor_at(model: Model, port: Id[Port]) -> bool
```

Whether no conductor (wire, bridge, cable core or link) ends at `port`.

Unlike `unconnected_ports`, a mate or a declared net does not count.

### node_designation

```python
def node_designation(model: Model, node: Id[AspectNode]) -> str
```

Render an aspect node's signed path, root to leaf (`+C1`, nested `+ER+C1`, a group `=G1`).

The node's own aspect gives the sign, repeated at every level: for a location, exactly the
segment `location_designation` renders for an item placed at `node`. `scope_path` calls it too,
so a title block's scope cell prints the same full path (`+R+S1`).

### open_core_rows

```python
def open_core_rows(model: Model, cable: Id[Item], *, unit: Id[Unit] | None=None) -> tuple[OpenCoreRow, ...]
```

One `OpenCoreRow` per open core of `cable`, by core number.

Args:
    model: The frozen model to read.
    cable: The cable item whose spares and one-ended screens to list.
    unit: The unit whose own document draws the cable, keyword-only; `None` is the whole model.

Returns:
    The rows, sorted by core number; `()` for a cable with none.

Raises:
    SchemaError: `cable` is no item, or `unit` is no unit of `model`.

### placements

```python
def placements(model: HasTables) -> frozendict[Id[Placement], Placement]
```

Return every `Placement` in `model`, by id.

Args:
    model: The model to read.

Returns:
    Every `Placement` in `model`, keyed by id; the model's own table, so nothing is
    copied. Empty when the model holds none.

### plc_channel_rows

```python
def plc_channel_rows(model: Model, *, unit: Id[Unit] | None=None, context: Id[AspectNode] | None=None) -> tuple[PlcChannelRow, ...]
```

One `PlcChannelRow` per pin of each PLC channel `Function`, in the PLC list's table order.

The order is `plc_channel_key`: controllers by designation, each one's own channels
then its modules in rack order, last the channels on items in no rack. `wired_to` is the far
end of every conductor at that pin's port. `unit` keeps only channels of that unit;
`context` is the location node the list is printed for, ignored once `unit` has one.

Raises:
    SchemaError: a module or device has no designation, or `unit` is no unit of `model`.

### plc_rack_modules

```python
def plc_rack_modules(model: Model, rack: Id[Item], *, unit: Id[Unit] | None=None) -> tuple[PlcRackModule, ...]
```

One `PlcRackModule` per PLC module of `rack`, in physical rack order.

The modules are the children of `rack` by `parent` whose `Part` has category `PLC_MODULE`; a
module with no channel (a coupler, an end module) has `channels=()`. They order by `position`
(integers ascending, `None` last), then the module's own tag in natural order
(`plc_module_key`), the order `allocate_plc` serves them in; `installed` is ignored. A module's
channels are the functions whose template carries a `plc_channel`, bound or spare, ordered by
`plc_channel_tie`. The field device is read as `plc_channel_rows` reads it; `scaling` is the
`scaling` facet of the function that requests the channel: the bound device's, else the channel's own.

`unit` prints the designations as that unit's own document does; `None` the full form.

Raises:
    SchemaError: `rack` is not an item of `model`, or a module or device has no designation.

### plc_tables

```python
def plc_tables(model: Model, *, unit: Id[Unit] | None=None, context: Id[AspectNode] | None=None) -> tuple[PlcTable, ...]
```

The rows of `plc_channel_rows`, one `PlcTable` per carrying item, in the same order.

A controller's own channels form its table, then each module's follow in rack order; the
items in no rack come last, one table each. An item with no channel has no table.
`unit` and `context` are `plc_channel_rows`'s.

Raises:
    SchemaError: as `plc_channel_rows`.

### port_designation

```python
def port_designation(model: Model, port: Id[Port], *, unit: Id[Unit] | None=None) -> str
```

Render `port` as its item's designation and its name (`-K1:13`), always dash-prefixed.

A terminal's port drops its name (`terminal_text`); a connector pin reads `-U2-X1:1`;
a port with no name drops it.

Args:
    model: The frozen model to read.
    port: The port to render.
    unit: The unit whose own document is printed; `None` renders the whole-model form.

Raises:
    SchemaError: `port` is not of `model`, or its item (a terminal's parent too) has none.

### port_is_unused

```python
def port_is_unused(model: Model, port: Id[Port]) -> bool
```

Whether no conductor (wire, bridge, cable core or link) ends at `port` and no net has it.

A mate does not count. This is the one test of an unused port; a function is unused when all
its ports are (`function_is_unused`).

### port_potential_current

```python
def port_potential_current(model: Model, port: Id[Port]) -> Current | None
```

The current, AC or DC, of the supply behind `port_potential_rank`'s potential.

`None` when the port has no rank, and for protective earth, which belongs to no supply.

### port_potential_rank

```python
def port_potential_rank(model: Model, port: Id[Port]) -> int | None
```

The rank of the potential `port` carries in service: smaller is drawn higher up, else `None`.

The order comes from the supply's declared facts, never from a rail's name: AC rails with a
phase, by phase; DC rails above 0 V, highest first; the AC rail at 0 V; the DC rail at 0 V;
DC rails below 0 V, highest first; protective earth last. Equal facts tie by potential
text, since declaration order is no model fact (models differing only in it are equal).
A port takes its own declared net's potential, else what the rail closure reaches through
conductors, mates, conductive and switched links (`port_rails`), so a pin behind a contact
keeps its rank. Reached from two rails (a changeover between two sources), it takes the lower
rank. A net potential that no supply declares gives `None`. Power-symbol eligibility is a
separate question that keeps the physical net.

### port_power_kind

```python
def port_power_kind(model: Model, port: Id[Port]) -> PowerKind
```

The `PowerKind` of the wire piece of `port`; `NONE` when `port` is not in `model`.

A load pin wired to a 24 V terminal gets the kind of that net though no `Net` lists it; a pin
only a bridge joins to the rail gets none. Cost: O(1) once per model digest, like `port_rails`.

### port_power_text

```python
def port_power_text(model: Model, port: Id[Port]) -> str | None
```

The text the power symbol at `port` prints: the text of its physical net as `power_text` prints it at `port`, else `None`.

A load pin wired to a 24 V terminal prints that net's text. Cost: O(1) once per model digest.

### port_rails

```python
def port_rails(model: Model, port: Id[Port]) -> frozenset[str]
```

The rails `port` carries: the empty set for a port that carries none or is not in `model`.

A rail is a potential some `SupplySystem` declares and a declared `Net` carries. Each spreads
from its nets' ports through conductors, mates, `conductive` and `switched` links (contacts
counted closed) but never enters a net carrying another rail. A changeover's common reached
from two rails carries both. Only structure is read, never a port name. Which rails stand at
once: `rail_pairs`. Cached on `model.digest`.

Args:
    model: The model to read.
    port: The port whose rails are looked up.

Returns:
    The names of the rails `port` carries.

### ports

```python
def ports(model: HasTables) -> frozendict[Id[Port], Port]
```

Return every `Port` in `model`, by id.

Args:
    model: The model to read.

Returns:
    Every `Port` in `model`, keyed by id; the model's own table, so nothing is
    copied. Empty when the model holds none.

### power_kind

```python
def power_kind(model: Model, net: Id[Net]) -> PowerKind
```

The `PowerKind` of declared `net`, read from its physical net, never from its name.

A physical net holding a net of class `PE` is `PE`, supplied or not. Otherwise its one potential is
looked up in the supplies: a DC rail above or below 0 V is `SUPPLY`, a DC rail at 0 V is
`GROUND`. An AC rail, a potential in no supply, no potential, or two potentials on one
physical net are `NONE`, as is a net whose ports fall in physical nets of different kinds.
A wire piece of two ports, links counted and bridges never, is `NONE` whatever its
potential: a wire, not a rail; it keeps the potential.
A DC supply that declares no 0 V rail leaves its 0 V net `NONE`: declare it.

Raises:
    KeyError: `net` is not a declared `Net` of `model`.

### power_text

```python
def power_text(model: Model, net: Id[Net]) -> str | None
```

The text a power symbol of declared `net` prints, or `None` when it prints none.

`SUPPLY` prints `Net.name`, else `Net.potential`, with the nearest protective device's tag (`24V -F2`).
Where the reading scope of the net's first port is fed that potential by two or more unbonded supplies, the
symbol adds the tag of the declaring unit (`24V -U1`), and `GROUND` prints it too (`GND -U1`, R2589).
Otherwise `GROUND`, `PE` and `NONE` print none.

### printed_designation

```python
def printed_designation(model: Model, item: Id[Item], *, unit: Id[Unit] | None=None, held_switches: bool=True) -> str
```

Render `item` as a list prints it: behind its product-aspect sign (`-K1`, `-X1:L1:1`).

Args:
    model: The frozen model to read.
    item: The item to render.
    unit: The unit whose own document is printed; `None`: whole model.
    held_switches: as `item_designation`.

Returns:
    `item`'s printed designation, dash-prefixed.

Raises:
    SchemaError: as `item_designation`.

### rail_source_unit

```python
def rail_source_unit(model: Model, port: Id[Port]) -> Id[Unit] | None
```

The unit declaring the supply `port`'s potential comes from, where a set that draws it has two or more unbonded supplies of it, else `None`.

Two supplies are bonded when their pins' physical nets are one. A port that two supplies reach has no one source: `None`.
The text a power symbol prints (`power_text`) and the join class of a ground symbol both read it, never a printed text.
Cost: O(1) once per model digest.

### reading_cables

```python
def reading_cables(model: Model, unit: Id[Unit] | None) -> tuple[HarnessCable, ...]
```

The cables one reading draws: `unit`'s own, or the top-level ones when `unit` is None.

The one home of that choice, so no output or layout step repeats it.

### reference_designation

```python
def reference_designation(model: Model, item: Id[Item], *, unit: Id[Unit] | None=None) -> str
```

Render `item`'s full IEC 81346 reference: `=A1+C1-K1`, and `=A1-X1:L1:1` for a terminal.

Own placements give the `=`/`+` labels (`reference_leaves`), then the product part, as printed.

Args:
    model: The frozen model to read.
    item: The item to render.
    unit: The unit whose own document is printed: keeps its own nodes. `None`: whole model.

Returns:
    `item`'s full IEC 81346 reference.

Raises:
    SchemaError: as `item_designation`.

### reference_targets

```python
def reference_targets(model: Model) -> Mapping[tuple[Id[Page], tuple[int, str]], tuple[tuple[Id[LinkMarker], int, frozenset[Id[Port]], str], ...]]
```

Each reference marker's stored `(column, row letter)` on its page, to the candidate ends standing there.

A candidate end is the marker's id, its `#n`, the ports of its whole reference group and the text its box
draws, so a reader who finds a drawn marker by page, cell
and text knows which markers are the same reference.
Page numbers restart per drawing set, so the key is the page's id, never a printed `#n`.

### release_order

```python
def release_order(version: int, revision: int) -> ReleaseOrder
```

`(version, revision)`: the ONE order of unit releases and of history entries.

The plain pair of two ints, never the printed text: `(1, 9) < (1, 10) < (2, 1)`, where the
text `"1.10"` would sort before `"1.9"`. Every later pin-source and previous-release
selection calls this function and never compares revisions again.

### revision_history

```python
def revision_history(model: Model, release: Id[UnitRelease] | None=None) -> tuple[Revision, ...]
```

Every `Revision` of `release`, in date order, then version and revision order.

`release=None` selects the project's own history: every entry with `Revision.release is None`.
Every instance of a release shares the release's history. "Revision order" sorts by the ints
`(version, revision)`, so revision 2 sorts before revision 10.

Raises:
    SchemaError: `release` is not `None` and names no `UnitRelease` of `model`.

### subtree

```python
def subtree(model: Model, node: Id[AspectNode]) -> tuple[Id[AspectNode], ...]
```

Every descendant of `node` by `AspectNode.parent`, `node` excluded, sorted by id.

Follows `parent` whatever the aspect (`ASPECT_CROSS_PARENT` is the validator's) and is
cycle-safe.

Args:
    model: The model to read.
    node: The aspect node whose descendants are listed.

Returns:
    Every descendant's id, sorted.

Raises:
    SchemaError: `node` is not an aspect node of `model`.

### supply_systems

```python
def supply_systems(model: HasTables) -> frozendict[Id[SupplySystem], SupplySystem]
```

Return every `SupplySystem` in `model`, by id.

Args:
    model: The model to read.

Returns:
    Every `SupplySystem` in `model`, keyed by id; the model's own table, so nothing
    is copied. Empty when the model holds none.

### takes_energy

```python
def takes_energy(model: Model, function: Id[Function]) -> bool
```

Whether `function` takes energy in: its role's `energy` (a load, actuator, coil or `in`).

An energy-in function (a load, a motor, a coil, or a supply declared `energy = in`) sits above
an energy-out one.

### terminal_items

```python
def terminal_items(model: Model) -> frozenset[Id[Item]]
```

Every item that carries a `terminal` facet, built once per model digest.

### terminal_rows

```python
def terminal_rows(model: Model, strip: Id[Item] | None=None, *, unit: Id[Unit] | None=None, context: Id[AspectNode] | None=None) -> tuple[TerminalRow, ...]
```

One `TerminalRow` per terminal of `strip`, or of every strip of the scope with `strip=None`.

Strips are `terminal_strips`, or the `unit_strips` of `unit`; the terminals of a strip are in
`order.terminals_in_order`.

Args:
    model: The model to read.
    strip: The terminal strip item whose rows are built; `None` is every strip of the scope.
    unit: The unit whose own document prints the list, keyword-only; `None` for none.
    context: The location node the list prints for, keyword-only; ignored once `unit` has one.

Raises:
    SchemaError: `strip` is not an item of `model`, or a far end's item has no designation.

### top_level_cables

```python
def top_level_cables(model: Model) -> tuple[HarnessCable, ...]
```

Every cable item with no unit, harness cables included, as `HarnessCable`.

Selected as `cable_list_rows` selects (`_top_level_cable_ids`): every cable item
(`is_cable`) with `unit=None`, a cable inside a harness included. Built by
`_cable_facts`, as in `harness_cables`. Sorted by `(designation, id)`.

Args:
    model: The frozen model to read.

Returns:
    Every top-level cable (`unit=None`), sorted by `(designation, id)`.

Raises:
    SchemaError: a cable, or an item one of its cores lands on, has no designation.

### unconnected_ports

```python
def unconnected_ports(model: Model) -> tuple[Id[Port], ...]
```

Every port whose physical net is a singleton, in id order (`physical_nets` is sorted).

A conductor, a `conductive` link or a `Mate` reaching a port connects it; a declared
`Net` does not, deliberately unlike `FUNCTION_HALF_CONNECTED`, which is about authoring intent.

Args:
    model: The model to read.

Returns:
    Every port with no other port on its physical net, sorted.

### unit_boards

```python
def unit_boards(model: Model, unit: Id[Unit]) -> tuple[Id[Item], ...]
```

The boards `unit` owns directly, in designation order, never a nested unit's.

### unit_cables

```python
def unit_cables(model: Model, unit: Id[Unit]) -> tuple[HarnessCable, ...]
```

Every cable item that belongs to `unit` itself, as `HarnessCable`.

Cables whose own `Item.unit` is `unit`, not a nested unit's, read unit-relative:
an end outside a NESTED `unit` has `designation == ""`.

Args:
    model: The frozen model to read.
    unit: The unit whose own cables to list.

Returns:
    Every cable whose `Item.unit` is `unit`, sorted by `(designation, id)`.

Raises:
    SchemaError: `unit` is not a unit, or a cable or core end has no designation.

### unit_location

```python
def unit_location(model: Model, unit: Id[Unit]) -> Id[AspectNode] | None
```

The location node `unit` is placed at: its root items' location, else their common ancestor.

The roots are `unit_own_roots` (external items left out), each
read at its `effective_placement` in the location aspect. One
location for all of them is that node; several are their nearest common ancestor in the
location tree; `None` when no root is placed or the roots' locations share no ancestor.
The context every list of a unit document prints its ends against.

### unit_release

```python
def unit_release(model: Model, unit: Id[Unit]) -> UnitRelease
```

The `UnitRelease` record `unit` is an instance of, the one reader of its release facts.

Raises:
    SchemaError: `unit` names no `Unit` of `model`.

### unit_releases

```python
def unit_releases(model: HasTables) -> frozendict[Id[UnitRelease], UnitRelease]
```

Return every `UnitRelease` in `model`, by id.

Args:
    model: The model to read.

Returns:
    Every `UnitRelease` in `model`, keyed by id; the model's own table, so nothing is
    copied. Empty when the model holds none.

### unit_strips

```python
def unit_strips(model: Model, unit: Id[Unit]) -> tuple[Id[Item], ...]
```

The terminal strips `unit` owns directly, in designation order, never a nested unit's.

### units

```python
def units(model: HasTables) -> frozendict[Id[Unit], Unit]
```

Return every `Unit` in `model`, by id.

Args:
    model: The model to read.

Returns:
    Every `Unit` in `model`, keyed by id; the model's own table, so nothing is
    copied. Empty when the model holds none.
