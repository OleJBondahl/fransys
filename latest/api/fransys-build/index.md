# Building a design (`fr`)

The `fr` names that [Building a design](../../guide/build/index.md) covers.

## Classes

### BuildFailedError

```python title="Signature"
class BuildFailedError
```

Raised by `write` or `release` when their own findings hold an `ERROR`.

No escape hatch: there is no `allow_errors`, `force` or `draft` parameter anywhere in
this package, and none will be added. `findings` holds every `ERROR` of the run that
raised, each with its own `fix` template: tests read `exc.findings`, not the message. The
message is each finding, then its printed fix (`<subject>` and `<other>` filled) and its
code's findings-row URL.
`findings` hold raw messages: the text describes each once, under one `CODE (severity):`
head with its subjects.

### FransysError

```python title="Signature"
class FransysError
```

A bad argument to a facade call: a wrong type (`TypeError`) or a bad value (`ValueError`).

### FreezeError

```python title="Signature"
class FreezeError
```

Aggregates every error `freeze()` found.

So an author fixes a batch, not one error per run.

### MergeConflictError

```python title="Signature"
class MergeConflictError
```

Two drafts or models declare the same id with different content.

Nothing wins silently: both origins are named.

### Model

```python title="Signature"
class Model
```

The immutable, validated result of `freeze()`.

Not a `@value`: it is never nested in a record, and `tables` is keyed by `Id`,
outside the closed set `@value` enforces on its fields.

Everything reachable from a `Model` is deeply immutable, checked at freeze, not
assumed. `tables` stays generic here (`kind -> id -> record`); `vocab` adds typed
accessors (`items(model)`, `ports(model)`, ...) over it. `digests` holds one digest
per registered namespace, so a change to `layout.*` records leaves the `core` and
`facet` digests alone; `digest` combines them (design/kernel-model.md 5.6).
