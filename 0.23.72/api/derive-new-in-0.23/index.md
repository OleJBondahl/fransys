# What is new in 0.23 (`fr.derive`)

The `fr.derive` names that [What is new in 0.23](../../guide/new-in-0.23/index.md) covers.

## Functions

### part_function_rows

```python
def part_function_rows(model: Model) -> tuple[PartFunctionRow, ...]
```

One row per function template of each part, a part with none gets one row; sorted.

Reads the parts a model holds, built or not: no item is needed. The rating is
the template's rating, else the part's.
