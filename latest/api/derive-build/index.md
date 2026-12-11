# Building a design (`fr.derive`)

The `fr.derive` names that [Building a design](../../guide/build/index.md) covers.

## Functions

### revision_text

```python
def revision_text(version: int, revision: int) -> str
```

The revision as printed: `f"{version}.{revision}"`, `1.1`, `2.1`, `1.10`.

The one home of the print form: a title block's Rev cell, a revision history row, a unit
line's BOM `Revision` column, a black box title and a message naming a revision all call it.
Nothing else formats the pair.
