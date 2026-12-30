# Building a design

> Offline copy. Read the official docs for your version at https://fransys.bondahl.no/X.Y.Z/ (X.Y.Z is `fransys.__version__`), or https://fransys.bondahl.no/X.Y.Z/llms.txt. Use this copy only offline.

`fr.build`, `fr.check` and `fr.write` are the three pipeline functions. This page says what each
does and where each can fail.

Needs: a design ([Authoring a design](authoring.md)) and, for drawings, a document ([Add documents to a build](documents.md)).

`build` takes the design (and any documents), merges them into a model and runs the passes, the
validators, and layout when there is a document. `check` collects every finding about a built model, including some
`build` never sees, and places the system overview (`overview.html`). `write` writes the model's exports to a directory. If any finding is an
`ERROR` it raises `BuildFailedError`, writes no export, and deletes the files an earlier `write` listed there.
`settings=fr.settings(...)` sets the build's paper (settings.md).

## Where a build can fail

Four stages fail differently. A design call the builder refuses raises `fr.AuthorError` at that call.

**1. Loading a part library.** `fr.design(...)` and `fr.parts(...)` lint every library they load
and raise `PartLibraryError` if linting finds an `ERROR`.

**2. The build itself.** `fr.build(d, *documents)` merges the design with the documents, then
freezes the result into a `Model`. Two structural problems can raise here.

- `MergeConflictError`, when two records share one id with different content. It can raise at the second call that creates the record.
- `FreezeError`, when freezing finds one or more structural problems inside the merged records: a
  dangling reference, a bad value, or a missing required field. It aggregates every problem it
  found in `.errors`, so one pass fixes a batch.
  `str(e)` is the count; each problem, with the file and line that made its record, prints below it (`e.__notes__`).

A consumer meets this with two instances of one unit release with different content.

```python title="design.py"
from typing import NamedTuple

import fransys as fr


class Io(NamedTuple):
    X1: fr.Device


@fr.unit("demo-io-board", revision=1, interface_version=1, date="2026-09-27", text="First", by="OJB")
def board_a(d):
    return Io(d.device("X1", "DEMO-CONN-2P", interface=True))


@fr.unit("demo-io-board", revision=1, interface_version=2, date="2026-09-27", text="First", by="OJB")
def board_b(d):
    return Io(d.device("X1", "DEMO-CONN-2P", interface=True))


conflict_design = fr.design("demo_parts")
conflict_design.add(board_a, "U1")

try:
    conflict_design.add(board_b, "U2")
except fr.MergeConflictError as e:
    assert "two different records share one id" in str(e)
    assert e.origin_a.file == e.origin_b.file
    assert e.origin_a.line != e.origin_b.line
else:
    raise AssertionError("expected MergeConflictError")
```

Both declare the release `demo-io-board`, revision 1, but with a different `interface`, so they
conflict instead of deduplicating. `e.origin_a` and `e.origin_b` name the call sites.

`fr.build(d)` always carries the design's part library. Only `d.draft()` leaves it out; building
that shows what a missing library does.

```python title="design.py"
d = fr.design("demo_parts")
x1 = d.device("X1", "DEMO-CONN-2P")

try:
    fr.build(d.draft())  # the authored records without the library
except fr.FreezeError as e:
    assert len(e.errors) == 4
else:
    raise AssertionError("expected FreezeError")
```

The missing library leaves four references dangling, one `RefError` each. `e.errors` holds all four.

Any other exception out of `build` is a Fransys bug; report it as a field case.

**3. The validators.** Every domain validator runs inside `build`, but an `ERROR` finding from
one of them does not raise. It comes back in `fr.check(result)` and stops layout: the model is returned numbered but unlaid.

**4. `write`.** `write` computes `fr.check(result)` itself and raises `BuildFailedError` if any
finding in it is an `ERROR`, before touching `out_dir`. See below.

## Size limits

A design past a limit is refused with `LIMIT_EXCEEDED`; `fr.parallel` raises `fr.AuthorError`.

| what | limit |
|---|---|
| one name, designation | 24, 60 characters |
| units inside units | 4 levels |
| pins on one box or plug, terminals in one strip | 200, 300 |
| wires at one pin (not a strip terminal), members of one parallel group | 24 |
| cores in one cable | 100 |

## `fr.check(result)` is the one list of findings

`fr.check(result)` returns every finding about a built model: the PLC and numbering passes, the
validators, layout and the board check, plus the drawing and PDF checks when it holds a document.

A cabinet with no device in it has nothing to draw. Its document holds its list pages, and
its empty lists are reported:

```python title="design.py"
from pathlib import Path

d = fr.design("demo_parts")
cabinet_cover = Path("cabinet.md")
cabinet_cover.write_text("# Cabinet\n")
c1 = d.location("C1", "Cabinet")
K = fr.PageKind
pages = (K.COVER, K.SCHEMATIC, K.NOTES, K.PAGE_INDEX, K.PLC_LIST, K.TERMINAL_LIST, K.CONNECTOR_LIST, K.PARTS_LIST)
doc = fr.document("cabinet", c1, pages=pages, cover=cabinet_cover)

result = fr.build(d, doc)
assert len(fr.check(result)) == 5
```

`fr.check(result)` holds four `DOCUMENT_EMPTY_LIST` `INFO` findings and one `ERROR`, `DOCUMENT_NO_DRAWINGS`,
that only the drawing and PDF checks find. The cabinet holds nothing, so the document has no drawing.

`write` runs the same check internally, so it raises on those errors:

```python title="design.py"
try:
    fr.write(result, Path("out"))
except fr.BuildFailedError as e:
    assert len(e.findings) == 1
    assert all(f.severity is fr.Severity.ERROR and f.fix for f in e.findings)
else:
    raise AssertionError("no error")
```

`e.findings` holds only the `ERROR` findings, and this build writes nothing to `out_dir`.
`write` has no `allow_errors`, `force` or `draft` parameter.

## `fr.report(result)` prints them for a person or an agent

`fr.report(result)` returns one text of `fr.check(result)`. Its first line counts the errors,
warnings and notes. Each `ERROR` and `WARNING` follows with its message, one `at:` line per
subject (the authoring call's `file:line`), its fix, and its row's URL. The notes come last,
counted per code on one line.

```python title="design.py"
text = fr.report(result)
assert text.startswith("build: 1 error, 0 warnings, 4 notes\n")
assert "  see: https://fransys.bondahl.no/" in text
assert "/guide/findings-pdf/#document_no_drawings\n" in text
assert text.endswith("notes: DOCUMENT_EMPTY_LIST 4\n")
```

The fix and the URL come from the code's row in [`findings.md`](findings.md). Print the report on every build.

## Which route carries which finding

| route | carries | when you read it |
|---|---|---|
| `result.findings` | What `fr.build` collected: the PLC and numbering passes, the validators and layout. | After `fr.build`. |
| `fr.check(result)` | `result.findings` plus the KiCad, PDF and render checks, errors first. | Any time after `fr.build`. |
| `fr.report(result)` | The text of `fr.check(result)`, with each fix and the URL of its findings row. | Any time after `fr.build`. |
| `fr.BuildFailedError.findings` | The `ERROR` findings of the `fr.write` or `fr.release` run that raised. `fr.release` adds its checks. | When the call raises. |

## No document, no layout

Layout exists only to draw documents. A build with no `Document` draft skips layout; there is no flag.

```python title="design.py"
result = fr.build(d)  # no document this time
codes = sorted(f.code for f in fr.check(result))
assert codes == []

written = fr.write(result, Path("out"))
assert sorted(p.relative_to("out").as_posix() for p in written) == [
    "data/bom.csv",
    "data/cables.csv",
    "data/cores.csv",
    "data/designations.csv",
    "data/plc.csv",
    "data/wires.csv",
    "overview.html",
]
```

`fr.export_names(result, *, unit=None)` gives the name `write` gives each export, by `(kind, subject)`,
writing nothing. A kind is `bom`, `plc`, `wires`, `designations`, `overview`,
`cables`, `cores`, `terminals` or `connectors` (subject `None`); `wago` with the rack's id; `pdf` or `ring_out` with the document's id. `page_svg` and `page_dxf` take the page's id and need `[export] page_svgs` or `page_dxf`. The key is a tuple: `("bom", None)` for a whole-set file, `("pdf", <document id>)`
for a document.

```python title="design.py"
names = fr.export_names(result)
assert names[("bom", None)] == "data/bom.csv"
assert [key for key in names if key[0] == "pdf"] == []  # no document: no ("pdf", id) key
assert sorted(names.values()) == sorted(p.relative_to("out").as_posix() for p in written)
```

With no document, `check` runs no drawing or PDF checks, and `write` writes no PDF.

## Export file names

One function builds every export name, so a script never constructs its own. The `v` prefix
appears only in file names, never in a title block or history table. The names have no option or template.

- **The set prefix.** Every file belongs to one set: the unit written (`unit=U`) or the
  system (`unit=None`). The prefix is `<set name>-v<V>.<R>`, the set's name plus its version and
  revision as they print. A unit's name is its release name
  (`demo-io-board-v1.1`); the system's is the project's number (`EX-1-v1.1`). A system write of
  a model with no project record has no prefix: its own files keep bare names (`bom.csv`).
- **Prefix, kind, fragment.** A name is `<prefix>[-<kind>][-<fragment>].<ext>`:
  `demo-io-board-v1.1-bom.csv`, and per PLC rack `demo-io-board-v1.1-wago-U1.xml`.
- **Lists.** `terminals.csv` holds every strip, `connectors.csv` every board.
- **Where each list is.** A unit's cables are in its own `cables.csv`, which the default `fr.write` also writes into `<out_dir>/units/<unit name>/`. `fr.export_names(result)` names them as `("units/<unit name>/<kind>", subject)`. A name with several instances writes lists only, with no cell naming a thing outside the unit; its PDF comes from a build of the unit alone (UNIT-DESIGN-SET).
- **A PDF is named by its subject, not its cover file.** The set's own document is
  `<prefix>.pdf`. A document of an item or location inside
  the set adds that subject's fragment. A document whose subject is a unit takes that unit's
  name in every write, so `out/all/` holds `EX-1-v1.1.pdf` beside `cabinet-v2.1.pdf`. A whole-model write adds each placement's instance tag
  (`cabinet-v2.1-P1.pdf`); a unit's own write names its PDF bare. Untagged instances of one release clash.
- **The `data/` folder.** Every CSV and XML export goes into `<out_dir>/data/`, `changes.csv` included;
  the PDFs, `overview.html` and `changes.md` stay in `out_dir`. `fr.export_names` gives the path from `out_dir` (`data/EX-1-v1.1-bom.csv`).
- **The list file.** `write` records its files in `<out_dir>/.fransys-written`, and the next `write` there deletes exactly those, so a renamed unit leaves nothing behind. A build that raises deletes the listed files too. Your own files stay; one at the path of a new export, not in the list, raises `fr.FransysError`.
  In a folder with no list, `write` deletes nothing and gives one `UserWarning` naming the other export-like files, for you to delete the ones you did not make by hand.
- **Path arguments.** `out_dir`, `intermediates`, `releases` and `into` take a `pathlib.Path` that is not a file; `fr.verify` and `fr.rebaseline` also need their folder to exist.
- **Build times.** `result.times` holds each build step's CPU and wall seconds; `print(result.times)` shows one line per step. With `intermediates=`, `write` also saves `build-times.json` there; `out_dir` never holds it.
- **Releases.** `fr.release` writes the same paths, and its manifest lists them (`data/...`).
  A release stored before `data/` keeps its flat paths and verifies.
- **Changes in the overview.** `fr.write(result, out_dir, releases=into)` takes the folder you pass
  to `fr.release`. When it holds a release of the system (at the model's revision, else the previous), `overview.html` gains a Changes switch that marks what changed since it. With no folder, no stored release or a unit write, there are no changes.
  Without `releases`, or with no release there, the page has no such switch.

Every file `write` writes is UTF-8 without a byte order mark, with `\n` line ends, on every OS.

## No export ever carries an error

Any `ERROR` in `fr.check(result)` blocks every export into `out_dir`. A build with an `ERROR`
writes no page SVG into `intermediates` either: fix the `ERROR` first. A
build with no `ERROR` draws its schematic pages into `intermediates`, when given.

## Frozen baselines

Releasing, the change list, verifying and pinned designations are in [release-baseline.md](release-baseline.md).

## Point a finding past a helper

A finding names the file and line of the call that authored the thing. Set `__tracebackhide__ = True`
in a helper that builds a repeated circuit, and the finding names the helper's caller.

```python title="design.py"
import fransys as fr


def lamp_pair(d, first, second):
    __tracebackhide__ = True
    return d.device(first, "DEMO-LAMP-24"), d.device(second, "DEMO-LAMP-24")


d = fr.design("demo_parts")
h1, h2 = lamp_pair(d, "H1", "H2")
result = fr.build(d)
assert fr.tag(result, h1) == "-H1"
```

## Read a model id

`Q1.id` and `Q1.coil.id` give the model id of a device and a function, as `Finding.subjects` and a page SVG name them.
`fr.tag(result, Q1)` gives the device's printed tag after the build. Never wire with ids.

## Related

- [Release and verify a frozen baseline](release-baseline.md): freezing what a build wrote.
- [Finding codes](findings.md): every code a build can report.
