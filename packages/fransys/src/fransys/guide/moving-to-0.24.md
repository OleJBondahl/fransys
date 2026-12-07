# Moving to 0.24

> Offline copy. Read the official docs for your version at https://olejbondahl.github.io/fransys/X.Y.Z/ (X.Y.Z is `fransys.__version__`), or https://olejbondahl.github.io/fransys/X.Y.Z/llms.txt. Use this copy only offline.

This page lists what a 0.24 release changed that needs a change on your side. Read the BREAKING lines first.

## Unreleased

- Class codes containing A (QA, MA, ...) are now accepted.
- BREAKING: the connection verbs move from the design to `fr`. `d.series`, `d.parallel`, `d.poles`, `d.mate`, `d.earth`, `d.pair` and `d.layout.order` raise and name the `fr` call: write `fr.series(...)`, `fr.parallel(...)`, `fr.poles(...)`, `fr.mate(...)`, `fr.earth(...)`, `fr.pair(...)` and `fr.layout.order(...)`. A verb reads its design from its handles, so it takes no design argument. A call whose handles come from two designs raises and names the design to reach through; a unit's interface strip counts as its container's. There is no alias. To rewrite your project, run `just fr-verbs PATH`: it lists each call it would move, and each it skips with the reason, then `just fr-verbs --apply PATH` moves them and adds `import fransys as fr` where it is missing. Only a name bound to a Design in the file moves; skipped calls are yours to fix by hand.
- BREAKING: `fr.TRACE`, `ConductorKind.TRACE` and `ConductorKind.LEAD` are removed; `Scope.link(kind=)` takes only "mount" and "bus"; no replacement, no consumer used them. Board copper has no kind until PCB returns.
- BREAKING: these names change. There is no alias: rename each one in your code.

| Old | New |
| --- | --- |
| part TOML `kind = "contact_no"`, `"contact_nc"`, `"contact_co"` | `"contact_make"`, `"contact_break"`, `"contact_changeover"` (an old value is refused with `ENUM_VALUE`, which lists the new ones) |
| a part function you named `no` or `nc` (`name = "no"`) and its handle `s1.no`, `s1.nc` | your own word: the demo parts and examples now name them `make` and `brk` (`s1.make`, `s1.brk`). Fransys checks no function name |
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

The contact kind words change as the table says; a saved model holds the new words, and the listing holds no kind word. listing_version is 16. Rename the settings keys and any reader of the column.

A release folder's `baseline/model.json` keeps the old kind words; nothing reads that file back, so no folder needs a rebuild for this change.
