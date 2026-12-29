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
