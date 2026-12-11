# Find the call for a task (`fr.derive`)

The `fr.derive` names that [Find the call for a task](../../guide/index.md) covers.

## Functions

### required_drawn

```python
def required_drawn(model: Model, scope: Iterable[Id[Port]]) -> tuple[Required, ...]
```

The `ConductorEnd` or `MateEnd` at each `scope` port, then a `FunctionSymbol` per drawn function.

Ends come in `order.stub_far_order` order (a conductor between two scope ports gives two, a conductor before a mate); the
functions are `schematic_functions` less an accessory's, in id order. A scope port the model
does not hold raises `SchemaError`.
