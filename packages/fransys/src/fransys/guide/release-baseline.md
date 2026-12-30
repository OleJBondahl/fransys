# Release and verify a frozen baseline

> Offline copy. Read the official docs for your version at https://fransys.bondahl.no/X.Y.Z/ (X.Y.Z is `fransys.__version__`), or https://fransys.bondahl.no/X.Y.Z/llms.txt. Use this copy only offline.

A release writes a frozen baseline into a folder you commit. This page covers releasing,
the change list, verifying, listing the releases and fixed designations.

Needs: a design with a unit and its document, and [Building a design](build.md).

The examples on this page share this setup.

```python title="release.py"
from pathlib import Path
from typing import NamedTuple

import fransys as fr


class Io(NamedTuple):
    X1: fr.Device


cabinet_cover = Path("cabinet.md")
cabinet_cover.write_text("# Cabinet\n")
```


## Releasing a frozen baseline

`fr.release(result, into, *, unit=None)` writes one unit's (or the whole system's) frozen
baseline. It has its document set, as `write` would for that unit, plus a canonical
listing and a manifest of file hashes and package/tool versions. The target
is `<into>/<unit release name>/<version>.<revision>/`, or `<into>/<project number>/<version>.<revision>/`
for the system (`unit=None`). Every check runs first -- the same gate `write` uses,
plus five checks of its own -- and any `ERROR` writes nothing. The manifest lists every Fransys workspace
package with its version.
The listing holds the items, nested units, boundary, conductors, mated connectors and nets, so a moved plug is a change.

```python title="release.py"
def board(revision, *, spare=None):
    """One unit design: the release `demo-io-board`, X1 on its boundary, X3, an optional spare."""

    @fr.unit(
        "demo-io-board", revision=revision, interface_version=1, date="2026-09-27", text=f"Revision {revision}", by="OJB"
    )
    def io_board(d):
        x1 = d.device("X1", "DEMO-CONN-2P", interface=True)
        d.device("X3", "DEMO-CONN-2P")
        if spare:
            d.device(spare, "DEMO-CONN-2P")
        return Io(x1)

    release_design = fr.design("demo_parts")
    release_design.add(io_board, "U1")
    return release_design


doc = fr.document("demo-io-board", "demo-io-board", pages=(fr.PageKind.COVER, fr.PageKind.SCHEMATIC), cover=cabinet_cover)
release_result = fr.build(board(1), doc)
assert not [f for f in fr.check(release_result) if f.severity is fr.Severity.ERROR]

target = fr.release(release_result, Path("releases"), unit="demo-io-board")
assert target == Path("releases") / "demo-io-board" / "1.1"
assert (target / "baseline" / "listing.json").exists()
assert (target / "baseline" / "manifest.json").exists()

# releasing the same, unchanged model again writes nothing new
same_target = fr.release(release_result, Path("releases"), unit="demo-io-board")
assert same_target == target
```

A unit placed several times cannot be released by its name: `fr.release` raises and writes nothing, so build the unit alone, with its own document, and release that build.

An unchanged release is a no-op. A released
revision is frozen: releasing a unit again with different content raises `BuildFailedError` naming
`REVISION_ALREADY_RELEASED` instead of overwriting it (see `findings-validators.md`). Commit the files in your own repo, beside the design script.

A container rebuilt against an old child release uses the child's old source from git. Fransys loads no frozen child.
A history entry that names a revision never released is `RELEASE_HISTORY_UNRELEASED`; `units.md` has the rule.

## Getting the change list

`fr.diff(result, into, *, unit=None, against=None)` gives the Markdown change list from a
stored release to the model as it stands now, without writing anything: use it during a revision. `release()` writes the same text into `changes.md` (and the same rows
into `data/changes.csv`) once a previous release exists; the first release of a unit gets neither
file. A unit's change list is relative to the unit, so a place that holds all of its items, added or removed, shows no change.

```python title="release.py"
second_result = fr.build(board(2, spare="X2"), doc)
assert not [f for f in fr.check(second_result) if f.severity is fr.Severity.ERROR]

preview = fr.diff(second_result, Path("releases"), unit="demo-io-board")
assert "Added `-X2`" in preview

second_target = fr.release(second_result, Path("releases"), unit="demo-io-board")
assert (second_target / "changes.md").read_text(encoding="utf-8") == preview
assert (second_target / "data" / "changes.csv").exists()
```

`against=` names a released revision's folder (`"1.1"`) to diff against. The default is the model's
own release if stored, else the previous one; `fr.diff` raises `FileNotFoundError` when neither exists. A renamed item shows as one `Renamed` line.

## Checking a baseline stays true

`fr.verify(result, baselines) -> tuple[Finding, ...]` reruns `release`'s `BASELINE_DIFFERS`
comparison for every unit instance (and the system, when the model has a project) with a stored
baseline. It writes nothing, and `fr.write` never calls it: run it in a test guarding a released revision.
It also compares the stored revision entry: a text, date or signature changed after the release is a
`BASELINE_DIFFERS`. Restore the entry, or cut a new revision.

```python title="release.py"
assert fr.verify(second_result, Path("releases")) == ()

third_result = fr.build(board(2, spare="X9"))  # X2, mistagged X9
third_errors = [f for f in fr.check(third_result) if f.severity is fr.Severity.ERROR]
assert third_errors == [], third_errors

findings = fr.verify(third_result, Path("releases"))
assert [f.code for f in findings] == ["BASELINE_DIFFERS"]
```

`second_result` is unchanged, so `verify` gives nothing. `third_result` shares revision `2` but its
spare connector's tag differs from `1.2`, so `verify` catches the drift. A unit with no baseline is not reported.

When a child moved release, `BASELINE_DIFFERS` names it right after `units`, as in
`demo-cabinet 1.1 differs from its released baseline in: units (demo-io-board revision 1.1 → 1.3)`.
It names direct children only; a grandchild's move shows in its parent's finding.

`verify` also re-hashes every release file under `baselines`, with no model needed.
`RELEASE_FILE_CHANGED` means a listed file's bytes differ, an unlisted file is present or the manifest does not parse. `RELEASE_FILE_MISSING` means a listed file, or the manifest, is gone.
A text file (`.csv`, `.json`, `.md`, `.xml`, `.html`, `.txt`) differing only by CRLF line ends passes,
so a Windows checkout does.

After an upgrade that moved a printing rule, `fr.verify` gives `BASELINE_RULES_MOVED_NOTE` (INFO) for each release cut by an older Fransys and `fr.release` refuses over one. Run `fr.rebaseline(result, Path("releases"))` once and commit the rewritten `listing.json` and `manifest.json`; the exports are untouched.

```python title="release.py"
found = fr.verify(second_result, Path("releases"))
if any(f.code.startswith(("BASELINE_RULES_MOVED", "BASELINE_ROWS_UNCHECKED")) for f in found):
    fr.rebaseline(second_result, Path("releases"))  # commit the rewritten baseline files
assert fr.verify(second_result, Path("releases")) == ()
```

Rebaseline only on `BASELINE_RULES_MOVED_NOTE`.
A release cut before `listing_version` 25 stored no facts (descriptions, titles, cover text and other authored fields), so they are not compared: rebaseline on the unchanged design.

## Listing the releases

`fr.releases(root) -> tuple[Release, ...]` reads every `<name>/<version>.<revision>/` folder under
`root`, in name order, then integer version and revision. A
`Release` has `name`, `version`, `revision`, `interface`, `listing_digest`, `packages`, `part_libraries`,
`warnings`, `nested`, `files`, `path`. `nested` holds `(name, version, revision,
`listing_digest`)` entries; `packages` and `part_libraries` hold `(name, version)`; `warnings` hold
`(code, subjects, message)`; `files` holds `(path, sha256)`. No manifest: empty fields. A broken one raises `ValueError` naming the file; an older one has no `warnings`.

```python title="release.py"
listed = fr.releases(Path("releases"))
assert [(r.name, r.version, r.revision) for r in listed] == [
    ("demo-io-board", 1, 1),
    ("demo-io-board", 1, 2),
]
assert listed[0].interface == "1"
pins = {p.name: p.version for p in listed[0].packages}
libraries = {p.name: p.version for p in listed[0].part_libraries}
assert all(w.code and w.message for w in listed[0].warnings)  # w.subjects: printed texts

# Which parents to bump: a release whose pin of a child is older than the child's latest release.
latest = {r.name: (r.version, r.revision) for r in listed}
stale = [
    (r.name, f"{r.version}.{r.revision}", pin.name)
    for r in listed
    for pin in r.nested
    if latest.get(pin.name) not in (None, (pin.version, pin.revision))
]
assert stale == []
```

The policy stays yours: tag names, who releases and which findings block.

## Keeping designations fixed across revisions

`fr.build(d, *documents, releases=None)` takes a keyword-only `releases`, the same root `fr.release`
writes into. At `None` (the default), numbering is free. Given the releases root, `build` reads each unit's
released numbering before assigning new tags. An item still in the same group keeps the number it was released with. A number
freed by a removed or moved item is never handed to a different item within that unit's
version. An authored tag that equals a pinned or reserved number is `DESIGNATION_DUPLICATE`
(see `findings-build.md`). Releasing without
`releases=` still catches a moved number, as `DESIGNATION_MOVED`.

A released name may be no legal label today, such as `AB-01`. It is not seeded. Give the item a new
designation and write `name="AB-01"`. The change list then shows one renamed line. A later
revision of the same version does not release this: it gives `DESIGNATION_MOVED`. Release the renamed
item under a new version.

## Related

- [Building a design](build.md): the build you release.
- [Write a unit](units.md): revisions and history.
