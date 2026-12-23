# Handle methods and layout hints (`fr`)

The `fr` names that [Handle methods and layout hints](../../guide/keywords-handles/index.md) covers.

## Classes

### AuthorError

```python title="Signature"
class AuthorError
```

A design mistake, caught at the call or, for a layout hint, at build.

### Layout

```python title="Signature"
class Layout
```

The drawing hints of one design, each written through the engine.

Does not draw or place anything itself: every hint only advises the layout engine.

### Terminal

```python title="Signature"
class Terminal
```

One port of one `Fn`, reached by its marking or role.

Attributes:
    id: This port's id.
    key: This port's authoring key.
    name: The marking `__getitem__` matches it by.
    boundary: Which side of the unit boundary this port is on (`INTERNAL`/`EXTERNAL`).
    pin_role: The pin role the part states, `None` if none.

### TerminalStrip

```python title="Signature"
class TerminalStrip
```

One strip: `X1[3]` is its terminal 3, made on first use and the same handle after.

A terminal joins the group block it is first taken in, else the strip's own group.
Does not pick a terminal for `X1[3]`: a number is explicit; `take` picks the next free ones.

## Constants

### DI

```python title="Signature"
DI: Signal
```
