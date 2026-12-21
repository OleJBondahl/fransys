# Write a unit (`fr`)

The `fr` names that [Write a unit](../../guide/units/index.md) covers.

## Classes

### Device

```python title="Signature"
class Device
```

One device: `Q1`. A function by name (`Q1.coil`), a pin by `[ ]` (`Q1[2]`, `Q1["A1"]`).

`K` is the names it accepts and `R` what a name gives: any and `Fn` by default; none on `TypedDevice`, whose stub names them;
a pin on `BoxDevice`, which is then a `Device[Any, Terminal]`, not a bare `Device`.

Does not guess: an unknown function or pin raises and lists the candidates.

### Run

```python title="Signature"
class Run
```

`count` terminals of a strip that count up inside their own label, from 1.

Does not share numbering with the strip or another run; a series may name it as a strip.

### TerminalBlock

```python title="Signature"
class TerminalBlock
```

One terminal of a `Strip`: one function, ports `inner`/`outer`.

Attributes:
    id: This terminal's id.
    key: This terminal's authoring key.
    function: This terminal's one function, whose ports `inner` and `outer` reach.
