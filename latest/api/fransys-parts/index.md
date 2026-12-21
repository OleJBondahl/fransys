# Use a part library (`fr`)

The `fr` names that [Use a part library](../../guide/parts/index.md) covers.

## Classes

### Draft

```python title="Signature"
class Draft
```

The only mutable type in the repo. Collects records before `freeze()`.

Accepts a duplicate `add` of identical content as a no-op; a conflicting `add` under
the same id raises `MergeConflictError` immediately, naming both origins. Nothing here
depends on the order things were added in: the accessors sort. A draft that raised is
to be discarded, not repaired.

### Finding

```python title="Signature"
class Finding
```

One reported engineering problem: one shape for every domain validator.

`code` is a stable `UPPER_SNAKE` string (e.g. `NODE_UNREALISED`), listed in the module
that emits it. `subjects` names the ids the finding is about, stored in `Id` order so
that neither the order a validator happened to find them in nor a repeat matters.

Attributes:
    code: A stable `UPPER_SNAKE` string identifying the kind of problem (e.g.
        `NODE_UNREALISED`), listed in the module that emits it.
    severity: How much this finding should block a downstream output.
    subjects: The ids this finding is about, stored once each, in `Id` order.
    message: The human-readable text of the finding.
    fix: The pasteable text that clears it, `<valid values>. Write: <corrected call>`,
        from the code's `CodeInfo.filled`. Empty only on an INFO note.

### PartLibraryError

```python title="Signature"
class PartLibraryError
```

A part library failed `lint`; `findings` holds every finding of that run.

Warnings included, not only the `ERROR`s that triggered the raise: a caller
fixing the library wants the whole report, not a partial one.
