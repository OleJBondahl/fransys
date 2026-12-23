# Records, lookups and ratings (`fr.derive`)

The `fr.derive` names that [Records, lookups and ratings](../../guide/reading-records/index.md) covers.

## Classes

### Operating

```python title="Signature"
class Operating
```

What a function needs to run and what it is allowed to see; a field is unset if unknown.

Example: `Operating(voltage=(Range(Role.RATED, nom=Unit.V(24), min=Unit.V(18), max=Unit.V(30), at=At(Current.DC)),))`
is a 24 V DC input that works from 18 V to 30 V. A voltage window is one `Range` with AC or DC in
its `at`; `max_current` is a source's continuous limit, the most that flows through it in either
direction, charging included, one `Range` per current kind; `fault_current` is its prospective
current into a bolted fault, one `Range` per current kind, and `fault_time_constant` the DC time
constant. `capacity` is set on a battery only.
