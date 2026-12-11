# Names and types (`fr`)

The `fr` names that [Names and types](../../guide/keywords/index.md) covers.

## Classes

### AcSupply

```python
class AcSupply
```

An AC supply: `L1`, `L2`, `L3` and `N` when it was given one.

Does not hold a voltage of its own: each rail's potential carries the declared voltage.

### Cable

```python
class Cable
```

One cable: `W1.core(BN, a, b)` wires a core by colour or number; a series lands it.

Does not guess a core: a doubled or missing colour raises and lists the candidates.

### DcSupply

```python
class DcSupply
```

A DC supply: `plus`, `minus` and `mid` when the source has an M conductor.

Stands in a series whole, as a power path's poles, or by one rail, as a control path's.
Does not have a `mid` rail unless the source has an M conductor.

### Fn

```python
class Fn
```

One function of a device: `K1.coil`; a pin by `[ ]` (`Q1.main[2]`) or by name (`K1.coil.A1`).

`P` is the pin names it accepts: any by default, none on `TypedFn`, so a generated part's stub names them.

Does not accept a guessed name: an unknown pin raises and lists the pins it has.

### SupplyRail

```python
class SupplyRail
```

One rail of a supply: its source pin, the potential it carries and its conductor mark.

Does not wire itself: it stands in a `series` as a one-conductor element.

### Throw

```python
class Throw
```

One throw of changeovers in a series: line at the common, load at the throw.

A selector (its throws on the line side) is
entered at the throws and left at the commons. Several functions are one pole each, in order.

Does not wire by itself: it stands in a `fr.series` call.

### TypedDevice

```python
class TypedDevice
```

The base a generated module subclasses for one part; `mpn` is its whole contract.

`N` is the part's function names and `S` the subclass itself: `device` types `interface=` by
one and returns the other.

Does not add behaviour: its subclass only declares functions and pins.

### TypedFn

```python
class TypedFn
```

The base a generated module subclasses for one function of one part.

Does not add behaviour: its subclass only declares pins for the type checker.

## Constants

### AI

```python
AI: Signal
```

### AO

```python
AO: Signal
```
