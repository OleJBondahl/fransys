# Other `fr.derive` names, classes

The `fr.derive` names that no guide page names on its own.

## Classes

### Aspect

```python title="Signature"
class Aspect
```

The tree a level belongs to; the value is its sign.

The first three are on in the shipped scheme; declaration order is the rank tie-break.

### ConnectorRow

```python title="Signature"
class ConnectorRow
```

One connector of a board, as listed by `connector_rows`.

`designation` is `connector_designation`: the connector's own item's
designation, plus `-<label>` when that item carries two or more labelled connector functions
(`-JB1-J1`; a device's connectors print as sub-parts); an item with one never shows it.
`style`, `pincount` and `gender` are
the `connector` facet of the function's template, projected here so a formatter never looks
them up; `gender` is `None` when the part file states none.

### FunctionKind

```python title="Signature"
class FunctionKind
```

What kind of `Function` an item exposes.

Example: the relay `-K1` example has one `COIL` function and `CONTACT_MAKE`/
`CONTACT_CHANGEOVER` functions for its contacts.

### HarnessCable

```python title="Signature"
class HarnessCable
```

One cable of a harness with its product facts, cores and ends.

`mpn` and `description` are the cable `Part`'s; `core_count`, `cross_section` and `shielded` are
its `cable_product` facet; `length_mm` is the item's `cable` facet. Each is `None` where the
part or the facet is absent. `designation` is the cable's `printed_designation` (`"-W1"`),
the text the drawing's cable node title prints. `open_cores` are the cable's spares and
one-ended screens (`open_core_rows`), which have no conductor and so are not in `cores`.

### PlcChannelRow

```python title="Signature"
class PlcChannelRow
```

One pin of a PLC channel.

`pin` is its printed designation (`-A2:5`), `channel_name` the
channel's own number, `wired_to` the printed far ends at that port joined with `CELL_SEPARATOR`
(`None` for none). The device fields, `signal_name` and `description` are `None` for an unbound channel.

### Unit

```python title="Signature"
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
