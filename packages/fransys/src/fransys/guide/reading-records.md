# Records, lookups and ratings

> Offline copy. Read the official docs for your version at https://fransys.bondahl.no/X.Y.Z/ (X.Y.Z is `fransys.__version__`), or https://fransys.bondahl.no/X.Y.Z/llms.txt. Use this copy only offline.

This page covers the records that describe a model's structure, the lookups that find them,
and the ratings and currents that say what a circuit may carry.

Each record type has a table function that returns every record of that type, keyed by id. Every
name here is reached as `fr.derive.NAME`.

## Records

- `Aspect` is refdef's enum of designation aspects; a model holds three IEC 81346 views of the same objects, `FUNCTION`, `PRODUCT` and `LOCATION`. Its value is the sign (`=`, `-`, `+`).
- `AspectNode` is a node in one aspect tree. Its fields are `id`, `key`, `aspect`, `parent` (an `AspectNode` id, or `None` at the root), `label`, `description` and `ext`. A `LOCATION` node with label `C1` is the place `+C1`. The table is `aspect_nodes`.
- `Placement` puts one item at one aspect node. Its fields are `id`, `key`, `item`, `node` and `ext`. An item has at most one placement per aspect, so one item can have a product placement and a location placement. The table is `placements`.
- `Boundary` marks a function as part of a unit's interface. Its fields are `id`, `key`, `unit`, `function`, `name` and `ext`. `name` is the field name the unit gave the function, or `None`. One function can be the boundary of several units. The table is `boundaries`.
- `Terminal` is a connection point on a function. Its fields are `id`, `key`, `function`, `template`, `name`, `boundary`, `marking`, `pin_role`, `source_row` and `ext`. `template` is `None` for a port without a part template. The `marking` field is the pin text printed on the drawing: `None` prints the port's name, an empty string prints nothing, and any other string prints as given.
- `TerminalBoundary` says which side of a unit boundary a port is on. Its members are `GENERIC`, `INTERNAL` and `EXTERNAL`. A terminal's two ports are `INTERNAL` (panel side) and `EXTERNAL` (field cable side). A port's `pin_role` is an `elecdef.TerminalRole` or `None`: a contact's ports are `COMMON`, `BREAK` (closed at rest) or `MAKE` (closed when operated), a protective earth pin is `PE`.
- `Conductor` is a physical connection with exactly two ends. Its fields are `id`, `key`, `a`, `b`, `kind`, `carrier` (the item that carries it, or `None`) and `ext`. `a` and `b` are stored in id order, so they do not say a direction. The table is `conductors`.
- `ConductorKind` says what realises a conductor. Its members are `WIRE`, `CORE`, `BRIDGE`, `BUSBAR`, `MOUNT`, `RAIL` and `LEAD`. `MOUNT`, `BUSBAR`, `RAIL` and `LEAD` are links: they close a net and are never wires.
- `PhysicalNet` is one net found from real connectivity: a maximal set of ports joined by conductors. Its only field is `ports`, sorted by id. It differs from a declared net, which is the intent the author wrote. Two closures over the same wiring compare equal.
- `NetClass` says what kind of potential or signal a `Node` carries. Its members are `POWER`, `CONTROL`, `SIGNAL`, `PE` and `GENERIC`. A 24 V supply rail is `POWER`; a 4-20 mA transmitter loop is `SIGNAL`. Read it as `net.net_class` on a net of `fransys_model.derive.nets`.

## Lookups

- `aspect_nodes(model)` returns every `AspectNode`, keyed by id. It is the model's own table, not a copy, and it is empty when the model has none.
- `placements(model)` returns every `Placement`, keyed by id, in the same way.
- `boundaries(model)` returns every `Boundary`, keyed by id, in the same way.
- `conductors(model)` returns every `Conductor`, keyed by id, in the same way.
- `item_location(model, item)` returns the id of the `LOCATION` node the item is placed at. It uses the item's own placement, or the nearest placed ancestor's. It returns `None` when there is none. It raises `SchemaError` when `item` is not an item of the model.
- `effective_placement(model, item, aspect)` returns the id of the `AspectNode` where `item` sits in `aspect`: its own placement, else its nearest placed ancestor's, else `None`. It walks `Item.parent` and stops on a cycle. A tie in one aspect resolves to the smallest placement id. It raises `SchemaError` when `item` is not an item of the model. Use it when you need one aspect's node; `item_location` is its `LOCATION` case.
- `subtree` takes a model and a node. It returns the ids of every descendant of `node`, following `parent`, with `node` itself left out. The result is sorted by id. It follows `parent` in any aspect and stops on a cycle. It raises `SchemaError` when `node` is not an aspect node.
- `net_of` takes a model and a port. It returns the `PhysicalNet` that contains the port. It returns `None` when the port is not a port of the model.
- `revision_history` takes a model and an optional release. It returns the `Revision` records of a release, in date order, then by version and revision as numbers, so revision 2 comes before revision 10. With `release=None` it returns the project's own history. It raises `SchemaError` when `release` is not `None` and is not a release of the model.

Use `item_location` when a list needs an item's place and the place may be inherited.

## Id aliases

`fransys_model.derive` exports `UnitId`, `ItemId`, `FunctionId`, `PortId`, `DocumentId`, `NetId`, `ConductorId`, `AspectNodeId` and `UnitReleaseId`. Each is `Id[...]` of its record class. Annotate a value with the alias, so a module that only reads ids imports no record class. An output package reads sheets, documents and connector items through `DocumentRow`, `SheetRow`, `document_row`, `document_sheet`, `kind_sheet`, `schematic_page_ids` and `connector_item` of the same module, never through a record. `fr.derive` does not re-export them.

## Ratings and currents

- `fr.elecdef.Rating` says what a function or a part is rated for: `voltage`, `current` (each a tuple of `fr.elecdef.Range`, one per current kind in its `at`), `power_loss` and the other elecdef fields. A field is empty or `None` when the datasheet gives no value. A protective device's breaking figures are not in the `Rating`: they are the elecdef `Fuse` or `CircuitBreaker` of its `BlockFacet`. `fr.derive.Operating` holds `voltage`, `max_current` and `fault_current` as `Range` tuples and `fault_time_constant` and `capacity` as `Quantity`; read a figure with `.to(fr.elecdef.Unit.V).value`. The model checks the types only; comparing a rating with the plant is a check's job.

## Part records

- `fr.elecdef.ActuatorKind` is what operates a part's contacts; a part file states `push`, `mushroom`, `turn` or `position` (`operated_by`).
- `fr.elecdef.Block` is the base of every block; it refuses a figure of the wrong kind at construction.
- `fr.elecdef.ConductorMark` is a phase, the neutral, a DC pole, the mid point or protective earth.
- `fr.elecdef.TerminationPoint` is one connection point: technology, conductor range, strip length and torque.
- `fr.elecdef.ContactForm` is the switching form of a contact.
- `fr.elecdef.Gender` is the gender of a connector.
- `fr.elecdef.Link` joins the two pins named by `markings`; `closed_at_rest` is for a switched link.
- `fr.elecdef.LinkKind` says how two pins of a part are joined.
- `fr.elecdef.OutputKind` is a digital output stage.
- `fr.elecdef.Side` says which side of a part a pin is on.
- `fr.elecdef.pair_poles` returns the poles of the pins no link joins, protective earth left out; an odd number pairs with the next.
