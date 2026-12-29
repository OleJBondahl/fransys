# Upgrade to 0.28

> Offline copy. Read the official docs for your version at https://fransys.bondahl.no/X.Y.Z/ (X.Y.Z is `fransys.__version__`), or https://fransys.bondahl.no/X.Y.Z/llms.txt. Use this copy only offline.

This page lists what you must change, and what you will see, when you move from 0.27 to 0.28.0.
The examples use the parts in `examples/demo-parts`.

## Before you start

- Rebuild stored releases with `fr.release`. A stored model is now schema 56 (it was 47).
- Delete `[export] ring_out_skip`, and the `[words]` keys `cabinet_schematic`, `system` and `system_document_code`, from your settings file.
- Regenerate parts modules with `python -m fransys parts-module`.
- Delete old exports in your output folder by hand, once.
- Fransys 0.28 pins `symdef==0.45.0` (it was 0.42.0). Change your own pin if you have one.

## A document has a name and a list of pages

`fr.DocumentPreset` is gone. Nothing replaces the preset itself: you list the pages.

Before:

```text title="0.27"
doc = fr.document(fr.DocumentPreset.CABINET_SCHEMATIC, cab, cover=cover)
```

After:

```python title="0.28"
from pathlib import Path

import fransys as fr

d = fr.design("demo_parts")
cab = d.location("CAB", "Cabinet")
cover = Path("cover.md")
cover.write_text("# Starter cabinet\n", encoding="utf-8")
K = fr.PageKind
pages = (K.COVER, K.SCHEMATIC, K.NOTES, K.PAGE_INDEX, K.PLC_LIST,
         K.TERMINAL_LIST, K.CONNECTOR_LIST, K.PARTS_LIST)
doc = fr.document("starter-cabinet", cab, pages=pages, cover=cover)
```

The system preset was:
`(K.COVER, K.BLOCK_DIAGRAM, K.SCHEMATIC, K.HARNESS_DRAWING, K.NOTES, K.PAGE_INDEX, K.CABLE_LIST, K.CORE_LIST, K.PARTS_LIST)`.
Use `None` as `covers` for the whole system. `cover` is needed only when `pages` holds `K.COVER`.

The PDF's file name is now the name you give: `starter-cabinet.pdf`, where 0.27 wrote a name built from the project number, the revision and the location (such as `P-1-v1.1-CAB.pdf`).
Put the revision in the name if you want it there. Two documents cannot share a name.

## A pin is reached through its function

A device with a part has no pins of its own.

```python title="A device with a part"
q1 = d.device("Q1", "DEMO-CTR-3P-24")
```

| 0.27 | 0.28 |
|---|---|
| `q1[2]` | `q1.main[2]` |
| `q1["A1"]`, `q1.A1` | `q1.coil.A1` |

A box without a part keeps `ext.U` and `ext[1]`; write `ext.U` for `ext["U"]`. `ext.box` is gone. The error names the new spelling.

## `fr.layout.sheet` replaces `break_before` and `keep_together`

Before:

```text title="0.27"
with d.group("G1", "Control") as control:
    ...
    fr.layout.keep_together(control)
```

After, with no call: a function group stays whole on a page when it fits.

```python title="0.28"
with d.group("G1", "Control") as control:
    ...
```

To put two groups on one run of pages, name both in one call:

```python title="0.28"
with d.group("G2", "Pumps") as pumps:
    ...
with d.group("G3", "Fans") as fans:
    ...
fr.layout.sheet(pumps, fans)
```

`sheet` is not `keep_together` or `break_before`. `keep_together` let other groups share the page.
`break_before` started a page and let later groups follow on it. `sheet` does neither: its pages take no
other group. Do not turn one of those calls for each group into one `sheet` for each group. Each group then
takes pages of its own. Wires between two groups become pairs of references. Delete those calls, or
name the groups that belong on the same pages in one call.

## `write` deletes only its own files

`fr.write` lists what it made in `<out_dir>/.fransys-written`, and the next write deletes exactly those.
The first write into a folder without a list deletes nothing and warns. A file of yours at the path of a new export stops the write.

## Findings

Remove any handling of these codes. Fransys no longer judges the circuit:
`NODE_SHORTED`, `NODE_POTENTIAL_CONFLICT`, `SUPPLY_DIFFERS`, `POTENTIAL_IN_TWO_SUPPLIES`, `CONNECTOR_WIRED_WITHOUT_MATE`, `BOUNDARY_UNCONNECTED`, `UNCONNECTED_TERMINAL`, `NODE_SINGLE_TERMINAL`, `PE_CORE_WITHOUT_SERIES`, `SCALING_RANGE_INVALID`.

Also gone: `HEAD_OFF_LEGS`, `REFERENCE_OFF_DOCUMENT`, `REFERENCE_STOOD_BLOCKED`.

| 0.27 | 0.28 |
|---|---|
| `KEEP_TOGETHER_SPLIT` | `SHEET_OVERFLOWS` |
| `KEEP_TOGETHER_GROUP_DRAWS_NOTHING`, `PAGE_BREAK_GROUP_DRAWS_NOTHING` | `SHEET_GROUP_DRAWS_NOTHING` |

New: `HARNESS_NOT_DRAWN` (WARNING), `REVISION_AFTER_CURRENT` (ERROR), `DESIGNATION_OLD_NAME_TAKEN` (WARNING: a new designation prints what an earlier release held as one name).

## Stricter input

- A bad wire size, count, rating, name or title raises `AuthorError` at the call.
- A handle of another design in `parent=` or `mounted_on=` is refused.
- A date that names no calendar day is `REVISION_DATE_FORMAT`.
- A `str` where a `pathlib.Path` is expected is refused.
- A cable with no GNYE core beside `fr.parallel` is refused when any member of the group has a PE port.
- The WAGO export refuses a raw scaling range whose two ends are equal.
- A logo that is no SVG, a `data_dir` that leaves the output folder and a missing folder for `verify` or `rebaseline` are refused.

## Code that reads the model

- `fransys_model.vocab.OperatedBy` is now `fransys_model.elecdef.ActuatorKind`. `model.json` stores it by name.
- `system_has_no_top_level_cables` is now `system_has_no_cable_or_harness`.
- `finding_where` and the layout core's `Finding` lose `other_page`. `CoreListRow.core` can be `None`.
- `document_export_name(model, unit, record)` is now `document_export_name(record)`.
- `drawn_pieces` needs `inner=`. `position_room` loses `far=`; `position_text` and `partner_position_text` lose `prefix=`.
- `new_in_revision_findings` takes a `path`. The `unit` argument of `box_lines`, `diagram_facts`, `diagram_lines` and `reading_cables` is now `reading`.
- `KeepTogether` and `PageBreak` records are now `GroupSheet`.
- Removed, nothing replaces them: `PRESET_PAGES`, `page_kinds`, `preset_headings`, `stale_patterns`, `references_off_document`, `check_references_off_document`, `fransys_model.checks.check_supplies`, `OffDocumentReference`, `FieldOverflow`, `BoardPins.unconnected`, `DesignationScheme.signs`, `.sign` and `.signed`.
- `fransys_el.build` is now `build_fitted`, and `lay_out_drawn` takes its sets.

## What you will see on the drawings

- A contact drawn on another page than its coil prints the coil's place under its tag; a device without one coil prints nothing there. A coil lists no contacts.
- A reference into another PDF prints no page, zone or document code.
- A parent page draws a wire to a nested unit's pin where it drew a reference stub. It no longer names a pin inside a unit that a document prints or a release holds; a mated or interface pin is still named.
- A device or strip by others is drawn solid and shows only the terminals in use.
- A generic box or a lone cable block wider than a page is drawn in equal parts. A harness block that is too wide is not split: the finding names it.
- A wire list and the stored listing order a parallel group's members by location, then designation (`listing_version` 21).
- Symbols, labels and reference markers move on many pages.

## Fixed

- `fr.series` wires every member of a parallel group next to a cable, not only the first.
- A wire leaving a released unit is drawn, or the build gives `CONNECTION_NOT_DRAWN`.
- A harness outside a unit builds.

## New

`fr.layout.connector_view`, `fr.origin`, your own symbols through `[symbols]` in the settings file.

## New in 0.28.0

- BREAKING: a device with a part has no pins of its own; reach a pin through its function: `q1[2]` is now `q1.main[2]`, `q1["A1"]` and `q1.A1` are now `q1.coil.A1`. A part-less box keeps `ext.U` and `ext[1]`; `ext["U"]` is now `ext.U` and `ext.box` is gone. Regenerate parts modules with `python -m fransys parts-module`; the drawings are unchanged.
- BREAKING: schema 49 (a conductor records the unit it was written in); rebuild stored releases with `fr.release`.
- BREAKING: schema 49 (a page break and a keep-together record the unit that made the group); rebuild stored releases with `fr.release`.
- BREAKING: Fransys no longer judges the circuit. These findings are gone: NODE_SHORTED, NODE_POTENTIAL_CONFLICT, SUPPLY_DIFFERS, POTENTIAL_IN_TWO_SUPPLIES, CONNECTOR_WIRED_WITHOUT_MATE, BOUNDARY_UNCONNECTED, UNCONNECTED_TERMINAL, NODE_SINGLE_TERMINAL, PE_CORE_WITHOUT_SERIES and SCALING_RANGE_INVALID. Remove any handling of these codes.
- BREAKING: `ac_supply` takes a protective device's pins; a bridged run across poles and two cores on one PE pin are no longer refused; overlapping `bridged=` ranges number as one run.
- BREAKING: a stored model is schema 56; rebuild stored releases with `fr.release`.
- BREAKING: Fransys pins `symdef==0.45.0` (it was 0.42.0); change your own pin if you have one.
- BREAKING: `fransys_model.derive.finding_where` no longer takes `other_page`, and the layout core's `Finding` has no `other_page` field; drop the argument.
- BREAKING: `fr.layout.sheet(*groups, title=None)` replaces `fr.layout.break_before` and `fr.layout.keep_together`, with no alias (moving-to-0.28.md).
- BREAKING: the codes `KEEP_TOGETHER_SPLIT`, `PAGE_BREAK_GROUP_DRAWS_NOTHING` and `KEEP_TOGETHER_GROUP_DRAWS_NOTHING` are now `SHEET_OVERFLOWS` and `SHEET_GROUP_DRAWS_NOTHING`.
- BREAKING: schema 54 (`layout.group_sheet` replaces the page-break and keep-together records); rebuild stored releases with `fr.release`.
- BREAKING: `OperatedBy` is removed from `fransys_model.vocab`; use `ActuatorKind` from `fransys_model.elecdef`.
- BREAKING: the `[words]` entry `system_document_code` is gone; remove it from your settings file.
- BREAKING: the `REFERENCE_OFF_DOCUMENT` finding and `fransys_model.derive.check_references_off_document` are gone; remove any handling of them.
- BREAKING: `fr.document(name, covers, pages=..., cover=None, logo=None, notice="")` replaces `fr.document(preset, subject, cover=)`. `name` is the PDF's file name, `covers` is what it prints (`None` is the whole system) and `pages` lists the page kinds.
- BREAKING: `fr.DocumentPreset`, the `[export] ring_out_skip` setting and the `[words]` keys `cabinet_schematic` and `system` are gone; remove them from your settings file.
- BREAKING: a stored model is schema 55; rebuild stored releases with `fr.release`.
- Fix: a cabinet wire between two pins of a board in a unit of its own is no longer a net in its KiCad netlist. A board takes the wires written in its unit or below.
- Fix: a screw terminal on a board is its interface when wired from outside, as its connector is.
- It now draws in the cabinet, and a board that shares its unit is no longer refused for it.
- Fix: `fr.layout.break_before` and `fr.layout.keep_together` act in the drawing of the unit that made the group; a nested unit's own set no longer takes its parent's.
- Changed: a device by others shows only the terminals in use on schematic pages and cable drawings. The lists are unchanged.
- Changed: a device or strip by others is drawn solid. Cable drawings and block diagrams draw it like your own, without "(by others)". Schematic pages keep its frame, now solid. The lists and a by-others cable's heading are unchanged.
- A lone cable too wide for the page is now drawn in equal parts, one under another; before, it stopped the export. `fransys_pdf` also exports `body_size_mm`.
- A contact drawn on another page than its coil prints the coil's place under its tag, always on.
  A coil lists no contacts.
- New: `fr.layout.connector_view(fr.ConnectorView.PINS, x1)` draws a connector as single male or female contacts in its circuits instead of one box; `d.layout.profile(connector_view=...)` sets it for a design or unit. The box stays the default. The model store's schema version moves to 54.
- Your own symbols: a `[symbols]` table in your settings file names a folder of symbol files, drawn like library symbols and checked as they are. See the guide page "Add your own symbol".
- A drawing's library version ends in ` + <standard> <hash>` when the build has your own symbols.
- `fr.Settings` has a seventh field, `symbols`.
- Fixed: a plug with several earthed pins mated to a wired plug no longer fails with PLACEMENT_PROBLEM.
  A power symbol steps out along its lead, while the frame holds it, when no declared pose fits or each one that fits has its lead across a body. Each earth symbol stands upright on its own lead. Some power symbols move.
- Changed: a symbol slot with no text now takes no room. A symbol without a name, such as a supply or ground symbol, can stand closer to its neighbours. Drawings move and page counts do not.
- Change: a connector table pin and a board netlist net print every declared name of their conductor, such as "ALPHA, ZETA".
- Change: the WAGO export refuses a raw scaling range whose two ends are equal; a reversed range is written as given.
- New: `DESIGNATION_OLD_NAME_TAKEN` (WARNING): a new designation prints what an earlier release held as one name.
- A harness outside a unit is no longer refused: the `SYSTEM` document draws its block and lists its single wires in the core list and `cores.csv`. A harness inside a unit is still refused.
- `CoreListRow.core` is `int | None`: a harness wire has no core number and the field prints empty.
- A harness that no document draws gives the WARNING `HARNESS_NOT_DRAWN`.
- A cable or harness block that is too wide or cannot be routed is named by its designation, and the text says to split it.
- `system_has_no_top_level_cables` is `system_has_no_cable_or_harness` and takes the document's blocks.
- Changed: the `HEAD_OFF_LEGS` warning is gone; no call cleared it. Drawings are unchanged.
- Fixed: an interface device drawn as a box with no pin wired is now on its unit's page under `hide_unused_pins`.
- New: `fr.origin(result, text)` gives the source lines behind a `data-item`, `data-function`, `data-group` or `data-port` value of a page SVG.
- Page SVG: every element with `data-net` (wire, junction, power symbol, reference marker) now carries `data-port`. No ink moves.
- Fixed: `fr.write` no longer deletes files you made yourself, and a renamed or removed unit no longer leaves its old folder under `units/`. `write` now lists its files in `<out_dir>/.fransys-written` and deletes only those.
- Changed: the first `write` into a folder that has no list deletes nothing and warns about other export-like files; delete old exports there by hand once.
- Changed: a file in `out_dir` at the path of a new export that `write` did not make is refused. A `str` where a path is expected, a missing folder for `verify` or `rebaseline`, a `data_dir` that leaves the output folder, a `str` document preset and a logo that is no SVG are refused.
- Changed: a bad value is refused with `AuthorError` at the call that writes it. This covers a wire size, a count, a rating, a name and a title.
- Changed: a handle of another design in `parent=` or `mounted_on=` is refused too.
- Changed: a date that names no calendar day is `REVISION_DATE_FORMAT`.
- New ERROR `REVISION_AFTER_CURRENT`: a history entry is higher than the current revision and stands after it.
- The wire-label list and the designation list of a location document now name only what that location's pages draw.
- `fr.mate` with a mated pin on a rail now builds: the pin draws its supply symbol and prints its partner pin.
- Fix: a tag that prints smaller than the room kept for it now stands at its own owner. Some tags and the place lines under them move towards their symbol; pages do not change in number.
- Changed: a cable or wire to a boundary pin of a nested unit is now drawn on the parent page as a wire to the pin's cell. It was a reference stub before. Two nested units wired to each other in their parent both show their pin cells there. A unit drawn as a black box adds no entry to a page title.
- Changed: a parent page no longer names a pin inside a unit that a document prints or a release holds. The stub goes; the wire is read in the unit's own document. A unit with no printed document keeps its stub. A mated or interface pin is always named.
- Changed: `model.json` is `schema_version` 48 (what operates a part is now stored by name: `"operated_by": "mushroom"` becomes `"MUSHROOM"`); a version 47 file is refused. Parts files are unchanged.
- A page title no longer names a group that only passes through the page on a strip terminal.
  This holds when the set draws something else of the group there is to name.
  That means a symbol homed in the set that is no strip terminal.
- Fixed: `fr.series` now wires every member of a parallel group next to a cable. Before, only the first listed member was wired on the cable's side. The other pins stayed open.
- Changed: the loop of `fr.parallel` keeps members at one location together, then runs in designation order, however the call lists them. A cable beside the group lands on the first of them, its protective core on the first that has a PE port. A cable with no GNYE core is now refused when any member of the group has a PE port. The wire list and the stored listing change; drawings do not. `listing_version` is 21.
- Changed: a reference beside an earthed neighbour pin no longer touches its earth circle; some pages move.
- Fixed: a wire or cable from a unit added with `from_release=True` at the design root to another unit was on no printed page and raised nothing. It is now drawn on the page of the place its pins stand in; with no document for that page the build gives `CONNECTION_NOT_DRAWN`. A where-text no longer names a page of a released unit.
- Fixed: a wire that leaves a unit added with `from_release=True` and ends in a rail symbol on a page no document prints now gives `CONNECTION_NOT_DRAWN`. Where the wire is drawn only on unprinted pages, the message says to add a document that prints the place.
- The INFO finding `REFERENCE_STOOD_BLOCKED` is gone: a reference in a symbol's clear margin that touches nothing drawn is no fault. A reference on ink is still reported, as `OVERLAP`, `TEXT_HIDES_TEXT` or `WIRE_OVER_REFERENCE`.
- Changed: a reference into another PDF prints no page, zone or document code. A copy of a terminal is joined by its tag, and prints only its cable name when it has one. A connection to another function prints the connection point, as `-W3 → +EXT-M1:U1`.
- Changed: a nested unit frame's title that a wire crosses now moves right along the frame's top, clear of the wires, and the frame widens to hold it. With no free place sideways the frame's top rises and the title stands above the wire; with no room for that it stays and OVERLAP reports it.
