# Other `fr.derive` names, functions: wire_rows – wire_rows

The `fr.derive` names that no guide page names on its own.

## Functions

### wire_rows

```python
def wire_rows(model: Model, *, unit: Id[Unit] | None=None, context: Id[AspectNode] | None=None) -> tuple[WireRow, ...]
```

One `WireRow` per `wire`-faceted `WIRE` conductor no harness carries, by `(from, to, id)`.

A bridge, a cable core, a link and a harness wire never get a row. `from`/`to` are
the ends as the list prints them (`unit` and `context` act the same); `label` is `wire_text`.
