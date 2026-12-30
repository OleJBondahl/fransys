# Find the call for a task

> Offline copy. Read the official docs for your version at https://fransys.bondahl.no/X.Y.Z/ (X.Y.Z is `fransys.__version__`), or https://fransys.bondahl.no/X.Y.Z/llms.txt. Use this copy only offline.

Fransys is a Python toolkit for authoring electrical cabinet and harness designs and
producing their schematics, parts lists and manufacturing exports from one model. This page
lists every consumer task with its one spelling. The Get started page has the install and a first script.

Fransys is in Beta: the API may change between minor versions until 1.0.0, and each release's guide says what changed.
Paste the block in [AGENTS.md](AGENTS.md) into your project's `AGENTS.md` or `CLAUDE.md`, so a coding agent finds the docs and `python -m fransys help KEY`.

## The public surface

The public surface has three parts: `fr.__all__`, `fransys.colours`, and every keyword of every public call and every `d.*` method, with the `d.layout.profile` keywords. Nothing else is public, and every part has an entry in this guide.

## Tiers

Every `fr.*` function and handle method opens its docstring with one of four tier words.

- `Core:` the calls a project is written with.
- `Detail:` a call for a case no core call writes; its docstring names the core call to try first.
- `Read:` reads a built model or a part library and changes nothing.
- `Output:` builds, checks, reports, writes or releases.

A namespace sets the tier of the names under it, so they carry no word: `d.*` is core, and `d.layout.*` is detail.
Types, constants, colours and exceptions have no tier.

## Which call first

Write a design with the core calls in the task table below. They pair poles, take the next free
terminal or core, and give layout the structure it draws. The order to write them in is the
engineer's method, in `engineer.md`; check the result against `selfcheck.md`. Add `d.layout.*`
advice last, only where the structure leaves the drawing a choice. The detail calls are for their
cases only (detail.md):

| detail call | only for |
|---|---|
| `X1[3]`, `.inner`, `.outer` | a terminal whose number or side is fixed: a published pinout, or several wires on one terminal |
| `W1.core(BN, a, b)` | a core whose colour or number a termination plan fixes |

`fr.series` raises `has no pole pair: its part states no line side` when a part does not say which pin is the line
side. Fix the part file (`side = "line"`, parts.md), or name the pins one by one in `fr.series`. A real circuit that no
core call can write is a gap in Fransys: report it with its smallest shape.

## Tasks

Each task has one spelling: the drawing reads the fact you write, parts stand as sold, and a finding names the hint. `P` is a generated parts module or an MPN string; `BU` and `BN` come
from `fransys.colours`.

`demo_parts` installs separately, at the same release as `fransys`: `demo-parts @ git+https://github.com/OleJBondahl/fransys@vX.Y.Z#subdirectory=examples/demo-parts`.

| task | its one spelling | where it is taught |
|---|---|---|
| load a library, start a design | `d = fr.design("demo_parts")` | parts.md, Loading a library |
| load a library, no design | `fr.parts(*names)` | parts.md |
| lint a library | `fr.lint(*names)` | parts.md, Linting a library |
| add a symbol of your own | `[symbols]` `folder = "symbols"` in the settings file | own-symbols.md |
| name a place | `hold = d.location("HOLD", text)`, then `location=hold` | authoring.md, name a place |
| name a group block | `with d.group("M1", text):` | authoring.md, name a group block |
| add a device | `d.device("Q1", P.X, location=, parent=, mounted_on=)` | authoring.md, add a device |
| a device outside the cabinet, with named pins only | `d.device("Q8", None, external=True, terminals=("L1", "L2"))` | detail.md, Equipment others supply |
| read a function or pin | `Q1.coil`, `Q1.coil.A1`, `Q1.coil[2]` | authoring.md, read a function or pin |
| add a terminal strip, take a terminal | `d.terminal_strip("X1", P.X, n)`, `X1[3]` | strips.md, Strips and terminals |
| a named, bridged run on a strip | `X1.run(label, n, bridged=True)` | strips.md, Bridges |
| bridge a set of auto-numbered terminals | `X1.run(label, bridged=True)`, then the run passed to each `fr.series` | strips.md, Bridges |
| wire along a current path | `fr.series(a, b, c, wire=(BU, 0.75))` | series.md, wire along a current path |
| branch inside a series | `fr.parallel(a, b)` | series.md, branch inside a series |
| a branch across part of a path | a second `fr.series(split, ..., join, wire=...)` | series.md, Branch inside a series |
| a series from one pin, or a branch looped at a fuse's line pins | `fr.series(k1.coil.A1, a1.di_1)`, `fr.series((f4.element[1], f4.element[3], f4.element[5]), f8.element)` | keywords-handles.md |
| bridge adjacent plain terminals | `d.terminal_strip("X4", P.X, 6, bridged=(2, 6))` | strips.md, Bridges |
| a pinout the plan fixes, a swap or a bridge between two named pins, when no core call can write it | `fr.series(a, b, wire=(BU, 0.75))` | detail.md, bare pins |
| add a cable | `d.cable("W1", P.X, length_m=)` in a `fr.series`, which takes the next free core | cables.md |
| a signal pair through a cable, pin for pin | `fr.pair(a, cable, b)` | keywords-connections.md, fr.pair |
| choose one core of a cable | `W1.core(BN, a, b)` | detail.md, W1.core |
| name a wire colour | `from fransys.colours import BU`, then `wire=(BU, 0.75)` | series.md, Wire colours |
| colour wires by what they carry | `fr.design(..., wiring=)` or `wire={row: ...}` | series.md, Wire colours |
| a changeover throw in a series | `k1.co_1.make`, `.brk` | series.md, A changeover in a series |
| earth pins | `fr.earth(*pins)` | earth.md |
| a busbar | `fr.series(a, b, wire=fr.BUSBAR)` | series.md, A busbar |
| AC or DC supply and rails | `d.ac_supply(...)`, `d.dc_supply(...)` | supplies.md, Declare a DC or AC supply |
| name a place inside a place | `d.location("BATT", text, within="HOLD")` | authoring.md, A place inside a place |
| take one pole of a multi-pole function | `s1.main.pole(2)` | keywords-handles.md, Fn.pole |
| list a function's pins in order | `fn.terminals` | detail.md, W1.core |
| plug a connector | `fr.mate(plug, connector)`, across two units | authoring.md, plug a connector |
| interlock two contactors | `fr.interlock(k1, k2)`, in one unit | authoring.md, interlock two contactors |
| add a harness | `d.harness`; inside a unit, its document draws it | authoring.md |
| group PLC modules in a rack | `d.rack` | plc-channels.md |
| request a PLC channel, scale it | `K1.coil.plc(fr.DO, name)`, `.scale(...)` | plc-channels.md, request a PLC channel |
| wire a path to a PLC channel | `fr.series(dc.plus, s1.make, a1)`; fixed: `a1.di_7` | plc-channels.md, how channels are numbered |
| title block, revision | `d.project(...)`, `d.revision(...)` | authoring.md, title block, revision |
| advise the drawing | `order`, `sheet`, `profile` | detail.md, Layout profile |
| define a unit | `@fr.unit(name, revision=, interface_version=, ...)`, which returns `fr.UnitDef` | units.md, define a unit |
| add a unit instance, reach its boundary | `d.add(fn, "U1")` returns the unit's `NamedTuple`, `io.X1` | units.md, Nesting units |
| mark some terminals of a strip a unit boundary | `d.terminal_strip("X1", P.X, 4, interface=(1, 2))`, `unused=` the same | units.md, The boundary |
| mark a boundary device: the boundary mark | `interface=True`, `unused=True` on `d.device` | units.md, The boundary |
| declare an internal device's spare functions | `d.device("AI1", P.X, unused=True)`: left off the page, counted in SPARE_FUNCTIONS | authoring.md, name a group block |
| build the model | `fr.build(d, *documents)` | build.md |
| set the paper or a consumer's settings for a build | `s = fr.settings("fransys.toml", paper={fr.PageKind.BLOCK_DIAGRAM: "A2"})`, then `fr.build(d, settings=s)` | settings.md |
| add a document | `fr.document(name, covers, pages=, cover=)` | documents.md |
| all findings of a build | `fr.check(result)` | build.md, `fr.check` sees more |
| a readable report of them | `fr.report(result)` | build.md, `fr.report` |
| write exports | `fr.write(result, out_dir)` | build.md |
| the name of each export | `fr.export_names(result, unit=None)` | build.md, Export file names |
| release a baseline | `fr.release(result, into)` | release-baseline.md, Releasing |
| list changes since a release | `fr.diff(result, baselines)` | release-baseline.md, Getting the change list |
| test a baseline stays true | `fr.verify(result, baselines)` | release-baseline.md, Checking a baseline |
| re-cut baselines after a printing rule moved | `fr.rebaseline(result, Path("releases"))` | release-baseline.md, Checking a baseline stays true |
| list the releases on disk | `fr.releases(root)` | release-baseline.md, Listing the releases |
| the tag of a thing | `fr.tag(result, thing)` | reading.md |
| read the facts of a model | the files `fr.write` wrote | reading.md |
| an easy and an efficient level | same calls, a function or a loop around them | examples.md, easy and efficient |
| A full cabinet from strips, rails, PLC and cables | `@fr.unit` and `d.add`, with `fr.series` for each path | examples.md, One full cabinet |

## The rest of this guide

### Writing a project

- `engineer.md`: the engineer's method, from the list of loads to one series per current path, with one worked cabinet.
- `selfcheck.md`: the list to read a design against, before and after you build it.
- `parts.md`: loading and linting a part library, the typed parts module and crimp contacts.
- `part-file-fields.md`: the fields a part file states, one section each, and what it cannot state.
- `own-symbols.md`: your own symbols, drawn or built from a library symbol, in a `[symbols]` folder.
- `part-names.md`: how to name a part's functions: by role, then by kind, with one worked part file per shape.
- `authoring.md`: places, functions and devices.
- `strips.md`: terminal strips, bridges and power rails.
- `supplies.md`: AC and DC supplies.
- `plc-channels.md`: requesting a PLC channel, the Wago rack XML and how channels are numbered.
- `series.md`: series, branches, changeovers and wire colours.
- `cables.md`: a cable in a series and `fr.pair`.
- `poles.md`: pole counts, the width of a series and how poles pair.
- `earth.md`: `fr.earth`, PE terminals and GNYE cores.
- `units.md`: a unit's boundary, its revisions, and nesting one unit inside another.
- `board-units.md`: a board with parts mounted on it, as a unit in a cabinet.
- `documents.md`: presets, covers, subjects, and one PDF per drawing.
- `build.md`: `build`, `check`, `write`, and where each can fail.
- `release-baseline.md`: releasing a frozen baseline, the change list, verifying and listing releases.
- `examples.md`: worked examples of whole circuits.
- `examples/demo-skid/skid.py`, outside the guide: a whole skid cabinet on demo parts, as a worked design of high-level calls (its README says how to build it).

### Detail and edge cases

- `detail.md`: `W1.core`, fixed terminals and `d.layout` advice, with the cases they are for.
- `drawing.md`: what layout reads, a checklist for a readable cabinet, printed sizes and grid pitch.
- `tweak-a-drawing.md`: the build, look, rebuild loop, every layout control and what each tweak is still checked by.
- `layout-numbers.md`: every `d.layout.profile` keyword.
- `readability.md`: `fr.readability`, the per-page numbers behind the readability findings.
- `ordering.md`: the ladder every list follows, and the home name of each order.

### Reading the written files

- `reading.md`: which written file holds which fact, and `fr.tag`.
- `reading-rows.md`: the columns of the written lists.
- `reading-records.md`: the ratings and records a part file states.
- `overview.md`: reading the system overview page `write` makes.

### Findings

- `findings.md`: every finding code, what it means and the usual fix, on eight pages by source: `findings-validators.md`, `findings-build.md`, `findings-release.md`, `findings-render.md`, `findings-wires.md`, `findings-pdf.md`, `findings-kicad.md` and `findings-parts.md`.

### Reference

- `keywords.md`: the signal types, handles, `Severity` and the keywords of the record constructors.
- `keywords-design.md`, `keywords-handles.md`, `keywords-output.md` and `keywords-connections.md`: one table for each public call, with each keyword's default, effect and an example.
- `kicad.md`: importing a board netlist into KiCad, with the settings to use.

### Moving from an older release

- `moving-to-0.29.md`: what 0.29.0 changes: `fr.derive` is gone, the unit of `scale` is a member of `fr.elecdef.Unit`, `HARNESS_NOT_DRAWN` is now `CABLE_NOT_SHOWN`.
- `moving-to-0.28.md`: what 0.28.0 changes: a pin of a device with a part is reached through its function, and `fr.layout.sheet` replaces two layout verbs.
- `moving-to-0.27.md`: what 0.27.0 changes: `fr.mate` builds again between two units.
- `moving-to-0.26.md`: the names and pin spellings 0.26.0 renames or removes.
- `moving-to-0.25.md`: the names that left `fr.derive` in 0.25.0.
- `moving-to-0.24.md`: the connection verbs that moved from `d.` to `fr.`.
- `moving-to-0.23.md`: what stays refused, the known issues, and the breaking changes of each release up to 0.23.52.
- `new-in-0.23.md`: what each 0.23 release added, newest first, with no change needed on your side.
- `moving-to-0.22.md`: the elecdef `Rating`, the new `Operating` fields and `Current` from `fr.elecdef`.

### Getting started

- `get-started.md`: the install, a first script, and its first sheet.
