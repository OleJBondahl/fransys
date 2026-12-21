# Other `fr.derive` names, functions

The `fr.derive` names that no guide page names on its own.

## Functions

### aspect_nodes

```python title="Signature"
def aspect_nodes(model: HasTables) -> frozendict[Id[AspectNode], AspectNode]
```

Return every `AspectNode` in `model`, by id.

Args:
    model: The model to read.

Returns:
    Every `AspectNode` in `model`, keyed by id; the model's own table, so nothing is
    copied. Empty when the model holds none.

### board_netlist

```python title="Signature"
def board_netlist(model: Model, board: Id[Item]) -> BoardNetlist
```

`board`'s parts, footprints and nets as one `BoardNetlist`.

Parts are the footprinted descendants of `board`. Nets join its internal conductors and its
declared nets, never `Mate`s; part designations are relative to `board`.

Args:
    model: The model to read.
    board: The item whose netlist is built.

Returns:
    A `BoardNetlist` (defined in `derive.rows`) for `board`.

Raises:
    SchemaError: `board` is not an item of `model`, or it or a listed item has no designation.

### boards

```python title="Signature"
def boards(model: Model) -> tuple[Id[Item], ...]
```

Every item whose `Part` carries a `pcb` facet, in designation order.

`PcbFacet.subject` is a `Part`, not an item: an item is a board when its own `part` is one
that carries the facet. Shared by `fransys`'s export enumeration
and the pdf document contents, so the two never disagree about what a board is.

Args:
    model: The model to read.

Returns:
    Every board item's id, by natural designation, then authoring key.

### bom_lines

```python title="Signature"
def bom_lines(model: Model, scope: Id[Item] | Id[AspectNode] | Id[Unit] | TopLevelScope | None=None, *, without: Collection[Id[Item]]=()) -> tuple[BomLine, ...]
```

One `BomLine` per `Part` of an installed, not external item, by `(mpn, revision, part)`.

An item with no `part` has no line; a crimp contact part has one, counted per used pin.
`designations` are `printed_designation`s; `revision` is `""` on a part line. `scope` narrows:

- `None` (default): every installed item of the model, no unit lines.
- `Id[Item]`: that item and its descendants; `Id[AspectNode]`: the items at or below it.
- `Id[Unit]`: its own items and a `part=None` line per nested unit; its sole root prints none.
- `TOP_LEVEL`: items with no unit, plus one line per top-level unit, the same way.
- `without`: items the `None`, item and node scopes leave out (a document's undrawn harness).

Raises:
    SchemaError: `scope` is none of the above kinds, names a unit the model does not hold,
        or a counted item has no designation.

### boundary

```python title="Signature"
def boundary(model: HasTables, unit: Id[Unit]) -> tuple[Id[Function], ...]
```

The functions that are part of `unit`'s interface, by authoring key (`order.functions_by_authoring_key`).

One function may be `unit`'s boundary through more than one `Boundary` record; it is
listed once.

Raises:
    SchemaError: `unit` is not a unit of `model`.

### cable_items

```python title="Signature"
def cable_items(model: HasTables) -> frozenset[Id[Item]]
```

Every item whose part carries a `cable_product` facet, built once per digest.

The one selection rule behind `is_cable`: an item is in this set exactly when its `Item.part`
is one of the parts a `CableProductFacet` names as `subject`. Reads nothing else -- not
`category`, not the item's own `CableFacet` (installed length only).

Args:
    model: The model to read.

Returns:
    Every item id whose part carries a `cable_product` facet.

### cable_rows

```python title="Signature"
def cable_rows(model: Model, cable: Id[Item], *, unit: Id[Unit] | None=None) -> tuple[CableRow, ...]
```

One `CableRow` per core of `cable`, sorted by `(core.index, conductor id)`.

Cores are the `core`-kind conductors naming `cable` as `carrier`; the colour is `conductor_colour`'s.

Args:
    model: The frozen model to read.
    cable: The cable item whose cores to list.
    unit: The unit whose own document draws the cable, keyword-only; `None` is the whole model.

Returns:
    One `CableRow` per core of `cable`, sorted.

Raises:
    SchemaError: `cable` is no item, an end has no designation, or `unit` is no unit of `model`.

### conductors

```python title="Signature"
def conductors(model: HasTables) -> frozendict[Id[Conductor], Conductor]
```

Return every `Conductor` in `model`, by id.

Args:
    model: The model to read.

Returns:
    Every `Conductor` in `model`, keyed by id; the model's own table, so nothing is
    copied. Empty when the model holds none.

### connector_rows

```python title="Signature"
def connector_rows(model: Model, board: Id[Item] | None=None, *, unit: Id[Unit] | None=None, context: Id[AspectNode] | None=None, design: bool=False) -> tuple[ConnectorRow, ...]
```

One `ConnectorRow` per connector of `board`, or of every board of the scope (`boards`, `unit_boards`) with `None`.

A connector is a `connector`-kind `Function` of `board` or a descendant whose template carries a
`connector` facet. `designation` is `connector_designation`: the item's own, or
`<item designation>-<label>` for an item with two or more connector functions. Rows sort by
`(designation, connector id)`. A pin's `net` the declared net listing its port. `pins` sort by
marking, digits first by value. `context` (default `None`, full paths) is the location the list
prints against. `unit` is the unit whose document prints it: inside it reads unit-relative, and `context` is ignored once `unit` has one.
`design` is true for a unit design set: an end outside `unit` prints empty.

Raises:
    SchemaError: `board` is not an item of `model`, or an item shown has no designation.

### contents_rows

```python title="Signature"
def contents_rows(cables: tuple[HarnessCable, ...]) -> tuple[ContentsRow, ...]
```

One `ContentsRow` per cable, in the order given.

Pure reshaping of `HarnessCable`s a caller already built (`harness_cables_for`,
`top_level_cables`, `unit_cables`): no `Model` parameter, no re-sort -- the caller's own
order, already sorted where it needs to be, is kept. `ends` is every end's `designation`,
blanks dropped, joined by an en dash (moved here verbatim from pdf's own
copy).

Args:
    cables: The `HarnessCable`s to reshape, in the order to keep.

Returns:
    One `ContentsRow` per cable, same order, same length.

### designation_list

```python title="Signature"
def designation_list(model: Model, *, unit: Id[Unit] | None=None, design: bool=False) -> tuple[DesignationRow, ...]
```

One `DesignationRow` per `Item`, terminals included, sorted by `(designation, description, authoring key)`.

`designation` is `printed_designation`; `reference` is `reference_designation`, empty with `design`; an accessory has no row.

Args:
    model: The frozen model to read.
    unit: Keep only rows of this unit, keyword-only; its sole root has no row.
    design: True for a unit design set, keyword-only.

Returns:
    One `DesignationRow` per item, sorted by `(designation, description, authoring key)`.

Raises:
    SchemaError: an item has no designation, or `unit` names no unit of `model`.

### effective_placement

```python title="Signature"
def effective_placement(model: Model, item: Id[Item], aspect: Aspect) -> Id[AspectNode] | None
```

`item`'s own placement in `aspect`, else its nearest placed ancestor's, else `None`.

Walks `Item.parent`, cycle-safe; a tie in one aspect resolves to the smallest placement id.

Args:
    model: The model to read.
    item: The item whose effective placement is looked up.
    aspect: The aspect the placement is read in.

Returns:
    The `AspectNode` id of the own or inherited placement, or `None` when there is none.

Raises:
    SchemaError: `item` is not an item of `model`.

### functions

```python title="Signature"
def functions(model: HasTables) -> frozendict[Id[Function], Function]
```

Return every `Function` in `model`, by id.

Args:
    model: The model to read.

Returns:
    Every `Function` in `model`, keyed by id; the model's own table, so nothing is
    copied. Empty when the model holds none.

### harness_wires

```python title="Signature"
def harness_wires(model: Model, harness: Id[Item]) -> tuple[WireRow, ...]
```

One `WireRow` per wire whose ends sit on the plugs of `harness`.

The rows are the connection table's own: ends, colour, cross-section and printed label.
A wire on no harness, or on two, is left out.

Args:
    model: The frozen model to read.
    harness: The item whose wires to list.

Returns:
    The harness's wires, sorted by `(from_, to, conductor)`.

Raises:
    SchemaError: `harness` is not an item.

### item_designation

```python title="Signature"
def item_designation(model: Model, item: Id[Item], *, relative_to: Id[Item] | None=None, unit: Id[Unit] | None=None, held_switches: bool=True) -> str
```

Render `item`'s label: a terminal's `group:index`, else its text, behind its chain (`A1-K1`).

Args:
    model: The frozen model to read.
    item: The item to render.
    relative_to: An enclosing board: drops it and every ancestor outside it; `None` keeps all.
    unit: The unit whose own document is printed; drops its root's tag. `None`: whole model.
    held_switches: as `takes_parents_designation`.

Returns:
    `item`'s printed label; an accessory's is its holder's.

Raises:
    SchemaError: `designation_refusal` of the same arguments is not `None`.

### item_location

```python title="Signature"
def item_location(model: Model, item: Id[Item]) -> Id[AspectNode] | None
```

The `LOCATION` node `item` is placed at, own or inherited; `None` if it has none.

`effective_placement` in the `LOCATION` aspect. A unit's list document with no location of its
own reads its strip's or board's here.

Args:
    model: The model to read.
    item: The item whose location is looked up.

Returns:
    The `LOCATION` `AspectNode` id, own or inherited, or `None` when there is none.

Raises:
    SchemaError: `item` is not an item of `model`.

### items

```python title="Signature"
def items(model: HasTables) -> frozendict[Id[Item], Item]
```

Return every `Item` in `model`, by id.

Args:
    model: The model to read.

Returns:
    Every `Item` in `model`, keyed by id; the model's own table, so nothing is
    copied. Empty when the model holds none.

### net_of

```python title="Signature"
def net_of(model: Model, port: Id[Terminal]) -> PhysicalNet | None
```

The `PhysicalNet` containing `port`, or `None` if `port` is not a port of `model`.

Args:
    model: The model to read.
    port: The port whose physical net is looked up.

Returns:
    `port`'s `PhysicalNet`, or `None` when `port` is not a port of `model`.

### placements

```python title="Signature"
def placements(model: HasTables) -> frozendict[Id[Placement], Placement]
```

Return every `Placement` in `model`, by id.

Args:
    model: The model to read.

Returns:
    Every `Placement` in `model`, keyed by id; the model's own table, so nothing is
    copied. Empty when the model holds none.

### plc_channel_rows

```python title="Signature"
def plc_channel_rows(model: Model, *, unit: Id[Unit] | None=None, context: Id[AspectNode] | None=None, design: bool=False) -> tuple[PlcChannelRow, ...]
```

One `PlcChannelRow` per pin of each PLC channel `Function`, in the PLC list's table order.

The order is `plc_channel_key`: controllers by designation, each one's own channels
then its modules in rack order, last the channels on items in no rack. `wired_to` is the far
end of every conductor at that pin's port. `unit` keeps only channels of that unit;
`context` is the location node the list is printed for, ignored once `unit` has one.
`design` (a unit design set) leaves out every end and device outside `unit`.

Raises:
    SchemaError: a module or device has no designation, or `unit` is no unit of `model`.

### port_designation

```python title="Signature"
def port_designation(model: Model, port: Id[Terminal], *, unit: Id[Unit] | None=None) -> str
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

### printed_designation

```python title="Signature"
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

### revision_history

```python title="Signature"
def revision_history(model: Model, release: Id[UnitRelease] | None=None) -> tuple[Revision, ...]
```

Every `Revision` of `release`, in date order, then version and revision order.

`release=None` selects the project's own history: every entry with `Revision.release is None`.
Every instance of a release shares the release's history. "Revision order" sorts by the ints
`(version, revision)`, so revision 2 sorts before revision 10.

Raises:
    SchemaError: `release` is not `None` and names no `UnitRelease` of `model`.

### supply_systems

```python title="Signature"
def supply_systems(model: HasTables) -> frozendict[Id[SupplySystem], SupplySystem]
```

Return every `SupplySystem` in `model`, by id.

Args:
    model: The model to read.

Returns:
    Every `SupplySystem` in `model`, keyed by id; the model's own table, so nothing
    is copied. Empty when the model holds none.

### terminal_rows

```python title="Signature"
def terminal_rows(model: Model, strip: Id[Item] | None=None, *, unit: Id[Unit] | None=None, context: Id[AspectNode] | None=None, design: bool=False) -> tuple[TerminalRow, ...]
```

One `TerminalRow` per terminal of `strip`, or of every strip of the scope with `strip=None`.

Strips are `terminal_strips`, or the `unit_strips` of `unit`; the terminals of a strip are in
`order.terminals_in_order`.

Args:
    model: The model to read.
    strip: The terminal strip item whose rows are built; `None` is every strip of the scope.
    unit: The unit whose own document prints the list, keyword-only; `None` for none.
    context: The location node the list prints for, keyword-only; ignored once `unit` has one.
    design: True for a unit design set: an end outside `unit` prints empty (`end_outside_nested_unit`).

Raises:
    SchemaError: `strip` is not an item of `model`, or a far end's item has no designation.

### top_level_cables

```python title="Signature"
def top_level_cables(model: Model) -> tuple[HarnessCable, ...]
```

Every cable item with no unit, harness cables included, as `HarnessCable`.

Selected as `cable_list_rows` selects (`_top_level_cable_ids`): every cable item
(`is_cable`) with `unit=None`, a cable inside a harness included. Built by
`_cable_facts`, as in `harness_cables`. Sorted by `(designation, id)`.

Args:
    model: The frozen model to read.

Returns:
    Every top-level cable (`unit=None`), sorted by `(designation, authoring key)`.

Raises:
    SchemaError: a cable, or an item one of its cores lands on, has no designation.

### unconnected_ports

```python title="Signature"
def unconnected_ports(model: Model) -> tuple[Id[Terminal], ...]
```

Every port whose physical net is a singleton, in id order (`physical_nets` is sorted).

A conductor, a `conductive` link or a `Mate` reaching a port connects it; a declared
`Node` does not, deliberately unlike `FUNCTION_HALF_CONNECTED`, which is about authoring intent.

Args:
    model: The model to read.

Returns:
    Every port with no other port on its physical net, sorted.

### unit_release

```python title="Signature"
def unit_release(model: Model, unit: Id[Unit]) -> UnitRelease
```

The `UnitRelease` record `unit` is an instance of, the one reader of its release facts.

Raises:
    SchemaError: `unit` names no `Unit` of `model`.

### units

```python title="Signature"
def units(model: HasTables) -> frozendict[Id[Unit], Unit]
```

Return every `Unit` in `model`, by id.

Args:
    model: The model to read.

Returns:
    Every `Unit` in `model`, keyed by id; the model's own table, so nothing is
    copied. Empty when the model holds none.

### wire_rows

```python title="Signature"
def wire_rows(model: Model, *, unit: Id[Unit] | None=None, context: Id[AspectNode] | None=None) -> tuple[WireRow, ...]
```

One `WireRow` per `wire`-faceted `WIRE` conductor no harness carries, by `(from, to, id)`.

A bridge, a cable core, a link and a harness wire never get a row. `from`/`to` are
the ends as the list prints them (`unit` and `context` act the same); `label` is `wire_text`.
