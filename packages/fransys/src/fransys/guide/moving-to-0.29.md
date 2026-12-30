# Upgrade to 0.29

> Offline copy. Read the official docs for your version at https://fransys.bondahl.no/X.Y.Z/ (X.Y.Z is `fransys.__version__`), or https://fransys.bondahl.no/X.Y.Z/llms.txt. Use this copy only offline.

This page lists what you must change, and what you will see, when you move from 0.28 to 0.29.0.

## Before you start

- Rebuild stored releases with `fr.release`. A stored model is now schema 67 (it was 56).
- The listing version is now 28 (it was 21); see [Stored releases](#stored-releases).
- Fransys 0.29 pins `symdef==0.46.0` (it was 0.45.0). Change your own pin if you have one.
- Delete `[pdf] cable_header_ascent_mm` from your settings file.
- If you build a `fransys_model.vocab.Document` by hand, delete `keep_units=` and `keep_items=`.
- `fransys_model.derive.cable_list_rows_of` and `core_list_rows_of` now require `unit=` (`None` for the system or a location).
- A script that reads `cores.csv` by position needs the new column order; see [The core list](#the-core-list).
- `fransys_model.vocab` no longer exports `aspect_nodes`, `boundaries`, `conductors`, `items`, `nodes`, `placements`, `supply_systems`, `unit_releases` and `units`: import them from `fransys_model.derive`.
- `fransys_model.vocab` no longer exports `DESIGNATION_SCHEME`, `PlcBindingFacet`, `facet_subject`, `facets_of`, `part_libraries`, `parts`, `projects`, `ref`, `revisions` and `supply_rail_row`, and no public name replaces them.
- `fransys_model.derive` no longer exports these names. Gone: `actuated_group`, `black_box_unit`, `bom_sort_key`, `cable_runs`, `cable_title`, `CableRun`, `child_items`, `ConductorId`, `connector_facets`, `contact_list_key`, `control_of`, `designation_holder`, `designation_moves`, `DesignationMove`, `diagram_sheet_key`, `document_sheets`, `DocumentScope`, `drawing_set_is_replica_only`, `drawn_stands`, `draws_as_line`, `export_fragment`, `export_ref`, `FieldFold`. Also gone: `FieldJoin`, `first_fit_lanes`, `FoldBox`, `FoldLine`, `FoldStub`, `frame_labels`, `FrameLabels`, `function_block`, `function_signal`, `FunctionId`, `gives_energy`, `group_draws`, `group_members_drawn_in`, `harness_cables`, `harness_wires`, `Indexes`, `is_cable`, `is_pe_conductor`, `is_plc_module`, `is_replica_only_undrawn`, `is_sole_unit_root`, `item_location`, `item_parents`. Also gone: `item_role`, `items_at`, `KeepWhole`, `lead_switch`, `line_conductors`, `line_stub_line`, `LineTab`, `LocationBox`, `LocationLine`, `moved_findings`, `NetId`, `no_conductor_at`, `NO_PART`, `open_strips`, `operating_item`, `overview_end_text`, `overview_field_join_text`, `overview_fold_line_text`, `overview_fold_stub_lines`, `overview_lifted_text`, `overview_location_line_text`, `overview_stub_lines`, `overview_stub_text`. Also gone: `OverviewGraph`, `OverviewLevel`, `OverviewLink`, `OverviewPort`, `OverviewSignal`, `OverviewStub`, `owned_contacts`, `page_order_key`, `ParallelRow`, `pole_count`, `port_boundary`, `port_is_reached`, `PortId`, `profile_of`, `rail_pairs`, `reading_cables`, `release_names`, `release_order`, `requests_harness_pages`, `Required`, `rest_rails`, `same_version`, `set_location`. Also gone: `sheet_frame`, `sheet_title_text`, `sheets`, `strip_stubs`, `StripNote`, `StripTerminal`, `StripView`, `stub_ends`, `StubBox`, `StubLine`, `StubWire`, `subject_kind_text`, `subject_marks`, `subtree`, `TerminalStubs`, `THROW_WORDS`, `undrawn_harnesses`, `unit_boards`, `unit_cables`, `unit_own_drawing`, `unit_strips`, `unit_subtree`, `view_lookup`. Of these, `bom_sort_key` is in `fransys_model.derive.order`, `line_stub_line` in `fransys_model.derive.drawing_text` and `profile_of` in `fransys_model.layout`. Also gone are `record_hash` of `fransys_kernel` and `fransys_model.kernel`, and `ascent_ratio` of `fransys_model.derive.print_sizes`. No public name replaces the rest, except `record_hashes(records)`, which returns the hashes by record id.

## `fr.derive` is gone

BREAKING: `fransys` has no `derive`. A script reads the files `fr.write` wrote
([Reading the written files](reading.md)), and `fr.tag(result, thing)` gives the tag of a device
or terminal as the drawings print it.

These facts stand in no written file:

- The tree of a location that holds no item.
- The voltages and phases of a declared supply's rails.
- A parts list of one location or of a subtree that is not a unit, a list of one harness.
- A PLC row's field device, the revision history as data.

A need for one of them is met on request: send the smallest model that shows what you read.

## The unit of `scale` is an elecdef unit

BREAKING: `.scale` takes a member of `fr.elecdef.Unit`, not a string. A string raises
`AuthorError`; there is no fallback. `unit=None`, or no unit at all, still writes none.

Before:

```text title="0.28"
ai.scale("%", raw=(4, 20), eng=("0", "100"))
```

After:

```text title="0.29"
ai.scale(fr.elecdef.Unit.PCT, raw=(4, 20), eng=("0", "100"))
```

The Wago rack XML writes the member's symbol as elecdef gives it. `%`, `bar` and `m` print as
before. Text that differs from the symbol changes: a unit written `"°C"` now prints `degC`
(`Unit.DEG_C`), and cubic metres per hour print `m3/h` (`Unit.M3_H`).
If a unit you need is not in `fr.elecdef.Unit`, it has to be added to elecdef first.

## The core list

The core list is one table over all cables. Its columns are Designation, Type, Core, Pair, From, Pin, To, Pin and Note. Equal consecutive cells of one cable merge, and a cable longer than a page is cut into pieces that each name it.

- `cores.csv` has new columns `type`, `pin_a` and `pin_b`; `end_a` and `end_b` are now the device only. The order is `cable,type,core,colour,pair,end_a,pin_a,end_b,pin_b,note`.
- `CoreListRow` gains `type`, `pin_a` and `pin_b`.
- The `[words]` headings `head_cable`, `head_end_a` and `head_end_b` now read `Designation`, `From` and `To`.
- A location document names each unit's cable apart: `-U1-W1`, `-U2-W1`, not `-W1` twice.

## Stored releases

The first comparison with an older release can report differences:

- Run `fr.rebaseline` once, on the unchanged design. A release listing now stores the facts a unit's documents print, such as a description or a title. An older release stored none, so they are not compared, and a parent over such a unit is refused until you run it.
- `fr.verify` and `fr.release` then notice a changed fact.
- Mated connectors are listed again. Until you rebaseline, a design with a mate gives `BASELINE_RULES_MOVED_NOTE`.
- A unit's only root item, such as a lone cable `-W1`, now prints its designation.
- A wire between two pins of one unit, written outside it, moves to the listing of the unit that wrote it. A released unit can show `BASELINE_DIFFERS` once: cut a new revision with `fr.release`.
- A part's inner link prints its pins in natural order, so link rows can show as changed once.
- `fr.verify` gives `BASELINE_DIFFERS` when a released revision entry has changed; restore it, or cut a new revision.
- A document added or dropped after a release, and the text of a location that holds a whole unit, are not reported.

`changes.md` and `fr.diff` now read as a change note:

- An item and each subject print by designation, and only the values that moved are printed.
- A rail prints its voltage, phase and mark.
- A contact fitted to a pin is listed by part number.
- A changed cover, notes or logo says only that it changed, and "Facts" is now "Parts" and "Other details".
- The changes CSV keeps its keys and digests.

## Findings

Remove any handling of the codes that are gone:

| 0.28 | 0.29 |
|---|---|
| `HARNESS_NOT_DRAWN` | `CABLE_NOT_SHOWN` |
| `TERMINAL_BLOCK_OFF_PAGE` | gone |
| `FED_DEVICE_NOT_PRINTED` | gone |
| `SETTING_NEW_ENGINE_ONLY` | gone |
| `DOCUMENT_KEEP_NOT_TOP_LEVEL` | gone |

- `CABLE_NOT_SHOWN` (WARNING) is given for each cable or harness that no document draws or lists by core.
- `ORDER_NOT_DRAWN` (WARNING) is new: the drawing does not show an order call. An existing order of groups can give it.
- `WIRE_UNMARKED` (INFO) is new: a wire has no free lead for its colour and size. The wire list still states them.
- `PRINTED_TEXT_WRONG` now also reports a drawn cable whose name is missing from its page.
- A long part line on a cable page is reported.

## Stricter input

- A wrong argument type, such as `tag=5` or `mounted_on="K1"`, is refused at the call by name.
- `mate`, a core and a revision written twice raise `AuthorError`.
- `fr.settings` names every fault of a settings file in one `SettingsError`, and a `FreezeError` prints each problem with its file and line.

- A design past a size limit is refused with `LIMIT_EXCEEDED`. The limits cover names, designations, unit depth, pins, terminals, wires at one pin, group members and cable cores; the guide page on building lists them.
- `fr.parallel` over 24 members raises.

## Code that reads the model

- `text_height` and `descent_ratio` of `fransys_model.derive`, and the pitches and font ratios of the drawing library record, are gone.
- The type of a pin in `[ ]` on a generated part, and the type parameter of `fr.Fn`, are now `int`. Regenerate your parts modules.
- `Cable` has the read-only `id`.
- A call of `fr.layout.order` on devices or functions is stored as `layout.item_order`.

## What you will see on the drawings

Wires and references:

- Wires between two pins of a nested unit are drawn on the pages of the unit that wrote them.
- A connector mated with a unit below is drawn touching it, and `OUTLINE_SPLIT` warns only where no row holds a unit's members.
- Each wire's colour and size (`BK 1.5`) stands on a pin's own lead, except a lead with a cable core.
- A cable drawn as wires has its name beside them.
- A contactor or relay interlock prints `interlock -K2` under the coil's tag.
- Cross-references and turned flags move off wires and away from neighbouring pins, and a lane no longer runs along its own marker.
- A split reference leaves a column wire at a dot.
- References and symbols stay put when you add a second document.

Terminals and placing:

- A terminal is drawn on every schematic page its wires reach, with the other place under its tag.
- A terminal is drawn in its own set and in each set that wires it at its level or above. A device that two units feed stands in its place's set.
- A terminal at the head of a circuit turns when both its pins are wired.
- Where a wire joins several symbols, the first below stands plumb under the first above.
- Pins and functions stand by pin marking (`11` before `A1`), so pages and the wire list can reorder.
- A terminal strip made in a `d.group` block belongs to that function: it prints `=P1-X1`, and a document of the group lists it.
- `fr.parallel` and a bridged run can fill terminals differently; a wire written by hand now counts on a run.

Pages, frames and titles:

- Cable and harness blocks stand side by side on pages titled "Harness drawing", each with its part line or "No part number".
- A harness block too wide for its page is drawn in parts.
- The frame of a nested unit with its own numbered document says where it is drawn in full.
- With `[font]` set, cable, block-diagram and overview boxes may change size, and a title can be cut with `TITLE_BLOCK_TEXT_OVERFLOW`.
- A long reference marker stays inside its box, and texts of two or more lines in a symbol stand closer.
- The mated connectors of one board in a row share one frame.
- A tag under a bus keeps its row.
- The Scope cell of a harness page is like the other pages'.
- Overview boxes and cables are marked "added" only when new.

Lists:

- A location document's lists cover only what its pages draw, and a system document's lists leave out a unit that has its own document.
- A document over the whole system lists the top-level strips and connectors.
- A connector list prints a device's description once and an unwired connector as one line. It and `connectors.csv` give an accessory no row.
- A whole system's ring-out sheet gains the bridges of its top-level strips.
- A list-only PDF lists what stands at its location or group.
- A wire from a unit's harness to something outside is in the outer wire list.

## Fixed

- A chain cut over pages is no longer refused or mispaired.
- A harness inside a unit is drawn and listed by the unit's document.
- A mated pin pair with no common net, on one page, prints its partners.
- A sheet with a plug mated to a nested unit's connector, or that fits only after widening, now builds.
- A circuit with a part joining two terminal pairs inside builds again.
- With `hide_unused_pins`, an unwired interface connector keeps its pins.
- Three or more neighbouring pins that each split a reference keep every wire and reference.
- A wire from a unit's terminal to the outside is in a location's wire-label list.
- A box or pole group stands on every page that draws one of its pins.
- A PLC pin wired from the level above no longer prints "spare".
- A cable or core name on a page of no unit prints the place before a name two cabinets share.
- An unprinted-set message names every item.
- `fr.layout.order` keeps more pairs on cards and lone terminal columns.
- A page number is right when two documents read one block diagram, and a PDF's off stubs link every line.
- `fr.write` no longer stops with `KeyError` for a document without its default sheet.

## New

- `fr.interlock(k1, k2)` states a mechanical interlock; the word comes from `[words]`.
- `covers` of `fr.document` also takes a tuple of cables and harnesses, and a `CORE_LIST` shows a cable as a drawing does.
- `fr.layout.order` also takes devices and functions, as `fr.layout.order(s1, k1.coil)`.
- A part file's terminal port can state `clamping_units`, and `strip.count` and `run.count` give the terminals held.
- `[export] reports` takes `"nets"` (`data/<set>-nets.csv`, columns in `[[lists.nets.columns]]`) and `"listing"` (`data/<set>-listing.json`), both off by default.
- `.json` joins the `[export] data_suffixes` default, so the model digest moves. If you set `data_suffixes`, add `.json`, or the listing lands outside `data/`.
- `[export] page_svgs` and `page_dxf` write each schematic page as SVG or DXF, off by default.

## New in 0.29.0

- BREAKING: read the guide page `moving-to-0.29` before you upgrade from 0.28; it lists what you must change.
