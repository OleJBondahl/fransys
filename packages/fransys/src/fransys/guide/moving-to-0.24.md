# Upgrade to 0.24

> Offline copy. Read the official docs for your version at https://olejbondahl.github.io/fransys/X.Y.Z/ (X.Y.Z is `fransys.__version__`), or https://olejbondahl.github.io/fransys/X.Y.Z/llms.txt. Use this copy only offline.

0.24 is not released yet. These changes already ship in 0.23 releases from 0.23.61 on, and
0.24.0 gathers them. Read the BREAKING lines first.

## Unreleased

- BREAKING: the connection verbs move from the design to `fr`. `d.series`, `d.parallel`, `d.mate`, `d.earth`, `d.pair` and `d.layout.order` raise and name the `fr` call: write `fr.series(...)`, `fr.parallel(...)`, `fr.mate(...)`, `fr.earth(...)`, `fr.pair(...)` and `fr.layout.order(...)`. A verb reads its design from its handles, so it takes no design argument. A call whose handles come from two designs raises and names the design to reach through; a unit's interface strip counts as its container's. There is no alias. Rewrite each call by hand.
- BREAKING: `fr.poles` is gone. Wire each pole with `Fn.pole(n)`, one series per contact: `fr.series(qa.element.pole(k), co.make, m1.motor.pole(k))`.
- BREAKING: `fr.TRACE`, `ConductorKind.TRACE` and `ConductorKind.LEAD` are removed; `Scope.link(kind=)` takes only "mount" and "bus"; no replacement, no consumer used them. Board copper has no kind until PCB returns.
- BREAKING: WARNING `SIGNAL_MISMATCH` is gone (an electrical check; a later ERC returns it).
- BREAKING: these names change. There is no alias: rename each one in your code.

| Old | New |
| --- | --- |
| part TOML `kind = "contact_no"`, `"contact_nc"`, `"contact_co"` | `"contact_make"`, `"contact_break"`, `"contact_changeover"` (an old value is refused with `ENUM_VALUE`, which lists the new ones) |
| a part function you named `no` or `nc` (`name = "no"`) and its handle `s1.no`, `s1.nc` | your own word, named by role then kind (`part-names.md`): the demo parts and examples name them `make` and `brk` (`s1.make`, `s1.brk`). Fransys checks no function name |
| `.no`, `.nc` on a changeover (`k1.co_1.no`; a group `q.no`) | `.make`, `.brk` (`k1.co_1.make`, `k1.co_1.brk`; `q.make`, `q.brk`) |
| `d.function(name, text)` | `d.group(name, text)` |
| `tag=` on `d.device`, `d.terminal_strip`, `d.cable`, `d.harness`, `d.rack`, `d.add` | `designation=` |
| `tag=` on the engine call `d.item` (and its `strip`, `cable`, `harness` forms) | `designation=` |
| `Device.tag` | `Device.designation` |
| `place=` on `fr.design` and on the device calls above | `location=` |
| csv column `jumper_group` | `bridged_run` (head "Bridged run") |
| settings keys `head_jumper_group`, `csv_jumper_group` | `head_bridged_run`, `csv_bridged_run` |
| `TerminalRow.jumper_group` | `TerminalRow.bridged_run` |
| `jumper_lanes`, `jumper_lane_count`, `JumperLane`, `JumperLanes` (derive) | `bridge_lanes`, `bridge_lane_count`, `BridgeLane`, `BridgeLanes` |
| `ConductorKind.JUMPER`, saved value "jumper", conductor key `jumper` | `ConductorKind.BRIDGE`, "bridge", `bridge` |
| demo part `DEMO-JUMPER-BAR-3P` | `DEMO-BRIDGE-BAR-3P` |

The contact kind words change as the table says; a saved model holds the new words, and the listing holds no kind word. listing_version is 17: 16 moved the bridge words (API-IEV-WORDS), 17 the cross-section key (IEC-RENAMES-1). Rename the settings keys and any reader of the column.

A release folder's `baseline/model.json` keeps the old kind words; nothing reads that file back, so no folder needs a rebuild for this change.

- BREAKING: IEC terms replace three Fransys words (IEC-RENAMES-1). Part files: `gauge_mm2` is now `cross_section_mm2`; the author keyword `gauge=` is now `cross_section=`. A part file with `gauge_mm2` is refused, naming the new key (no alias); rename the key in each cable part. `PageKind.SHEET_INDEX` is now `PageKind.PAGE_INDEX` and its heading is "Pages"; `fr.derive.sheet_index_rows` is `page_index_rows`. The cable and wire list heading is "Cross-section mm2" and the CSV column `cross_section_mm2`. The finding code `LANE_TURNED` is gone (never raised). The public `fr.elecdef` (elecdef 0.9.0) renames `Breaker` to `CircuitBreaker` and `Throw` to `ContactCircuit`. Stored listings of version 16 and older still read; a stored model of schema 41 is refused by version: rebuild the release with `fr.release`.

- Class codes containing A (QA, MA, ...) are now accepted.
- The docs site has a Rules and terms tab: Drawing rules (every rule the drawings follow) and Terms, generated from their sources.
