# Upgrade to 0.22 (`fr.derive`)

The `fr.derive` names that [Upgrade to 0.22](../../guide/moving-to-0.22/index.md) covers.

## Classes

### PortBoundary

```python
class PortBoundary
```

Which side of a unit boundary a `Port` is on.

Example: a terminal's two ports are `INTERNAL` (panel wiring side) and `EXTERNAL`
(field cable side); which side a wire lands on is this boundary, not a drawing side.
