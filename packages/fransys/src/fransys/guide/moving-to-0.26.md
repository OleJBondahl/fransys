# Upgrade to 0.26

> Offline copy. Read the official docs for your version at https://fransys.bondahl.no/X.Y.Z/ (X.Y.Z is `fransys.__version__`), or https://fransys.bondahl.no/X.Y.Z/llms.txt. Use this copy only offline.

This page lists every public name and call that 0.26.0 renames or removes, with the old spelling beside the new one. If your project uses none of the old spellings, you have nothing to change.

## Breaking in 0.26.0

- BREAKING: a function handle takes no string in brackets; see [Pins](#pins).
- BREAKING: three finding codes are renamed and two are removed, with no alias; see [Finding codes](#finding-codes).
- BREAKING: three `elecdef` records are renamed, with no alias; see [Part records](#part-records).
- BREAKING: names leave `fransys_model.derive`, `fransys_el` and `fransys_layout`; see [Removed names](#removed-names).
- BREAKING: three symbol ids are renamed; see [Symbol ids](#symbol-ids).

## Pins

A function handle takes an integer in brackets and a name as an attribute. A string in brackets is refused, and the error gives the spelling to write.

| 0.25 | 0.26 |
|---|---|
| `k1.coil["A1"]` | `k1.coil.A1` |
| `f1.element["2"]` | `f1.element[2]` |
| `f2.element["N1"]` | `f2.element.N1` |
| `g1.output["+"]` | `getattr(g1.output, "+")` |
| `m1.motor["PE"]` | `m1.motor.PE` |

A device handle still takes a string: `g1["+"]` stays. The `Item` and `Fn` handles of `fransys_author` take the same rule as a function handle.

```python title="design.py"
import fransys as fr

d = fr.design("demo_parts")
k1 = d.device("K1", "DEMO-RLY-2CO-24")
f1 = d.device("F1", "DEMO-MCB-C6")
f2 = d.device("F2", "DEMO-MCB-3PN-C16")
g1 = d.device("G1", "DEMO-PSU-24")
m1 = d.device("M1", "DEMO-MOTOR-4KW")

pins = (
    k1.coil.A1,
    f1.element[2],
    f2.element.N1,
    getattr(g1.output, "+"),
    m1.motor.PE,
    g1["+"],
)
```

## Finding codes

Change these names in your findings policy, filters and tests. A renamed code means what it meant before.

| 0.25 | 0.26 |
|---|---|
| `MARKER_UNPLACED` | `REFERENCE_UNPLACED` |
| `WIRE_OVER_MARKER` | `WIRE_OVER_REFERENCE` |
| `MARKER_STOOD_BLOCKED` | `REFERENCE_STOOD_BLOCKED` |
| `FUNCTION_HALF_CONNECTED` | removed |
| `CONDUCTOR_ON_UNINSTALLED` | removed |

## Part records

| 0.25 | 0.26 |
|---|---|
| `fr.elecdef.Connection` | `fr.elecdef.TerminationPoint` |
| `elecdef.Overload` | `elecdef.OverloadRelay` |
| `elecdef.PlcCard` | `elecdef.PlcIoUnit` |

Your part files do not change. This release uses `elecdef` 0.12.0 and `refdef` 0.5.2.

## Symbol ids

| 0.25 | 0.26 |
|---|---|
| `marker-arrow` | `reference-arrow` |
| `marker-arrow-turned` | `reference-arrow-turned` |
| `marker-box` | `reference-box` |

## Removed names

A row that says removed has no new spelling.

| 0.25 | 0.26 |
|---|---|
| `fransys_model.derive`: `ext_usage`, `ExtUsage` | removed |
| `fransys_model.derive`: `part_function_rows`, `PartFunctionRow`, `RatingFrom` | removed |
| `fransys_model.derive`: `is_control` | removed |
| `fransys_model.derive`: `core_on_pe_not_gnye` | removed |
| `wire_pitch(model)` | `library_grid(model).wire_pitch` |
| `wire_pitch(model, fine=True)` | `library_grid(model).wire_pitch_fine` |
| `fransys_el.drawn_power.PE_KEY` | `electrical_symbols.power_symbol_key("pe")` |
| `fransys_layout.drawing_reads.needless_bends` | removed |
| `fransys_layout.geometry`: `follow`, `port_exit` | removed |

Both `wire_pitch` and `library_grid` come from `fransys_model.derive.library_grid`.

`ext_usage` also leaves `fransys_model.derive.queries` and `fransys_model.derive.structure`. Three modules are gone: `fransys_model.derive.part_functions`, `fransys_model.derive.facts.pe_cores` and `fransys_layout.geometry.follow`.

With `core_on_pe_not_gnye` gone, a cable no longer refuses a core of another colour than green-yellow on a protective-earth pin.

In `fransys_layout.core`, the fields `Sym.unit` and `PagePlan.unit` are now the one field `PlacementProblem.unit`.

## New in 0.26.1

- Fixed: the connector list no longer says `no pin wired` for a board header wired through role ports. This covers `connector = "J1.1"` and `joins`. Each such header pin now lists its far ends and net.
- Known fault: a reference on a net that is split between pages can stand at the wrong pin of the net, without a finding. This can happen on nets of three or more pins, and on parallel loads. Check these references by hand.
- Known fault: a terminal wired between two box pins is drawn as a branch beside the wire, not on it. The terminal table is right; wire from it.
- Known fault: on a large board whose supply feeds legs on several rows and pages, a wire can be left out at a page or row break. The build reports it as CONNECTION_NOT_DRAWN.

## New in 0.26.0

- Three finding codes are renamed with no alias: `MARKER_UNPLACED` is now `REFERENCE_UNPLACED`, `WIRE_OVER_MARKER` is now `WIRE_OVER_REFERENCE` and `MARKER_STOOD_BLOCKED` is now `REFERENCE_STOOD_BLOCKED`. Match the new names in any findings policy, filter or test. The counts and the drawings are unchanged.
- Fixed: loads or contactors chained off a 0 V terminal no longer stop the build with `INK_WITHOUT_CONDUCTOR`. A closed 0 V ring is drawn with every conductor. Such a terminal hangs off the trunk as a short branch.
- Known fault: a cabinet with seven or eight pump feeders in one tall column can stop with `PLACEMENT_PROBLEM`.
- Known fault: the symbols of two potentials can touch at one point when their pins stand side by side. An example is 24 V and 0 V on a power supply unit. They are not connected.
- Known fault: a wire from a box pin can run along the outline of the box.
- A fourth fire symbol, `detector-loop-point-2out`: a loop point detector with `in_plus`, `in_minus` and two loops out, `out1_plus`, `out1_minus`, `out2_plus`, `out2_minus`. [Describe a part in a part file](part-file-fields.md) lists the ports of all four fire and gas symbols and builds a worked example for three cases.
