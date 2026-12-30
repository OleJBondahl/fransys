# `fr` functions

The `fr` names that [`fr` functions](../../guide/keywords-output/index.md) covers.

## Functions

### build

```python title="Signature"
def build(*drafts: Draft | Design, releases: Path | None=None, settings: Settings | None=None) -> BuildResult
```

Output: merge, freeze and lay out drafts or a `Design` into a `BuildResult`.

Runs PLC allocation, numbering, every validator and layout, collecting each pass's findings.
The schematic lays out only when no `ERROR` was found and a `Document` keeps a SCHEMATIC
page; a symbol with no port for a model port becomes one `SYMBOL_TERMINAL_MISSING` `ERROR`. `releases` seeds
numbering pins from that release root; `None` numbers freely. `settings` is `fr.settings(...)`;
`None` takes our defaults. Raises `FreezeError` on a structural problem in the merged draft.

Does not write files, run `check` or raise on findings; does not seed pins when `releases`
is `None`.

### check

```python title="Signature"
def check(result: BuildResult) -> tuple[Finding, ...]
```

Output: collect every finding about a built model.

They are `build`'s, plus the KiCad, PDF and render checks.

Findings come back ordered `ERROR`, `WARNING`, `INFO`, then by `(code, subjects, message)`,
each message already run through `describe` so subjects read `file:line (key)`. The PDF and
render checks run only on a laid-out model (no `ERROR`, at least one `Document`); the KiCad
check always runs.

Does not raise on findings, write files or draw a page for a model that was never laid out.

### design

```python title="Signature"
def design(*libraries: str | ModuleType, location: str | None=None, wiring: Mapping[WiringRow, RowValue] | None=None) -> Design
```

Core: start a `Design` from part libraries or generated parts modules.

Each library is checked fresh.

`location` names the first location, as a bare tag. `wiring` maps rows (`fr.DC_SUPPLY`, ...)
to a colour or a (colour, size): it replaces those IEC 60204-1 default rows for the design.

Does not write files, build, or create devices.

### diff

```python title="Signature"
def diff(result: BuildResult, baselines: Path, *, unit: object=None, against: str | None=None) -> str
```

Output: return the Markdown change list from a stored release to the model as it stands now.

By default `a` is the release stored at the model's current revision, else the previous
released revision; `against="1.3"` names a sibling `<version>.<revision>` folder directly.
`unit` resolves as in `release`. Raises `FileNotFoundError` when no release is found,
`TypeError` or `ValueError` for a bad `unit`.

Does not write files; does not guess a release by likeness.

### document

```python title="Signature"
def document(name: str, covers: object, *, pages: tuple[PageKind, ...], cover: Path | None=None, logo: Path | None=None, notice: str='') -> Draft
```

Output: author a document record from a name, what it covers, its pages and a cover file.

Returns a `Draft`. `name` is the file's name and the document's key: two documents with one name
are refused. `covers` is what `d.location(...)` returns, a unit release name (`str`), a unit
Scope or `d.add` result, a unit or location `Id`, a tuple of cables and harnesses, or `None` (the whole system).
`cover` is required when `pages` holds `COVER` and refused when it does not; its optional
`<stem>.notes.md` gives the NOTES page. Reads both (a missing cover raises `FileNotFoundError`)
and the optional `logo` SVG for the title block; `notice` is the title block's IP notice.
A `str` path, a `pages` that is no tuple of `PageKind` or a logo that is no SVG raises `FransysError`.

Does not build, render or read files at render time; has no `notes` argument.

### export_names

```python title="Signature"
def export_names(result: BuildResult, *, unit: object=None) -> dict[tuple[str, Id[Any] | None], str]
```

Read: the path from out_dir that `write` gives each export of `result`, by `(kind, subject)`.

A kind is `"bom"`, `"plc"`, `"wires"`, `"designations"`, `"overview"`, `"cables"`, `"cores"`, `"listing"` or `"nets"`
(subject `None`), `"terminals"`, `"connectors"` or `"wago"` (the strip, board or rack id), or
`"pdf"` or `"ring_out"` (the document id), or `"page_svg"` or `"page_dxf"` (the page id). `unit=` is `write`'s.
Without it the names also hold each unit set's files, kind
`"units/<unit name>/<kind>"` and path `units/<unit name>/...`, as `write` puts them. Writes nothing and compiles no PDF; raises what
`write` raises for a bad `unit` or a name two subjects share (`ExportNameClashError`).

Does not write a file, compile a PDF or run `check`.

### lint

```python title="Signature"
def lint(*libraries: str) -> tuple[Finding, ...]
```

Read: lint part libraries by import name and return their findings.

Each root resolves as in `parts`; findings come library by library, in the order given, with
the part file and line already in the message. Zero libraries give `()`.

Does not build a model, load a library into a Draft or raise on findings.

### origin

```python title="Signature"
def origin(result: BuildResult, text: str) -> tuple[Origin, ...]
```

Read: the source lines behind a `data-item`, `data-function`, `data-group` or `data-port` value of a page SVG.

The record's line, then for a port its net's wiring lines. Other text raises `FransysError`.
Does not take a designation or a drawn `id`, and writes nothing.

### parts

```python title="Signature"
def parts(*packages: str) -> Draft
```

Detail: load part libraries by import name and merge them into one `Draft`.

For a draft that holds only parts, to merge beside other drafts. Try `fr.design(...)` first:
it loads its libraries itself.

Each name is an installed part-data package, loaded through `fransys_parts.load`. Zero
names give an empty Draft. Pass the result to `build` beside other drafts.

Does not build, lint or freeze; does not accept a folder path (use an import name).

### parts_module

```python title="Signature"
def parts_module(*sources: str) -> str
```

Detail: the text of the typed parts module for the libraries `sources` name.

For typed part classes in your editor. Try `fr.design(...)` with an MPN string first.

Does not write a file: `python -m fransys parts-module` does.

### readability

```python title="Signature"
def readability(result: BuildResult) -> DrawnReading
```

Read: one row of counts for each page drawn in `result.drawings`, in their order.

A page row names its unit and counts its symbols, markers, fill, wire crossings, bends and
length, texts struck by a wire and text overlaps. An error build has no drawings and gives no
rows. Pure.

Does not write a file, lay the pages out again or raise on findings.

### rebaseline

```python title="Signature"
def rebaseline(result: BuildResult, baselines: Path, *, unit: str | Id[ModelUnit] | None=None) -> tuple[Path, ...]
```

Output: re-cut every stored baseline the current rules print differently, once.

Rewrites `baseline/listing.json` and `baseline/manifest.json` of each release under
`baselines` that `verify` notes with `BASELINE_RULES_MOVED` or `BASELINE_ROWS_UNCHECKED`,
children before parents, and returns those folders (`()` when nothing moved). The manifest
keeps the old digest, listing version and `fransys` in a `rebaselined` record. `unit=None`
covers every unit and the system with a stored baseline; a unit covers it and the units below.
Raises `BuildFailedError` and writes nothing when a real row changed (`BASELINE_DIFFERS`), a
baseline is too old, or a release file is not as released.

Does not write an export or `numbering.json`.

### release

```python title="Signature"
def release(result: BuildResult, into: Path, *, unit: object=None) -> Path
```

Output: release a unit, or the system, as a frozen baseline under `into`.

Writes `<into>/<name>/<version>.<revision>/`: the unit's exports as `write` makes them,
`baseline/` (listing, model, manifest) and, after a first release, `changes.md` and
`changes.csv`. Runs the same gate as `write` plus the release checks: any `ERROR`
raises `BuildFailedError` and writes nothing. An identical stored listing text returns the
existing path untouched. Files are built in a temporary sibling and renamed, so a failure
leaves nothing behind.

Does not release when `check` finds an ERROR; does not overwrite an identical release.

### releases

```python title="Signature"
def releases(root: Path) -> tuple[Release, ...]
```

Output: every release folder under `root`, read from its manifest.

They come in name, version, revision order.

`root` holds `<name>/<version>.<revision>/` folders, as `fr.release` writes them. Versions and
revisions sort as integers. A folder with no manifest is listed with empty `interface`,
`listing_digest`, `packages`, `part_libraries`, `warnings`, `nested` and `files`. A missing `root` gives `()`.

Raises:
    ValueError: a manifest does not parse or lacks a key; the message names its path.

Does not write files, check a file's hash or read any model.

### report

```python title="Signature"
def report(result: BuildResult) -> str
```

Output: one text of `fr.check(result)`.

It holds a summary line, each ERROR and WARNING, then the notes.

Each ERROR and WARNING prints its message, then an `at:` line per subject, its own `fix` and
the URL of its code's findings row. INFO notes print counted per code on one line.
The text only reads the findings and their `CodeInfo`; it adds no rule of its own.

Does not write files, raise on an ERROR, or drop a finding.

### tag

```python title="Signature"
def tag(result: BuildResult, thing: Device | Terminal | TerminalBlock | Cable | str) -> str
```

Read: the tag of a device, terminal or cable as the drawings of the whole design print it, such as `-U1-K1`.

`thing` is a device, terminal or cable handle, or a `data-item` or `data-port` value of a page SVG, as a `result.drawings` row lists.
A unit's own documents print it without the unit's part. A thing that prints no tag, or other text, raises `FransysError`.
Does not take a function or a group, and writes nothing.

### unit

```python title="Signature"
def unit(name: str, *, revision: int, interface_version: int | str, date: str, text: str, by: str, checked: str='', approved: str='', version: int=1, title: str='', number: str='', history: Sequence[Mapping[str, str | int]]=()) -> Callable[[Callable[..., R]], UnitDef[R]]
```

Core: make a function the unit release `name`.

It takes a child design and returns its interface.

The interface is an instance of a `typing.NamedTuple` class, one field per boundary.

Does not build anything: `d.add(fn, "U1")` does. `history` entries take `d.revision`'s keywords.
A `history=` entry with no `version` is numbered as this unit's own `version`; two entries of
one version and revision must match, else `d.add` raises (`AuthorError` for the unit's own
current revision or one instance's second writing, `MergeConflictError` across instances).

### verify

```python title="Signature"
def verify(result: BuildResult, baselines: Path) -> tuple[Finding, ...]
```

Output: return the `BASELINE_DIFFERS` `ERROR`s of every unit instance, and the system, that drifted.

Compares the rebuilt listing and revision entry with the stored ones under `baselines`, for every
unit and for the system when the model holds a `Project`; the listing under the rules of the
`fransys` that cut it. A rule that moved since gives `BASELINE_RULES_MOVED` (INFO), one too old to know `BASELINE_TOO_OLD`.
The model digest is never compared.
Also re-hashes every release file: `RELEASE_FILE_CHANGED`, `RELEASE_FILE_MISSING`.
Meant for a consumer's test, wherever they want it.

Does not write files, release or gate `write`; does not report a unit with no stored baseline.

### write

```python title="Signature"
def write(result: BuildResult, out_dir: Path, *, unit: object=None, intermediates: Path | None=None, releases: Path | None=None) -> tuple[Path, ...]
```

Output: write a built model's exports into `out_dir` and return their paths, the system set sorted, then each unit's.

Writes CSV reports, WAGO XML, overview HTML, one PDF per document and, if `[export] reports` names
`ring_out`, one `.xlsx` for each document with drawings, and each schematic page as SVG (`[export] page_svgs`) or DXF (`page_dxf`);
`unit=` restricts them to that unit's own set (no `overview.html`); without it each unit's own set is also
written into `units/<unit>/`. Intermediates (SVGs, netlists, `.typ`
sources) go only to `intermediates`, if given. `releases` is a release root as `release`'s
`into`: with a stored release of the system there, `overview.html` marks what changed since it.
`out_dir/.fransys-written` lists what the write made; the next one deletes exactly those files.
With no list, nothing is deleted and a `UserWarning` names other export-like files. Any `ERROR`
in `check(result)` raises `BuildFailedError`, writes no export and deletes the listed ones.
Also raises `ExportNameClashError`, `TypeError` or `ValueError` for a bad `unit`.

Does not delete or overwrite a file in `out_dir` that its list does not name (`FransysError`).
