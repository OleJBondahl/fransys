# Upgrade to 0.28

> Offline copy. Read the official docs for your version at https://fransys.bondahl.no/X.Y.Z/ (X.Y.Z is `fransys.__version__`), or https://fransys.bondahl.no/X.Y.Z/llms.txt. Use this copy only offline.

This page lists what you must change, and what you will see, when you move from 0.27 to 0.28.0.
The examples use the parts in `examples/demo-parts`.

## Before you start

- Rebuild stored releases with `fr.release`. A stored model is now schema 56 (it was 47).
- If you build a `fransys_model.vocab.Document` by hand, delete `keep_units=` and `keep_items=`: the record has neither. `fr.document` never took them.
- Delete `[export] ring_out_skip`, and the `[words]` keys `cabinet_schematic`, `system` and `system_document_code`, from your settings file.
- Regenerate parts modules with `python -m fransys parts-module`.
- Delete old exports in your output folder by hand, once.
- Fransys 0.28 pins `symdef==0.45.0` (it was 0.42.0). Change your own pin if you have one.
- `fransys_model.derive.cable_list_rows_of` and `core_list_rows_of` now require `unit=`, the unit whose reading the rows are read in (`None` for the system or a location). A location document prints `-U1-W1` and `-U2-W1`, not `-W1` twice.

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
- A plug mated to a nested unit's connector is drawn touching it, pin on pin, with the unit's frame along the shared edge. `OUTLINE_SPLIT` warns only where no row holds a unit's members.
- A generic box or a lone cable block wider than a page is drawn in equal parts. A harness block that is too wide is not split: the finding names it.
- A wire list and the stored listing order a parallel group's members by location, then designation (`listing_version` 21).
- Symbols, labels and reference markers move on many pages.

## Fixed

- `fr.series` wires every member of a parallel group next to a cable, not only the first.
- A wire leaving a released unit is drawn, or the build gives `CONNECTION_NOT_DRAWN`.
- A harness outside a unit builds.

## New

`fr.layout.connector_view`, `fr.origin`, your own symbols through `[symbols]` in the settings file.
