# Handle methods and layout hints (`fr`)

The `fr` names that [Handle methods and layout hints](../../guide/keywords-handles/index.md) covers.

## Classes

### AuthorError

```python
class AuthorError
```

A design mistake, caught at the call or, for a layout hint, at build.

### Layout

```python
class Layout
```

The drawing hints of one design, each written through the engine.

Does not draw or place anything itself: every hint only advises the layout engine.

### Pin

```python
class Pin
```

One port of one `Fn`, reached by its marking or role.

Attributes:
    id: This port's id.
    key: This port's authoring key.
    name: The marking `__getitem__` matches it by.
    boundary: Which side of the unit boundary this port is on (`INTERNAL`/`EXTERNAL`).
    pin_role: The pin role the part states, `None` if none.

## Constants

### DI

```python
DI: Signal
```
