# Settings (`fr`)

The `fr` names that [Settings](../../guide/settings/index.md) covers.

## Functions

### settings

```python title="Signature"
def settings(path: str | Path | None=None, *, paper: Mapping[PageKind, str] | None=None) -> Settings
```

Core: our defaults with a consumer's TOML file on top, key by key, and `paper=` per kind.

`path` is a settings file naming only what differs from our defaults; `None` gives our
defaults. `paper` maps a `PageKind` to a paper format's name, such as
`{fr.PageKind.BLOCK_DIAGRAM: "A2"}`; it is the one spelling of a paper per drawing type, and
a per-kind key in the TOML file raises. The formats are `A3` and `A2`, all landscape, and no others.
Does not build, write a file or touch the environment; it reads the TOML files only.

Raises:
    SettingsError: the file is missing, has an unknown key, a value of another type than
        ours, a key outside the overridable tables, or `paper` names an unknown format. The
        message names the file, the key and the keys known there.

## Classes

### BuildResult

```python title="Signature"
class BuildResult
```

A frozen, laid-out model, every finding collected while building it and its `Settings`.

Only `fr.build` makes one: calling `BuildResult(...)` raises `FransysError`, since a hand-made
result carries no real findings and would let `fr.write` skip the ERROR policy. Read it and
annotate with it. The seal binds the very model and findings `fr.build` made, so
`dataclasses.replace` with a changed `model` or `findings` raises `TypeError` too.

### FransysError

```python title="Signature"
class FransysError
```

A bad argument to a facade call: a wrong type (`TypeError`) or a bad value (`ValueError`).

### PageKind

```python title="Signature"
class PageKind
```

A kind of page in a document, in the one canonical page order.

Declaration order is the canonical order: the cover, the drawings, then the notes, the index
and the lists. A document's pages are its preset's pages plus `add`, minus `remove`, in this
order, so no project specifies one. The set is closed.

### Settings

```python title="Signature"
class Settings
```

Every setting of one build: our defaults, then the consumer's file, key by key.

`paper` holds `default` (a format name) and `formats` (name to the sheet's numbers);
`paper_by_kind` names a format for one `PageKind`. `pdf`, `look` and `layout` hold the other
tables. `font` is empty for our font, else `name` and the two font
`files` paths. A key in `pdf`, `look` or `layout` raises only when it is unknown or of another
type than ours. `table(name)` gives any merged table of our TOML files; `table_names` lists them. Make one with
`fr.settings()`, pass it to `fr.build`.

### SettingsError

```python title="Signature"
class SettingsError
```

A settings file or `paper=` is wrong; the message names the file, the key and the fix.

## Constants

### layout

```python title="Signature"
layout: _LayoutVerbs
```
