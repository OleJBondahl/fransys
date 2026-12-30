# Columns

This page covers the columns of the written lists ([Reading the written files](../reading/index.md)).

## Columns

The columns of each list are the `[[lists.<name>.columns]]` tables of the settings, so a settings file can reorder or drop them. Each column has a `field` and two `[words]` keys: `pdf`, the key of its PDF heading, and `csv`, the key of its CSV header. The lists are `terminal`, `plc`, `bom`, `wires`, `designations`, `connectors`, `cables`, `contents` and `cores`.

- `'; '` joins the parts of one list cell that holds more than one value, such as several far ends of a terminal. Empty parts are left out.
