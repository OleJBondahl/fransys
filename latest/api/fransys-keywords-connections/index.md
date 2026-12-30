# Connection calls (`fr`)

The `fr` names that [Connection calls](../../guide/keywords-connections/index.md) covers.

## Functions

### earth

```python title="Signature"
def earth(*pins: Terminal | TerminalBlock) -> None
```

Core: Join the pins to protective earth, one `PE` net.

Does not take a name or a net kind; a terminal lands on its inner side. A later call in
the same design adds its pins to that design's one `PE` net.

### interlock

```python title="Signature"
def interlock(a: Device, b: Device) -> None
```

Core: State that a mechanical interlock keeps the devices `a` and `b` from closing together.

Does not connect anything; a device has one coil, and both are devices of one unit. Each coil's tag names the other.

### mate

```python title="Signature"
def mate(a: Device | Fn, b: Device | Fn) -> None
```

Core: Plug connector `a` into connector `b`, in two different units; each mated pin prints its partner.

Does not take pins, strings or terminals; a device needs exactly one function. A mate inside one unit is refused (`MATES_DISABLED`).

### pair

```python title="Signature"
def pair(a: object, cable: Cable, b: object) -> None
```

Core: Join `a` to `b` through `cable`, pin for pin: core i joins `a`'s pin i to `b`'s pin i.

An end is terminals (`x8[1:3]`), a function (`b1.sig`) or pins (`b1.sig.terminals[:2]`).
Does not read a side, take `wire=`, or accept a strip or a device.

### parallel

```python title="Signature"
def parallel(*members: object) -> Parallel
```

Core: Group `members` so a series puts each between the previous load and the next line.

Does not connect anything by itself.

### series

```python title="Signature"
def series(*elements: object, wire: WireArg=None, node: str | None=None) -> None
```

Core: Wire the elements end to end: each one's load to the next one's line, one wire per pole.

`wire=` is a size, a table of rows, one `(colour, size)`, or one per pole in a tuple;
`fr.BUSBAR` joins by a link of that kind: no wire, the pins share a net.
`node=` names the node the wired pins belong to; every call naming it adds to the one net.
The handles must belong to one design, or to a unit's interface strip and its container's.
Does not create devices or decide the drawing.

## Constants

### BUSBAR

```python title="Signature"
BUSBAR: ConductorKind
```
