# Write a unit (`fr`)

The `fr` names that [Write a unit](../../guide/units/index.md) covers.

## Classes

### Design

```python
class Design
```

One design under construction, built through one engine `Design`.

The levels are circuit (implicit: `fr.series` makes it), group (`d.group`), unit (`d.add`)
and system (the whole integrated design).

Does not start a design: call fr.design.

### Device

```python
class Device
```

One device: `Q1`. A function by name (`Q1.coil`), a pin by `[ ]` (`Q1[2]`, `Q1["A1"]`).

`K` is the names it accepts and `R` what a name gives: any and `Fn` by default; none on `TypedDevice`, whose stub names them;
a pin on `BoxDevice`, which is then a `Device[Any, Pin]`, not a bare `Device`.

Does not guess: an unknown function or pin raises and lists the candidates.

### Run

```python
class Run
```

`count` terminals of a strip that count up inside their own label, from 1.

Does not share numbering with the strip or another run; a series may name it as a strip.

### Terminal

```python
class Terminal
```

One terminal of a `Strip`: one function, ports `inner`/`outer`.

Attributes:
    id: This terminal's id.
    key: This terminal's authoring key.
    function: This terminal's one function, whose ports `inner` and `outer` reach.

### TerminalStrip

```python
class TerminalStrip
```

One strip: `X1[3]` is its terminal 3, made on first use and the same handle after.

A terminal joins the group block it is first taken in, else the strip's own group.
Does not pick a terminal for `X1[3]`: a number is explicit; `take` picks the next free ones.
