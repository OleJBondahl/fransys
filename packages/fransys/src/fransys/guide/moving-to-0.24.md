# Upgrade to 0.24

> Offline copy. Read the official docs for your version at https://fransys.bondahl.no/X.Y.Z/ (X.Y.Z is `fransys.__version__`), or https://fransys.bondahl.no/X.Y.Z/llms.txt. Use this copy only offline.

This page lists what 0.24.0 changed that needs a change on your side. Some changes already shipped in 0.23 releases from 0.23.61 on. Read the BREAKING lines first: they need a change in your part files, calls or stored releases. The section "New in 0.24.0" below lists the other changes.

## Breaking in 0.24.0

- BREAKING: these `fr.derive` names are gone (no consumer used them; the model keeps the code, `fransys_model.derive` has them): `Carried, ConductorEnd, FunctionSymbol, required_drawn, PlcRackChannel, PlcRackModule, plc_rack_modules, harness_cables, reading_cables, unit_cables, open_core_rows, cable_title, part_function_rows, PartFunctionRow, bom_sort_key, connector_facets, drawn_designations, node_designation, function_is_unused, gives_energy, takes_energy, items_at, port_potential_current, port_rails, power_kind, rail_source_unit, release_order, unit_boards, unit_strips, Required, CarriedReason`. The page `drawn-ledger.md` is gone.
- BREAKING: `fr.elecdef.Pin` and `fr.elecdef.PinRole` are now `fr.elecdef.Terminal` and `fr.elecdef.TerminalRole`, and `fr.Pin` is now `fr.Terminal`. No alias: delete the old import. Rename `fr.Terminal` of a strip to `fr.TerminalBlock` first, then `fr.Pin` to `fr.Terminal`.
- BREAKING: IEV renames, no alias: `fn.pins` is `fn.terminals`; `pins=` of `d.device(external=True)` is `terminals=`; `net=` of `fr.series` is `node=`; `Scope.net` is `Scope.node`.
- BREAKING: `fr.derive.ports` and `nets` are `terminals` and `nodes`; `Port`, `PortBoundary`, `Net`, `NetlistNet` are `Terminal`, `TerminalBoundary`, `Node`, `NetlistNode`.
- BREAKING: finding codes `NET_*` and `PORT_*` are `NODE_*` and `TERMINAL_*`. The strip codes `TERMINAL_*` are `TERMINAL_BLOCK_*`.
- BREAKING: rename the finding codes in this order: `TERMINAL_*` to `TERMINAL_BLOCK_*` first, then `PORT_*` to `TERMINAL_*`. Then a new `TERMINAL_*` name is not renamed again. The suffix changes for one code: `TERMINAL_MORE_THAN_TWO_PINS` is `TERMINAL_BLOCK_MORE_THAN_TWO_TERMINALS`. Apply this pair before the `TERMINAL_*` prefix rule; after the prefix rule the old name is `TERMINAL_BLOCK_MORE_THAN_TWO_PINS`.
- BREAKING: these finding codes outside `NET_*` and `PORT_*` are renamed too: `DRAWING_SHORTS_NETS` is `DRAWING_SHORTS_NODES`, `WIRE_MEETS_NET` is `WIRE_MEETS_NODE`, `PAD_ON_MULTIPLE_NETS` is `PAD_ON_MULTIPLE_NODES`.
- BREAKING: `PIN_ID_COLLISION` is `TERMINAL_ID_COLLISION`; `JOIN_PORT_TWICE` and `JOIN_PORT_UNKNOWN` are `JOIN_TERMINAL_TWICE` and `JOIN_TERMINAL_UNKNOWN`; `LINK_PORT_UNKNOWN` is `LINK_TERMINAL_UNKNOWN`.
- BREAKING: `FUNCTION_WITHOUT_PORTS` is `FUNCTION_WITHOUT_TERMINALS`; `MATE_PORT_MISMATCH` is `MATE_TERMINAL_MISMATCH`; `CHANGEOVER_SYMBOL_PORT` is `CHANGEOVER_SYMBOL_TERMINAL`.
- BREAKING: `SYMBOL_PORT_MISSING` and `SYMBOL_PORT_WITHOUT_SYMBOL` are `SYMBOL_TERMINAL_MISSING` and `SYMBOL_TERMINAL_WITHOUT_SYMBOL`; `UNCONNECTED_PIN` is `UNCONNECTED_TERMINAL`; `WIRE_OVER_PIN_TIP` is `WIRE_OVER_TERMINAL_TIP`.
- BREAKING: three `PORT_*` codes do not follow the wildcard: `PORT_PIN_NOT_ON_CONNECTOR` is `TERMINAL_NOT_ON_CONNECTOR`, `PORT_PIN_TAKEN` is `CONNECTOR_TERMINAL_TAKEN`, and `CONNECTOR_PIN_NOT_ON_WIRE_SIDE` is `CONNECTOR_TERMINAL_NOT_ON_WIRE_SIDE`.
- BREAKING: two `NET_*` codes keep a pin word: `NET_SINGLE_PIN` is `NODE_SINGLE_TERMINAL`, and `NET_UNDER_TWO_DRAWN_PINS` is `NODE_UNDER_TWO_DRAWN_PINS`.
- BREAKING: part TOML `kind = "contact_no"`, `"contact_nc"`, `"contact_co"` are `"contact_make"`, `"contact_break"`, `"contact_changeover"`; handles `.no`, `.nc` are `.make`, `.brk`. Rename in part files and calls.
- BREAKING: `d.function(name, text)` is `d.group(name, text)`; `tag=` is `designation=` and `place=` is `location=`; `Device.tag` is `Device.designation`.
- BREAKING: jumper words are bridge words: csv column `bridged_run` (was `jumper_group`), settings `head_bridged_run`, `csv_bridged_run`, `TerminalRow.bridged_run`, `bridge_lanes`, `BridgeLane`, `ConductorKind.BRIDGE`, demo part `DEMO-BRIDGE-BAR-3P`. Rename each use.
- BREAKING: `gauge_mm2` in a part file is `cross_section_mm2` and `gauge=` is `cross_section=`; `PageKind.SHEET_INDEX` is `PageKind.PAGE_INDEX`; `fr.derive.sheet_index_rows` is `page_index_rows`; `fr.elecdef.Breaker` is `CircuitBreaker` and `Throw` is `ContactCircuit`; `LANE_TURNED` is gone. Rename the key in each cable part.
- BREAKING: `PageKind.BOM` is `PageKind.PARTS_LIST`; the `[words]` key `bom` is `parts_list` (heading "Parts list"). The list key `bom`, `[lists.bom]` and `bom.csv` stay.
- BREAKING: `rail=True` raises `TypeError`: write `rail=fr.L_PLUS`, `fr.L_MINUS`, `fr.M`, `fr.N`, `fr.L1` to `fr.L3` or `fr.PE`. `RAIL_WITHOUT_POTENTIAL` and `fr.derive.rail_scope` are gone; `RAIL_DUPLICATE_POTENTIAL` is part of `RAIL_IDENTITY_SHARED`.
- BREAKING: `fransys.derive.power_text` is gone: read `port_power_text(model, port)`.
- BREAKING: `drawn_with=` is gone from `d.device`, `d.terminal_strip`, `d.cable`, `d.harness` and `d.rack`, with `DRAWN_WITH_UNIT_UNWIRED`. Delete the argument; rebuild stored releases with `fr.release` (schema 44).
- BREAKING: `d.series`, `d.parallel`, `d.mate`, `d.earth`, `d.pair` and `d.layout.order` raise: write `fr.series(...)`, `fr.parallel(...)`, `fr.mate(...)`, `fr.earth(...)`, `fr.pair(...)`, `fr.layout.order(...)`, with no design argument. Rewrite each call by hand.
- BREAKING: `fr.poles` is gone: wire each pole with `Fn.pole(n)`, one `fr.series` per contact.
- BREAKING: `fr.TRACE`, `ConductorKind.TRACE`, `ConductorKind.LEAD` are removed and `Scope.link(kind=)` takes only "mount" and "bus". No replacement.
- BREAKING: WARNING `SIGNAL_MISMATCH` is gone (a later ERC returns it).
- BREAKING: `fr.mate` is refused with `MATES_DISABLED`, also between units; draw a cable or wires. `fr.derive.mates`, `harness_line_ends`, `line_designation`, `HarnessLineEnd`, `MateEnd`, `MateRow` and `[harness] branch_sep` are removed; `ConnectorRow.mate`, `mate_designation` and `ConnectorPin.mate_port_designation` and their CSV columns are gone (listing_version 19).
- BREAKING: the `[reference]` house table has no `width_sample` key (a stored release that holds it no longer loads); `fr.derive.NO_PLACE` is gone.
- BREAKING: a two-pin terminal part with no link between its sides is refused (`TERMINAL_WITHOUT_LINK`; add `links = [{ a = "internal", b = "external", kind = "conductive" }]`); a `switched` link is refused (`TERMINAL_LINK_SWITCHED`): state `conductive` or `protective`. Both codes are `TERMINAL_BLOCK_*` from 0.24.
- BREAKING: a part file may leave out `mpn` and `manufacturer` together, but not one of them. Such a part is found by `(library name, file name)` and prints empty cells. Schema 45: rebuild stored releases with `fr.release`.
- BREAKING: `fr.derive.SeriesParallel.bridges` is `non_series_parallel`; the `NOT_SERIES_PARALLEL` message says "non-series-parallel region".
- BREAKING: a listing orders item, conductor, net, nested-unit and boundary rows by natural order (`-K2` before `-K10`); `listing_version` is 20, and a release cut at 19 is cut again.
- BREAKING: the part-file `[connection]` table and `conductors_per_clamp` are gone. Delete the table from your part files.
- BREAKING: `rail=` names the conductor it is: write `rail=fr.L_PLUS`, `fr.L_MINUS`, `fr.M`, `fr.N`, `fr.L1` to `fr.L3` or `fr.PE`, where you wrote `rail=True` (`True` raises `TypeError`). The symbol follows the mark and prints the run's name; a strip's own rail prints the mark's marking (`M`, `L+`). No power symbol prints a protective device's tag any more (`24V -F2`), and a rail no longer prints its unit's tag. `RAIL_WITHOUT_POTENTIAL` is gone, and `RAIL_DUPLICATE_POTENTIAL` is now part of `RAIL_IDENTITY_SHARED`: two unjoined rails that print one name in a cabinet. `fr.derive.rail_scope` is gone.
- BREAKING: IEC terms replace three Fransys words (IEC-RENAMES-1). Part files: `gauge_mm2` is now `cross_section_mm2`; the author keyword `gauge=` is now `cross_section=`. A part file with `gauge_mm2` is refused, naming the new key (no alias); rename the key in each cable part. `PageKind.SHEET_INDEX` is now `PageKind.PAGE_INDEX` and its heading is "Pages"; `fr.derive.sheet_index_rows` is `page_index_rows`. The cable and wire list heading is "Cross-section mm2" and the CSV column `cross_section_mm2`. The finding code `LANE_TURNED` is gone (never raised). The public `fr.elecdef` (elecdef 0.9.0) renames `Breaker` to `CircuitBreaker` and `Throw` to `ContactCircuit`. Stored listings of version 16 and older still read; a stored model of schema 41 is refused by version: rebuild the release with `fr.release`.

## New in 0.24.1

- 0.24.0 was not published; 0.24.1 fixes its guide text.

## New in 0.24.0

- Tests, examples and the placement corpus no longer write tags the Level rules refuse (zero and leading-zero numbers, lower case, a stand-in class such as `J1`, `PSU1`, `DO1`, `Z07`). No output a consumer reads changes. No golden moved, so this change asks for no `listing_version` bump.
- Designations that carried a dash before a number (`-A1-n`) are now written `-A1n` in the parts list and the wire list. The cabinet listing goldens move (designation renames only).
- A designation number prints without leading zeros: `C01` is `C1`. `C1` and `C01` written in one scope with different texts are refused as a duplicate.
- `TerminalRow` and the terminal CSV have a new `feed_through` column, `true` or `false` in the CSV: whether a conductive link joins the terminal's two sides. The PDF terminal list does not print it. The listing_version is 18; stored releases at 17 still load.
- The electrical checks `RAIL_ON_FUSED` and `POTENTIAL_WITHOUT_SUPPLY` (and their rail checks) are deleted until the ERC exists. An input that raised them now builds with no finding for that cause. Nothing a consumer reads besides these two finding codes changes.
- The two codes are deleted on the owner's order that the electrical checks wait for the ERC.
- The test `test_a_rail_group_on_a_fused_terminal_is_an_error` goes with its check.
- The tests of the two deleted checks go with them.
- The documentation site is at https://fransys.bondahl.no/; the guide, the package metadata and the findings text name it.
- The guide calls the list of wires the connection table (IEC 61082-1), not the wire list. The function `wire_rows` and the CSV report `wires` keep their names.
- A framed unit's members stand in one row of a page when one row holds them. So a by-others device of one-pin connectors draws one frame, not two frames in two rows that overlap. Devices in the device's old row may move in x with their references. The page count is unchanged. In the pump-station example the cabinet's pages 3-4 references move 4A to 6A, 1A to 2A, 2A to 3A and 3A to 5A. When no row holds a unit's members, it draws one frame per row and the new looks WARNING OUTLINE_SPLIT names the fix.
- Lanes that share several symbols take the pitch of the topmost one, the symbol their heads feed. Strip terminals over a multi-pole breaker stand on its pole lines and their leads run straight.
- NEW: `fr.layout.keep_together(*groups)` keeps each function group's blocks together in one row of a page; the layout places the rest. A group no page holds whole, or one that spans units, gives the WARNING `KEEP_TOGETHER_SPLIT`; a group that draws nothing gives the ERROR `KEEP_TOGETHER_GROUP_DRAWS_NOTHING`.
- NEW: `fr.layout.break_before(group)` starts a page at a function group; the layout places the rest and every check still runs. A group that draws nothing gives the ERROR `PAGE_BREAK_GROUP_DRAWS_NOTHING`. The guide page "Tweak a drawing" lists every layout control and the build, look, rebuild loop.
- FIX (guide): a build with an `ERROR` writes no page SVG into `intermediates`; `build.md` said it did.
- A pipe table in a cover or notes text is now drawn (a header row, a `| --- |` row, body rows of the same width). A malformed table is still `MARKDOWN_UNSUPPORTED`, one finding per row.
- A detoured drop of a coil or pin no longer runs along its own net's trunk to the trunk's end. It keeps off its own net's wires but at its target. So it ends on the trunk (no more DANGLING_WIRE_END there).
- Three new library symbols, after IEC 60617 conventions: `detector-loop-point` (loop point detector) and `call-point-manual` (manual call point), each with the ports `in_plus`, `in_minus`, `out_plus` and `out_minus`, and `transmitter-3-wire` with `supply_plus`, `zero_volt` and `signal`. A part chooses one with `symbol = "<slug>"` on its function and names each pin's role with `symbol_port`; the pin's own name prints at the pin.
The contact kind words change; a saved model holds the new words, and the listing holds no kind word. listing_version is 18: 16 moved the bridge words (API-IEV-WORDS), 17 the cross-section key (IEC-RENAMES-1), 18 the `feed_through` column of the terminal list. Rename the settings keys and any reader of the column.

A release no longer writes `baseline/model.json`. An older folder keeps the file with the old kind words. Nothing reads it, and verify accepts it. No folder needs a rebuild for this change.

`fr.NetClass` and its presets stay. Derive row fields (`.pins`, `.ports`), record kinds and part-file `pin` keys stay for now. A `.pins` on a part block from your own part file is not a Fransys handle and does not change. IEV backs the words as follows. 151-12-12 (terminal) backs `Terminal`. 131-13-07 (node, in circuit theory) backs `Node`: wires are branches of ideal conductors, so a net is one node. 131-12-60 (port, for example a terminal pair) is why `Port` retires as a word for one connection point; it does not back `Terminal`. `TerminalBlock` is a Fransys name, not an IEV term. The listing holds none of these words, so `listing_version` stays 18.

- A unit's design-set designations.csv now has the reference column, with empty cells.
- Class codes containing A (QA, MA, ...) are now accepted.
- The docs site has a Rules and terms tab: Drawing rules (every rule the drawings follow) and Terms, generated from their sources.
- `hide_unused_pins` no longer silences FUNCTION_NOT_WIRED (FNW-ALONE-NESTED). An unwired function that is not declared `unused=` and is not on its unit's boundary now warns where the option hid it; declare real spares with `unused=`.
