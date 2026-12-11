# Records, lookups and ratings (`fr.derive`)

The `fr.derive` names that [Records, lookups and ratings](../../guide/reading-records/index.md) covers.

## Functions

### conductors

```python
def conductors(model: HasTables) -> frozendict[Id[Conductor], Conductor]
```

Return every `Conductor` in `model`, by id.

Args:
    model: The model to read.

Returns:
    Every `Conductor` in `model`, keyed by id; the model's own table, so nothing is
    copied. Empty when the model holds none.

### nets

```python
def nets(model: HasTables) -> frozendict[Id[Net], Net]
```

Return every `Net` in `model`, by id.

Args:
    model: The model to read.

Returns:
    Every `Net` in `model`, keyed by id; the model's own table, so nothing is
    copied. Empty when the model holds none.

## Classes

### Operating

```python
class Operating
```

What a function needs to run and what it is allowed to see; a field is unset if unknown.

Example: `Operating(voltage=(Range(Role.RATED, nom=Unit.V(24), min=Unit.V(18), max=Unit.V(30), at=At(Current.DC)),))`
is a 24 V DC input that works from 18 V to 30 V. A voltage window is one `Range` with AC or DC in
its `at`; `max_current` is a source's continuous limit, the most that flows through it in either
direction, charging included, one `Range` per current kind; `fault_current` is its prospective
current into a bolted fault, one `Range` per current kind, and `fault_time_constant` the DC time
constant. `capacity` is set on a battery only.
