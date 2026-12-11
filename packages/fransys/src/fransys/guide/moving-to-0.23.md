# Upgrade to 0.23

> Offline copy. Read the official docs for your version at https://olejbondahl.github.io/fransys/X.Y.Z/ (X.Y.Z is `fransys.__version__`), or https://olejbondahl.github.io/fransys/X.Y.Z/llms.txt. Use this copy only offline.

This page lists what a 0.23 release changed that needs a change on your side, what stays refused for now, and the known issues you can meet. Each 0.23 release has its own section below, newest first. Read the BREAKING lines first: they need a change in your part files, calls or stored releases. What each release only added is in [new-in-0.23.md](new-in-0.23.md).

## New in 0.23.72

- BREAKING: the `DrawnRow.term` value `"card"` is now `"box"`.
- A cable stub that ends only some of a line's conductors names each far pin again.
- A hidden or earthed PE terminal is no longer reported as a spare terminal or as a function not wired.
- The demo-skid example drives its valves with a valve part, not a lamp, and connects the motors' PE and the -Q1 supply.

## New in 0.23.71

- A re-routed trunk no longer leaves a wire end dangling, which a system build of released units reported as a false `DANGLING_WIRE_END`.
- The finding codes CORE_ON_PE_NOT_GNYE, GNYE_NOT_PE_DECLARED, GNYE_NOT_PE_UNDECLARED, PE_NOT_GNYE and PE_PORT_OFF_PE are removed.

## New in 0.23.70

- An earthed terminal (`fr.earth`) is never reported as a spare terminal, also when `hide_pe` hides it; an earth-only terminal draws one earth symbol.

## New in 0.23.69

- A marker alone on an overflowing page is no longer given up while the page can still widen.
- The `MARKER_UNPLACED` message no longer says the marker was dropped, and prints its room in G.
- Two earthed connector pins in series inside a group draw every connection again (a PE pair).

## New in 0.23.68

- 0.23.67 was not published; 0.23.68 carries its changes.
- The docs site has a Rules and terms tab: Drawing rules (every rule the drawings follow) and Terms, generated from their sources.
- A new guide page, `part-names.md`, names part functions in IEC words, by role then kind. Fransys checks no function name.
- WARNING `SIGNAL_MISMATCH` is removed: it was an electrical check, and the later ERC returns it. The PLC binding check stays.

## New in 0.23.66

- `hide_pe` hides only PE conductors and unflagged PE terminals again; a PE pin pair wired to a PE strip under `fr.earth` draws again (the 0.23.65 regression).
- An interface terminal that only `fr.earth` joins is a spare (SPARE_TERMINALS INFO, not drawn). An earthed boundary strip in a unit built alone no longer raises a set ERROR.

## New in 0.23.65

- A part-less external box with named pins, cabled to a unit, now draws its connection. The CONNECTION_NOT_DRAWN refusal of 0.23.64 (KI-1648) is gone.
- One rule decides when a PE-net pin gets an earth symbol. A pin whose drawn conductor ends anywhere but at a flagged rail terminal gets none.
- A row wrap follows the drawn ink. A net stubbed to a reference is no longer wrapped across rows when ink already joins its ends.
- When routing leaves a join apart, the pair now stands as a reference. WIRE_AS_REFERENCE is reported only for a conductor the router lost, not for every reference.
- `hide_pe` draws unflagged PE terminals (regression since 0.23.6x); fixed in 0.23.66.

## New in 0.23.64

- BREAKING: IEC terms replace three Fransys words: `gauge_mm2` is now `cross_section_mm2` in part files, `gauge=` is now `cross_section=`, and `PageKind.SHEET_INDEX` is now `PageKind.PAGE_INDEX`. `fr.elecdef` renames `Breaker` to `CircuitBreaker` and `Throw` to `ContactCircuit`. Listing version 17. See moving-to-0.24.md.
- BREAKING: `fr.poles` is gone; wire each pole with `Fn.pole(n)`, one series per contact. The connection verbs on the design (`d.series` and the others) are replaced by `fr.` calls by hand.
- A multi-pole gang is built from its contacts' single-pole symbols.
- The drawing is read back and checked against what you wrote; claims that are not drawn are reported.
- A tag box is sized from its measured ink.
- The guide has a new page on drawings, and several guide examples are corrected.
- A connection point with more conductors than its part states is no longer refused; a design-rule check will cover it later.

## New in 0.23.63

- BREAKING: the IEV word renames (`tag=` becomes `designation=`, `place=` becomes `location=`, `d.function` becomes `d.group`, `.no`/`.nc` on a changeover become `.make`/`.brk`, jumper becomes bridge, part kinds `contact_make`, `contact_break`, `contact_changeover`). There is no alias. moving-to-0.24.md lists every rename. Listing version 16.
- Class codes containing A (QA, MA, ...) are now accepted.
- A two-pole breaker is one function with two poles, drawn from its single-pole symbol.
- A reference marker leads every wire fed to it, and wires route around a marker that stands in their way.

## New in 0.23.62

- Outside devices built by others now print on the system document.

## New in 0.23.61

- One earth symbol per `d.earth`, and an unflagged PE terminal is drawn as a terminal with its wires.
- One reference marker per pin star, and fewer hidden marker texts.
- Author verbs live on `fr.`: `fr.series`, `fr.earth`, `fr.parallel`, `fr.mate`, `fr.pair` and `fr.layout.order`. See moving-to-0.24.md.

## New in 0.23.60

- BREAKING: power rows with no size now refuse: give the wire its size with `wire=`. The ERROR `WIRE_ROW_UNRESOLVED` names the wire. A wire takes its row from its nets in one order. The order is: a pin's stated row, PE, the power path's rail, the rail at rest, a DC channel, the control row, else `OTHER`. `PE` and `OTHER` are new rows. Schema 41 and listing_version 15 (R4581): rebuild stored releases with `fr.release`. Baselines saved at 14 still load.
- Ten PCB symbols join the library: LED, inductor, Zener diode, NPN and PNP transistor, N and P MOSFET, crystal, polarized capacitor and op-amp; a part reaches one with `symbol = "<slug>"`.
- Wires colour by potential across a bridged strip: the powered set closes over strip bridges, and the control wire size is a fransys setting.
- A switch whose pole box two lanes share reaches a free pole's terminal inside its own column, without a cross link.
- Some drawings move: a room grant is a y-solve keep-out, and a wide joint is cut.
- New INFO `MARKER_STOOD_BLOCKED`: a reference marker with no clear place stands at its preferred place and is reported, once per marker (findings-render.md).
- The offline guide drops the moving-to pages for 0.6 to 0.20 and `moving-to-fransys.md`; read them on the docs site.
- Internal tooling and test changes.

## New in 0.23.59

- BREAKING: part files no longer take `resistance`, `nominal_power` or `nominal_current` in `[function.operating]` (no check read them); delete the three keys from your parts.
- BREAKING: `place=` on `d.device`, `d.cable`, `d.terminal_strip`, `d.add`, `d.harness` and `d.rack` takes the `fr.Location` that `d.location` returns, not a name. Before `d.device("Q1", P.Q, place="HOLD")`; now `hold = d.location("HOLD", text)` and `d.device("Q1", P.Q, place=hold)`. `fr.design(place="HOLD")` still takes the name.
- BREAKING: the rating checks are gone until the later ERC. Findings: RATING_VOLTAGE_BELOW_CIRCUIT, RATING_CURRENT_KIND_UNSTATED, RATING_CURRENT_BELOW_BRANCH, RATING_STATES_OVER_BUDGET, RATING_BREAKING_BELOW_FAULT, RATING_BREAKING_NO_DATA, LOAD_ABOVE_LIMIT, LOADS_ABOVE_LIMIT, GAUGE_UNKNOWN. `fr.derive`: current_chains, load_limits, prospective_fault, function_rating, function_operating, part_rating, CurrentBound, CurrentChain, CurrentPosition, LimitRole, LoadLimit, ProspectiveFault. Setting `[ratings] max_solves`. Part `[rating]` data stays. Schema 40: rebuild stored releases (`fr.release`); `layout.ratings` and `[ratings]` are gone, and a schema-39 store is refused by version.
- Routing keeps the single-end part of a cross link, so every inked pin gets its wire.
- plc.csv and the PDF list print `channel_name` as the drawn pin marking; a spare named with `.plc(name=...)` prints its name (listing_version 14). A WAGO `Name` of `7` is now `N_7`.
- A part may state `conductors_per_clamp` (part-file-fields.md). No build refuses a point with more conductors; a design-rule check will.
- The `examples/demo-skid` valve group now feeds its sixteen relay contacts from a bridged terminal strip (X12), one per free point, where before breaker F8's pin 2 carried all sixteen wires.
- Make a fan of many wires a parallel call or a bridged strip, loop a third conductor through a terminal, and give each device its own `d.earth`.

## New in 0.23.53

- BREAKING: `fr.derive.pin_order` and `fr.derive.diagram_sheet_order_key` are removed. Read pins and sheets in the order a row gives them.
- Every list follows one order ladder: designation, printed text, authoring key. `ordering.md` names the home of each order.
- A stub stands off its wire, a raised text keeps its set and subject, and a marker stand opens one free side. Some drawings move.

## New in 0.23.52

- BREAKING: `fr.design(place=X)` and every `place=` take only a declared place. An undeclared name raises AuthorError naming the declared places; declare it first with `d.location("X")`. Before, an unknown name made a new place silently.
- BREAKING: a part may state `value`, printed under its designation (schema 39, listing_version 12). Baselines saved at 11 still load.
- BREAKING: a PE terminal part states `potential = "PE"` on its terminal function, and `pe=` refuses a part without it. A terminal port with `role = "pe"` is the new ERROR `PE_ROLE_ON_TERMINAL`.

## New in 0.23.50

- BREAKING: `d.detail.busbar(a, b)`, `d.detail` and `fr.Detail` are removed; use `d.series(a, b, wire=fr.BUSBAR)`, or `wire=fr.TRACE` for board copper (new `fr.BUSBAR`, `fr.TRACE`; series.md).
- `UNUSED_CONTRADICTED` is gone: `UNUSED_POINT_WIRED` covers a wired function, point or port declared unused.
- New ERRORs `EXPORT_NAME_CHARACTER` and `NAME_KEY_TWICE`: a name the export would fold to another name, or holding `=` or `+`, is refused.

## New in 0.23.49

- BREAKING: `fr.SignalType` is removed; use `fr.elecdef.Signal`. `fr.DI`, `fr.DO`, `fr.AI` and `fr.AO` stay.
- BREAKING: saved signal values are upper case ("rtd" becomes "RTD"); a release folder saved before this does not load (schema 38).
- Only `fr.build` makes a `BuildResult`; building one or `dataclasses.replace` of its `model` or `findings` raises `TypeError`.

## New in 0.23.48

- BREAKING: a green-yellow core with no series, or parked off the PE net, is now `PE_CORE_WITHOUT_SERIES`, an ERROR; it is never printed spare. Migrate: run the cable's series to the device, and join its PE pin to protective earth with `d.earth`.
- BREAKING: a unit's set no longer prints on the system document, which shows a unit as its boundary only. A unit with no document of its own, and none above it, gives `UNPRINTED_SET`. A system build that places units released as packages, each printing its own unit PDF, marks each one: `d.add(board, "U1", from_release=True)`. Migrate: add `from_release=True` to every `d.add` of a unit your own release prints.
- A parts module generated by 0.23.47 is refused as stale on 0.23.48; regenerate it with `python -m fransys parts-module`.

## New in 0.23.46

BREAKING (typing only): `fr.Device` and `fr.Fn` are generic, so the generated parts module's classes type-check with no `ty: ignore` inside Fransys. A part's device and function still annotate as the bare `fr.Device` and `fr.Fn`. The device of `d.device(tag, None, external=True, pins=...)` is no longer a bare `fr.Device`: annotate it `fr.Device[Any, fr.Pin]`.
- BREAKING: `fr.release(result, into, unit=...)` of a unit that no document prints is refused with `RELEASE_UNIT_UNPRINTED`; add `fr.document(fr.DocumentPreset.CABINET_SCHEMATIC, <unit>, cover=<cover>)` to the build. A stored model of schema 36 or older is refused (schema 37); rebuild stored releases with `fr.release`.
- BREAKING: `d.device(joins=)` and `Fn.plc(priority=)` are removed. No replacement: no consumer used either. Remove the keyword from the call. PLC requests are now served in function-key, then id order; the part-file `joins` header key is unchanged.
- A connected cable screen core is refused, and a pair's hint never names a screen core.
- `BuildFailedError.findings` now holds each finding with its raw message; `str(exc)` prints each one once with its head and subjects. Read a finding's text from `str(exc)`, not from `exc.findings[i].message`.

## New in 0.23.34

BREAKING: a document subject is a location, a unit (its release name, an instance, or its id) or `None`. A device handle, a harness and an item id are no longer accepted and raise `TypeError`; `DocumentRow` and `DocumentScope` lose `item`, `bom_item` and `boards`, and `has_schematic_subject` is gone.
BREAKING: stored releases are rebuilt (schema 36); reading an old one gives `SchemaVersionError`.

## New in 0.23.21

- BREAKING: a stored model of schema 35 or older is refused. Schema 36 adds the `[ratings]` house record. Schema 35 drops `layout.group_hint`. Schema 34 adds `drawn_with=` below. Schema 33 puts the diagram sheet count in the front page. Rebuild stored releases with `fr.release`.
- BREAKING: a design that declares a SYSTEM document must set `d.project(...)`, because its heading and the where-texts into it print the project title. 0.23.20 built such a design without a project title; this release refuses it with `SYSTEM_DOCUMENT_NO_PROJECT`.
- By-others sets print on the system drawing with no setting on your side: a by-others device wired to one unit no longer appears on that unit's PDF. The system document now holds a schematic section, and a reference into it reads `<design title> p<n>:<cell>`.
- A design with by-others devices needs a SYSTEM document, or its by-others set raises `UNPRINTED_SET`.

## New in 0.23.17

- BREAKING: the schema 1 part-file migration is removed: `migrate-parts` and `fransys_parts.migrate` are gone. Rewrite part files to schema 2 with 0.23.16's `migrate-parts` before you upgrade.
- BREAKING: a stored model of schema 31 or older is refused; a box side now writes `source_row` as null (schema 32). Rebuild stored releases with `fr.release`.

## New in 0.23.16

- BREAKING: a protecting device whose conductive link joins pins with no side fails with `PART_POLE_WITHOUT_SIDE` (ERROR). State `side = "line"` or `side = "load"` on each pole pin; for an MCB, pins 1 and 3 are line, 2 and 4 load.
- BREAKING: a fused terminal part that names `symbol=` is refused. Its protective link chooses the symbol, so delete the line. A terminal with a protective link draws as a fused terminal.
- BREAKING: a BOM lists a terminal strip once, not each of its terminals. Read the strip, not its terminals, when you build on the BOM rows.
- BREAKING: a terminal alone in its run, or a gap wider than one pitch from its neighbour, prints its full designation.
- A board that shares a unit is refused with a fix text.

## New in 0.23.12

- BREAKING: `d.item` and `d.device` refuse a terminal part. The error names `d.terminal_strip`.

## New in 0.23.11

- BREAKING: a port names its physical connector pin with `connector = "j3.1"` in a part file. The stored model schema is 28; rebuild stored releases.

## New in 0.23.10

- BREAKING: a connector facet in a part file takes `poles`, where it took `pincount`. `pincount` is no longer a key and has no alias; repin your part files.

## New in 0.23.4

- BREAKING: `DrawnRow.height_g` and `width_g` are now `height` and `width`; see the section below. Findings print the true G distance, and the guide says to divide by 8 once for millimetres.

## Part-file key renamed

- A port of a role function names its physical connector pin with `connector = "j3.1"`; its list text is that pin (schema 28).
- A part function may state `box_side = "top"` or `"bottom"` to put its pins on that side of its box (schema 29).
- `[function.connector]` states `poles = 4` where it stated `pincount = 4`. A part file that still says `pincount` is refused with `FIELD_UNKNOWN` (ERROR); there is no alias. `poles` below 1 is refused with `FIELD_TYPE`, in elecdef's words. `gender` keeps its spelling.

## Still refused, for now

- Mated connectors, PCB board documents and harness lines raise an ERROR. A board unit draws as an ordinary unit.
- A terminal with more than two pins raises an ERROR.
- A cable screen connection (`core(SH, ...)`, `spare(SH, at=...)`) raises `SCREEN_DISABLED`; the cable heading still prints "shielded".

## Known issues in 0.23.0

- KI-745: a side tag marker can be left unplaced (`MARKER_UNPLACED`) on a large page of many circuits. A fix is in progress and ships in the release after it lands.
- KI-749: `CONNECTION_NOT_DRAWN` or `MARKER_UNPLACED` on a page that also has `PAGE_OVERFLOW`. Fix the overflow first; the others follow it.
- KI-757: a wide marker on a page that does not overflow can leave `CONNECTION_NOT_DRAWN`.
- KI-759: a very large two-pole switch fan (24 or more chains per pole) can leave `CONNECTION_NOT_DRAWN` and `DANGLING_WIRE_END`.
- KI-746, KI-747: a tag or `WHERE` marker text can overlap a wire or a slot text (`OVERLAP`, looks only).

## A fused terminal part names no symbol

- A fused terminal part no longer names `symbol=`. Its protective link chooses the symbol. Delete the line.

## A supply net behind a fuse prints the fuse

- A supply net behind a fuse or breaker prints its supply name and the tag of the nearest protective device, such as `24V -F2`. The net at the supply keeps `24V`. Two nets that share a name with no unique protective device between them raise `RAIL_IDENTITY_SHARED`: put a fuse or breaker between them. Where a set holds one potential from two or more unbonded supplies, each power symbol prints the potential and its declaring unit's tag, such as `0V -U1`; `fransys.derive.rail_source_unit` names that unit.

## `DrawnRow.height_g` and `width_g` are now `height` and `width`

- A `Drawing` is in layout units, one eighth of a G, and its rows were always in that unit, so the `_g` suffix was wrong. Rename `row.height_g` to `row.height` and `row.width_g` to `row.width`; the values are the same. An A3 page's `area.w` is 1312.
- A build with a layout ERROR now returns its pages and rows in `result.drawings`, so you can see why; `fr.write` still refuses it.

## `fr.derive.core_colour` is now `fr.derive.conductor_colour`

- fr.derive.core_colour is now fr.derive.conductor_colour.

## `fr.ReleasePin` is gone

- `fr.ReleasePin` was a second name for the entries of `Release.nested`. Delete it from your imports; read `release.nested` entries by their fields `name`, `version`, `revision` and `listing_digest`.
