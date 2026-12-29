# Find the call for a task (`fr`)

The `fr` names that [Find the call for a task](../../guide/index.md) covers.

## Classes

### Severity

```python title="Signature"
class Severity
```

How much a `Finding` should block a downstream output.

Fransys, not this repo, decides which severities block which outputs.

Attributes:
    INFO: Worth noting; blocks nothing in the facade's own policy.
    WARNING: Worth a look; also blocks nothing in the facade's own policy.
    ERROR: Blocks every export: the facade's `write` raises and writes nothing while
        any `Finding` of this severity remains.

### UnitDef

```python title="Signature"
class UnitDef
```

A function made a unit by `@unit`: the release facts `d.add` writes.

Does not run the function; `d.add` builds the child and calls it.

## Constants

### derive

```python title="Signature"
derive: submodule
```

### elecdef

```python title="Signature"
elecdef: submodule
```
