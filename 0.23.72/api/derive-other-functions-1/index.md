# Other `fr.derive` names, functions: aspect_nodes – list_csv_header

The `fr.derive` names that no guide page names on its own.

## Functions

### aspect_nodes

```python
def aspect_nodes(model: HasTables) -> frozendict[Id[AspectNode], AspectNode]
```

Return every `AspectNode` in `model`, by id.

Args:
    model: The model to read.

Returns:
    Every `AspectNode` in `model`, keyed by id; the model's own table, so nothing is
    copied. Empty when the model holds none.

### board_netlist

```python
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

```python
def boards(model: Model) -> tuple[Id[Item], ...]
```

Every item whose `Part` carries a `pcb` facet, in designation order.

`PcbFacet.subject` is a `Part`, not an item: an item is a board when its own `part` is one
that carries the facet. Shared by `fransys`'s export enumeration
and the pdf document contents, so the two never disagree about what a board is.

Args:
    model: The model to read.

Returns:
    Every board item's id, by natural designation, then id.

### bom_lines

```python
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

### bom_sort_key

```python
def bom_sort_key(model: Model, item: Id[Item]) -> tuple[int, NaturalKey, str, int]
```

Sort key for one item within a `bom_lines` line's `designations`.

A terminal with a parent sorts `(0, its strip's item_designation, its own group, its own
index)`: by strip, then group, then index. `group`/`index` come straight off the
`TerminalFacet`, never re-parsed from rendered text, so `"L1:10"` sorts after `"L1:2"`. Any
other item sorts
`(1, natural_key(its own item_designation), "", 0)`: digit runs by value (`-K2`, `-K10`).

Raises:
    SchemaError: as `item_designation`.

### boundaries

```python
def boundaries(model: HasTables) -> frozendict[Id[Boundary], Boundary]
```

Return every `Boundary` in `model`, by id.

Args:
    model: The model to read.

Returns:
    Every `Boundary` in `model`, keyed by id; the model's own table, so nothing is
    copied. Empty when the model holds none.

### boundary

```python
def boundary(model: HasTables, unit: Id[Unit]) -> tuple[Id[Function], ...]
```

The functions that are part of `unit`'s interface, by authoring key (`order.functions_by_authoring_key`).

One function may be `unit`'s boundary through more than one `Boundary` record; it is
listed once.

Raises:
    SchemaError: `unit` is not a unit of `model`.

### cable_items

```python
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

### cable_list_rows

```python
def cable_list_rows(model: Model, *, unit: Id[Unit] | None=None) -> tuple[CableListRow, ...]
```

One `CableListRow` per cable of one reading: `unit`'s own, or the top-level ones.

`unit=None`: every cable item (`is_cable`) with no unit, harness cables included. A unit: the
cables whose own `Item.unit` is `unit`, read with its facts. Rows sort by `(designation, id)`.
`from_label` is the first end's `designation`; `to_label` the others', joined by ", ".

Args:
    model: The frozen model to read.
    unit: The unit whose own cables to list; `None` is the top-level ones.

Raises:
    SchemaError: `unit` is no unit, or an item has no designation.

### cable_rows

```python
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

### cable_title

```python
def cable_title(cable: HarnessCable) -> str
```

The cable's printed title: its designation, then its MPN when it has one.

Args:
    cable: The cable's own row to render.

Returns:
    The designation, a space, and the MPN when `cable.mpn` is set; the designation alone
    otherwise.

### connector_facets

```python
def connector_facets(model: Model) -> frozendict[Id[FunctionTemplate], ConnectorFacet]
```

Every `connector` facet by the function template it describes.

### connector_rows

```python
def connector_rows(model: Model, board: Id[Item] | None=None, *, unit: Id[Unit] | None=None, context: Id[AspectNode] | None=None) -> tuple[ConnectorRow, ...]
```

One `ConnectorRow` per connector of `board`, or of every board of the scope (`boards`, `unit_boards`) with `None`.

A connector is a `connector`-kind `Function` of `board` or a descendant whose template carries a
`connector` facet. `designation` is `connector_designation`: the item's own, or
`<item designation>-<label>` for an item with two or more connector functions. Rows sort by
`(designation, connector id)`. `mate` is the other end of a `Mate`, a pin's `mate_port` the port of
equal name on it, its `net` the declared net listing its port. `pins` sort by
marking, digits first by value. `context` (default `None`, full paths) is the location the list
prints against. `unit` is the unit whose document prints it: inside it reads unit-relative, a
mate outside a nested `unit` prints `None`, and `context` is ignored once `unit` has one.

Raises:
    SchemaError: `board` is not an item of `model`, or an item shown has no designation.

### contents_rows

```python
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

### core_list_rows

```python
def core_list_rows(model: Model, *, unit: Id[Unit] | None=None) -> tuple[CoreListRow, ...]
```

One `CoreListRow` per core of every cable `cable_list_rows` lists, in its order.

Cores sort by number within a cable. The ends are `cable_rows`' and `open_core_rows`' own texts.

Args:
    model: The frozen model to read.
    unit: The unit whose own cables to list; `None` is the top-level ones.

Raises:
    SchemaError: `unit` is no unit, or an item has no designation.

### cores_text

```python
def cores_text(core_count: int | None, pairs: int | None) -> str
```

The cable list's Cores cell: `2x2` for a paired product, the count otherwise.

### csv_dialect

```python
def csv_dialect(form: ExportForm) -> type[csv.Dialect]
```

The `csv` dialect of the CSV form: Excel's with the form's delimiter, quoting and newline.

### designation_list

```python
def designation_list(model: Model, *, unit: Id[Unit] | None=None) -> tuple[DesignationRow, ...]
```

One `DesignationRow` per `Item`, terminals included, sorted by `(designation, id)`.

`designation` is `printed_designation` (`"-X1:L1:1"`, `"-K1"`); `reference` is
`reference_designation`. An accessory (`takes_parents_designation`) has no row.

Args:
    model: The frozen model to read.
    unit: Keep only rows of this unit, keyword-only; its sole root has no row.

Returns:
    One `DesignationRow` per item, sorted by `(designation, id)`.

Raises:
    SchemaError: an item has no designation, or `unit` names no unit of `model`.

### drawn_designations

```python
def drawn_designations(model: Model, ids: Iterable[str]) -> tuple[str, ...]
```

The designation of each item whose id is written as `render_id` text, as `item_designation` prints it (`"U1-K1"`).

A `DrawnRow.devices` entry is such a text. Raises `KeyError` for text that names no item of `model`.

Example: `fr.derive.drawn_designations(result.model, row.devices)`.

### effective_placement

```python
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

### export_bytes

```python
def export_bytes(form: ExportForm, name: str, text: str) -> bytes
```

`text` as the bytes of file `name`: a `.csv` in `csv_encoding`, every other file in UTF-8.

### export_form_of

```python
def export_form_of(model: Model) -> ExportForm
```

The `[export]` record of `model`: the form of every export name, file and CSV.

### export_path

```python
def export_path(form: ExportForm, name: str) -> str
```

`name` as its path from `out_dir`: a `data_suffixes` file goes into `data_dir`.

### external

```python
def external(model: Model, item: Id[Item]) -> bool
```

Whether `item` is external: it, or any item on its `parent` chain, has `external=True`.

The terminals of an external strip and the modules of an external rack are therefore
external without each carrying the flag. `installed` is a separate fact and is not read.
Reads the per-model unit index.

Raises:
    SchemaError: `item` is not an item of `model`.

### function_designation

```python
def function_designation(model: Model, function: Id[Function], *, unit: Id[Unit] | None=None) -> str
```

Render `function` as its item's designation and its name (`JB1:J1`).

Args:
    model: The frozen model to read.
    function: The function to render.
    unit: The unit whose own document is being printed; `None` renders the whole-model form.

Returns:
    The function's printed label.

Raises:
    SchemaError: `function` is not a function of `model`, or its item has no designation.

### function_is_unused

```python
def function_is_unused(model: Model, function: Id[Function]) -> bool
```

Whether `function` is hidden as unused: every one of its ports is unused (`port_is_unused`).

`hide_unused_pins` leaves such a function off the page, and a contact among them is listed as
a spare in its coil's contact table.

### functions

```python
def functions(model: HasTables) -> frozendict[Id[Function], Function]
```

Return every `Function` in `model`, by id.

Args:
    model: The model to read.

Returns:
    Every `Function` in `model`, keyed by id; the model's own table, so nothing is
    copied. Empty when the model holds none.

### gives_energy

```python
def gives_energy(model: Model, function: Id[Function]) -> bool
```

Whether `function` gives energy out: its role's `energy` (a supply, or `energy = out`).

A power function takes energy in or gives it out.

### harness_cables

```python
def harness_cables(model: Model, harness: Id[Item]) -> tuple[HarnessCable, ...]
```

One `HarnessCable` per child of `harness` that is a cable (`is_cable`).

Cores are `cable_rows`' own. Ends are one per item a core lands on, in `cable_end_rank` order
(a unit member first); a terminal's end is its strip. A non-cable child is left out.

Args:
    model: The frozen model to read.
    harness: The item whose cable children to list.

Returns:
    The cable children's `HarnessCable`s, sorted by `(designation, id)`.

Raises:
    SchemaError: `harness` is not an item, or a cable or core end has no designation.

### harness_line_ends

```python
def harness_line_ends(model: Model, subject: Id[Item]) -> tuple[HarnessLineEnd, ...]
```

The ends of `subject`'s line: a harness's cables and wires, or one cable on no harness.

The one home of branch numbering: the line-text function reads `-W13.n` from `branch` and never
numbers on its own. A plug is an end whose item is a direct child of `subject` or of one of
its cables and which a core or wire lands on a connector function of. Cable and wire ends
merge by end item into one order. Plugs come first, by the natural
ladder order of the connector function, then fan-out ends by their first pin's; the end item's
ladder key breaks a tie. So `-W13.k` ends at `-W13-Pk` in the common case.

Raises:
    SchemaError: `subject` is neither a harness nor a cable.

### harness_wires

```python
def harness_wires(model: Model, harness: Id[Item]) -> tuple[WireRow, ...]
```

One `WireRow` per wire whose ends sit on the plugs of `harness`.

The rows are the wire list's own: ends, colour, cross-section and printed label.
A wire on no harness, or on two, is left out.

Args:
    model: The frozen model to read.
    harness: The item whose wires to list.

Returns:
    The harness's wires, sorted by `(from_, to, conductor)`.

Raises:
    SchemaError: `harness` is not an item.

### is_cable

```python
def is_cable(model: Model, item: Id[Item]) -> bool
```

Whether `item` is a cable: `item in cable_items(model)`.

The one fact that decides it is whether `item`'s `Part` carries a `cable_product` facet.
Reads nothing else: not `category`, not the item's own `CableFacet`, which records only the
as-installed length of a cable and stays that way.

Args:
    model: The model to read.
    item: The item to check.

Returns:
    `True` when `item`'s part carries a `cable_product` facet.

### is_plc_module

```python
def is_plc_module(model: Model, item: Item) -> bool
```

Whether `item`'s part has category `PLC_MODULE`: the one test of what a rack holds.

A rack is an item with at least one such child; `plc_rack_modules` lists them.

### is_rail_terminal

```python
def is_rail_terminal(model: Model, terminal: Id[Item]) -> bool
```

Whether `terminal` is a rail terminal: true exactly when its group carries the flag.

A rail terminal draws no symbol: its pins show the rail's power symbol. An unflagged
terminal, bridged or not, and any item that is not a terminal are `False`.

### item_description

```python
def item_description(model: Model, item: Id[Item]) -> str
```

The text a list shows for `item`: its own `description`, else its part's, else `""`.

An item stores only the description its author wrote; the part's
is never copied onto it. A part-less item with none authored has no text.

Args:
    model: The model to read.
    item: The item whose list text is looked up.

Returns:
    `item`'s own `description`, else its part's, else `""`.

Raises:
    SchemaError: `item` is not an item of `model`.

### item_designation

```python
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

### item_label

```python
def item_label(model: Model, item: Id[Item]) -> str
```

What an item is called in a message: its own text, else its authoring key joined by `/`.

Reads no holder and no numbering, and never raises, so it serves an item that has no
designation (`item_designation` raises).

### item_location

```python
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

### item_of_port

```python
def item_of_port(model: HasTables, port: Id[Port]) -> Id[Item]
```

The item whose function owns `port`.

### items

```python
def items(model: HasTables) -> frozendict[Id[Item], Item]
```

Return every `Item` in `model`, by id.

Args:
    model: The model to read.

Returns:
    Every `Item` in `model`, keyed by id; the model's own table, so nothing is
    copied. Empty when the model holds none.

### items_at

```python
def items_at(model: Model, node: Id[AspectNode]) -> tuple[Id[Item], ...]
```

Every item at `node` or at a node in `subtree(model, node)`, once each, sorted by id.

An item counts by its own `Placement`, else by its nearest placed ancestor's
(`effective_placement`): a board's own component is listed at the board's location or group.

Args:
    model: The model to read.
    node: The aspect node (and its subtree) to list items at.

Returns:
    Every item's id found at `node` or its subtree, once each, sorted.

Raises:
    SchemaError: `node` is not an aspect node of `model`.

### line_designation

```python
def line_designation(model: Model, harness: Id[Item], branch: int, *, unit: Id[Unit] | None=None) -> str
```

`-W13` for a line between two ends, `-W13.n` on each branch of three or more, else `""`.

`branch` is the `HarnessLineEnd.branch` of the end; this never numbers on its own.
Raises `SchemaError` when `branch` is no branch of the line.

### list_columns

```python
def list_columns(model: Model, name: str) -> tuple[str, ...]
```

The row fields the list `name` prints, in order (`[[lists.<name>.columns]] field`).

### list_csv_header

```python
def list_csv_header(model: Model, name: str, field: str) -> str
```

The CSV header of `field` in list `name`: the `[words]` text of its `csv` key.
