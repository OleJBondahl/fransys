# Authoring a design (`fr`)

The `fr` names that [Authoring a design](../../guide/authoring/index.md) covers.

## Classes

### AuthorError

```python title="Signature"
class AuthorError
```

A design mistake, caught at the call or, for a layout hint, at build.

### Design

```python title="Signature"
class Design
```

One design under construction, built through one engine `Design`.

The levels are circuit (implicit: `fr.series` makes it), group (`d.group`), unit (`d.add`)
and system (the whole integrated design).

Does not start a design: call fr.design.

### Fn

```python title="Signature"
class Fn
```

One function of a device: `K1.coil`; a pin by `[ ]` (`Q1.main[2]`) or by name (`K1.coil.A1`).

`P` is the pin numbers it accepts: any by default, none on `TypedFn`, so a generated part's stub names them.

Does not accept a guessed name: an unknown pin raises and lists the pins it has.

### Location

```python title="Signature"
class Location
```

A `+` aspect node: where something physically is.

Attributes:
    id: This node's id.
    key: This node's authoring key.

## Constants

### L1

```python title="Signature"
L1: ConductorMark
```
