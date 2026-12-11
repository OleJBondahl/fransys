# Records, lookups and ratings

> Offline copy. Read the official docs for your version at https://olejbondahl.github.io/fransys/X.Y.Z/ (X.Y.Z is `fransys.__version__`), or https://olejbondahl.github.io/fransys/X.Y.Z/llms.txt. Use this copy only offline.

This page covers the records that describe a model's structure, the lookups that find them,
and the ratings and currents that say what a circuit may carry.

Each record type has a table function that returns every record of that type, keyed by id. Every
name here is reached as `fr.derive.NAME`.

## Records

- `Aspect` is refdef's enum of designation aspects; a model holds three IEC 81346 views of the same objects, `FUNCTION`, `PRODUCT` and `LOCATION`. Its value is the sign (`=`, `-`, `+`).
- `AspectNode` is a node in one aspect tree. Its fields are `id`, `key`, `aspect`, `parent` (an `AspectNode` id, or `None` at the root), `label`, `description` and `ext`. A `LOCATION` node with label `C1` is the place `+C1`. The table is `aspect_nodes`.
- `Placement` puts one item at one aspect node. Its fields are `id`, `key`, `item`, `node` and `ext`. An item has at most one placement per aspect, so one item can have a product placement and a location placement. The table is `placements`.
- `Boundary` marks a function as part of a unit's interface. Its fields are `id`, `key`, `unit`, `function`, `name` and `ext`. `name` is the field name the unit gave the function, or `None`. One function can be the boundary of several units. The table is `boundaries`.
- `Port` is a connection point on a function. Its fields are `id`, `key`, `function`, `template`, `name`, `boundary`, `marking`, `pin_role`, `source_row` and `ext`. `template` is `None` for a port without a part template. The `marking` field is the pin text printed on the drawing: `None` prints the port's name, an empty string prints nothing, and any other string prints as given.
- `PortBoundary` says which side of a unit boundary a port is on. Its members are `GENERIC`, `INTERNAL` and `EXTERNAL`. A terminal's two ports are `INTERNAL` (panel side) and `EXTERNAL` (field cable side). A port's `pin_role` is an `elecdef.PinRole` or `None`: a contact's ports are `COMMON`, `BREAK` (closed at rest) or `MAKE` (closed when operated), a protective earth pin is `PE`.
- `Conductor` is a physical connection with exactly two ends. Its fields are `id`, `key`, `a`, `b`, `kind`, `carrier` (the item that carries it, or `None`) and `ext`. `a` and `b` are stored in id order, so they do not say a direction. The table is `conductors`.
- `ConductorKind` says what realises a conductor. Its members are `WIRE`, `CORE`, `BRIDGE`, `BUSBAR`, `MOUNT`, `RAIL` and `LEAD`. `MOUNT`, `BUSBAR`, `RAIL` and `LEAD` are links: they close a net and are never wires.
- `PhysicalNet` is one net found from real connectivity: a maximal set of ports joined by conductors. Its only field is `ports`, sorted by id. It differs from a declared net, which is the intent the author wrote. Two closures over the same wiring compare equal.
- `NetClass` says what kind of potential or signal a `Net` carries. Its members are `POWER`, `CONTROL`, `SIGNAL`, `PE` and `GENERIC`. A 24 V supply rail is `POWER`; a 4-20 mA transmitter loop is `SIGNAL`. Read it as `net.net_class` on a row of `fr.derive.nets`.

## Lookups

- `aspect_nodes(model)` returns every `AspectNode`, keyed by id. It is the model's own table, not a copy, and it is empty when the model has none.
- `placements(model)` returns every `Placement`, keyed by id, in the same way.
- `boundaries(model)` returns every `Boundary`, keyed by id, in the same way.
- `conductors(model)` returns every `Conductor`, keyed by id, in the same way.
- `item_location(model, item)` returns the id of the `LOCATION` node the item is placed at. It uses the item's own placement, or the nearest placed ancestor's. It returns `None` when there is none. It raises `SchemaError` when `item` is not an item of the model.
- `items_at(model, node)` returns the ids of every item at `node` or at any node below it, once each and sorted by id. An item counts by its own placement, or by its nearest placed ancestor's. It raises `SchemaError` when `node` is not an aspect node of the model.
- `effective_placement(model, item, aspect)` returns the id of the `AspectNode` where `item` sits in `aspect`: its own placement, else its nearest placed ancestor's, else `None`. It walks `Item.parent` and stops on a cycle. A tie in one aspect resolves to the smallest placement id. It raises `SchemaError` when `item` is not an item of the model. Use it when you need one aspect's node; `item_location` is its `LOCATION` case.
- `subtree` takes a model and a node. It returns the ids of every descendant of `node`, following `parent`, with `node` itself left out. The result is sorted by id. It follows `parent` in any aspect and stops on a cycle. It raises `SchemaError` when `node` is not an aspect node.
- `net_of` takes a model and a port. It returns the `PhysicalNet` that contains the port. It returns `None` when the port is not a port of the model.
- `revision_history` takes a model and an optional release. It returns the `Revision` records of a release, in date order, then by version and revision as numbers, so revision 2 comes before revision 10. With `release=None` it returns the project's own history. It raises `SchemaError` when `release` is not `None` and is not a release of the model.

Use `item_location` when a list needs an item's place and the place may be inherited. Use `items_at` when you need everything in a cabinet or on a board, including the items under it.

## Id aliases

`fransys_model.derive` exports `UnitId`, `ItemId`, `FunctionId`, `PortId`, `DocumentId`, `NetId`, `ConductorId`, `AspectNodeId` and `UnitReleaseId`. Each is `Id[...]` of its record class. Annotate a value with the alias, so a module that only reads ids imports no record class. An output package reads sheets, documents and connector items through `DocumentRow`, `SheetRow`, `document_row`, `document_sheet`, `kind_sheet`, `schematic_page_ids` and `connector_item` of the same module, never through a record. `fr.derive` does not re-export them.

## Ratings and currents

- `fr.elecdef.Rating` says what a function or a part is rated for: `voltage`, `current` (each a tuple of `fr.elecdef.Range`, one per current kind in its `at`), `power_loss` and the other elecdef fields. A field is empty or `None` when the datasheet gives no value. A protective device's breaking figures are not in the `Rating`: they are the elecdef `Fuse` or `CircuitBreaker` of its `BlockFacet`. `fr.derive.Operating` holds `voltage`, `max_current` and `fault_current` as `Range` tuples and `fault_time_constant` and `capacity` as `Quantity`; read a figure with `.to(fr.elecdef.Unit.V).value`. The model checks the types only; comparing a rating with the plant is a check's job.
- `port_potential_current` takes a model and a port. It returns the current kind, `AC` or `DC`, of the supply behind the port's potential. It returns `None` when the port has no potential rank, and it always returns `None` for protective earth, which belongs to no supply.

## Read a harness line's texts

These functions read a harness line's texts from a model. Harness lines are refused for now, so they apply once the refusal lifts.

A cable or harness draws as a harness line when its line carries two or more conductors, cores and single wires together. A cable on a
harness answers for its harness. Read the conductors from `fr.derive.conductors`.

`fransys.derive.harness_line_ends(model, subject)` returns one `HarnessLineEnd` per end of a harness or
cable line. It holds `branch` (the n of `-W13.n`), `plug` or `ports`, and the function `plug` mates.
Cable ends and single-wire ends merge into one order, plugs first by designation. Read the branch
number from it; never number ends yourself.

`fr.derive.line_designation(model, harness, branch)` prints `-W13` between two ends and `-W13.n` on a branch of
three or more. A leaving line prints one stub, `-W3 → +EXT-M1 p2:4A`: the line designation, then each far device with where it is drawn in the same drawing set. A one-conductor cable keeps the per-core form.
A schematic page prints no wire label but a harness line's designation (`-W13`), with one leg per wire
where no plug stands. `line_designation` takes the `unit` of the document that
prints it: on a unit's own document no text names that unit's tag.
