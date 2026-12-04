# Part-file contract

Version 1. Parts are data, not code: TOML files in a data package that the loader reads and the
lint checks.

## Purpose and audience

This contract is for someone writing a part library without reading Fransys's source. A part
library is a Python data package of TOML files and no code. This document is enough to write one that
`fransys_parts.load` and `fransys_parts.lint` accept.

## Library layout

```
<library-package>/
  __init__.py
  library.toml
  parts/
    relay-2co-24vdc.toml
    terminal-feedthrough-2_5.toml
    cable-4g1_5.toml
    ...
```

- `__init__.py` carries a one-line docstring and no code: it only makes the directory importable
  by `load(package)`.
- `library.toml` sits at the package root and describes the library as a whole.
- Every part lives in its own file under `parts/`. The loader ignores the filename; a lowercased,
  hyphenated MPN or short description is expected.
- TOML is read with stdlib `tomllib` and `parse_float=Decimal`. No other file format is
  accepted.

## `library.toml` fields

| Field | Type | Meaning |
|---|---|---|
| `schema` | integer | The part-file schema version this library is written against. See "Versioning" below |
| `name` | string | The library's name, recorded on the model so a drawing states which library it used |
| `version` | string | The library's own version, recorded alongside `name` |
| `description` | string | Free text, not read by the loader |

## Part file tables

Every part file carries `schema = 2` at the top, then the tables below. Fields named here match
the model's records (the core kinds and the facets); a field not listed there is out of contract.

Any field below typed as "a `<Name>` value" takes the string value of a member of that enum in
`fransys_model.vocab.enums`. That module is the authority: the allowed-values lists in this
contract are copied from it and can go stale, the module cannot.

### `[part]`

One per file. Maps to the model's `Part`.

| Field | Type | Meaning |
|---|---|---|
| `mpn` | string | Manufacturer part number. The only home of this fact once loaded |
| `manufacturer` | string | |
| `description` | string | |
| `category` | string | A `PartCategory` value: `"electromechanical"`, `"protection"`, `"terminal"`, `"cable"`, `"connector"`, `"plc_module"`, `"board"`, `"generic"` |
| `class_code` | string | 1 to 3 uppercase letters, IEC 81346-2:2019, seeding numbering (`"K"`, `"QA"`, `"X"`). The first letter is one of `B C E F G H J K M N P Q R S T U W X`; A, I and O are forbidden and D, L, V, Y and Z reserved (parts lint) |
| `catalogue_description` | string | Optional. The maker's catalogue wording, apart from `description` (BOM text). The Wago export writes it as the module's `Description`; without it, `description` (WAGO-CDP, R1821) |
| `operated_by` | string | Optional. An `OperatedBy` value, what operates the part's contacts as sold: `"push"`, `"mushroom"`, `"turn"`, `"position"` (parts-0020). A head sold apart from its blocks states it and has no function; its blocks join it with `parent=` |

### `[[function]]`

Zero or more per file, one array entry per function the part has. Maps to the model's
`FunctionTemplate`, with nested `ports` mapping to `PortTemplate` and nested `links` mapping to
`InternalLink`.

| Field | Type | Meaning |
|---|---|---|
| `name` | string | Function name, stamped onto every instance |
| `kind` | string | A `FunctionKind` value: `"coil"`, `"contact_no"`, `"contact_nc"`, `"contact_co"`, `"protection"`, `"switch"`, `"terminal"`, `"connector"`, `"plc_channel"`, `"supply"`, `"load"`, `"sensor"`, `"signal"`, `"actuator"`, `"generic"` |
| `symbol` | string | Optional. Symbol key: a lowercase, hyphenated slug naming a symbol in `electrical-symbols`. A function with no `symbol` gets no authored `layout.symbol_choice`, and the layout engine's rules by kind apply |
| `energy` | string | Optional, on a supply or load function only: `"in"` or `"out"`. Default: load in, supply out. Any other kind fails lint (`ENERGY_ON_NON_POWER`) |
| `potential` | string | `"PE"` on a PE terminal; `role = "pe"` there fails lint (`PE_ROLE_ON_TERMINAL`) |
| `ports` | array of tables | See below. At least one entry |
| `links` | array of tables | See below. Optional; omit for a function with no internal connectivity |

`ports` entries:

| Field | Type | Meaning |
|---|---|---|
| `name` | string | The part's own terminal marking (`"13"`, `"A1"`). Unique within the part, except pins of connectors that print a label. Name a terminal as the device prints it (`IN1+`, `OUT-`); where printed names repeat on the part, by its function, numbered (`L`, `N`, `PE`, `24V1`, `GND1`, `S24V`, `F24V1`) (owner 2026-09-26, parts-0005) |
| `role` | string | A pin's boundary and pin role in one word: `"generic"`, `"internal"`, `"external"`, `"pe"`, or a throw role `"common"`, `"break"` (closed at rest), `"make"` (closed when operated). Every port of a `contact_co` function takes a throw role, whatever its pin name (`CHANGEOVER_ROLE`, decisions model-0091, parts-0007) |
| `symbol_port` | string | Optional. The role-named port of `symbol` this port maps to, e.g. `"in"`, `"out"`. A port with no `symbol_port` keeps its own name. A `symbol_port` on a function with no `symbol` is a lint error (`SYMBOL_PORT_WITHOUT_SYMBOL`). A `contact_co` port takes none: the drawing binds a changeover by its throw roles (`CHANGEOVER_SYMBOL_PORT`). A `connector` pin binds `in`, the wire side of its symbol: `out` stands at the mating face beside `mate` (`CONNECTOR_PIN_NOT_ON_WIRE_SIDE`) |
| `marking` | string | Optional. What a drawing prints on this pin, when it differs from `name`. Omit it to print `name`; write `""` to print nothing |
| `side` | string | Optional: `"line"` or `"load"`; else the marking fills it (parts-0010). A two-port function that a series passes through needs it when its marking gives no side |
| `conductor` | string | Optional: `"L1"`, `"L2"`, `"L3"`, `"N"`, `"L+"`, `"L-"`, `"M"`; not `"PE"` (use `role = "pe"`), filled likewise |
| `source_row` | string | Optional. The wiring row a wire on this pin takes, a `WiringRow` value: `"DC_SUPPLY"`, `"DC_GROUND"`, `"DC_CONTROL"`, `"DC_SIGNAL"`, `"AC_L1"`, `"AC_L2"`, `"AC_L3"`, `"AC_N"`, `"AC_CONTROL"`. Omit it to let the build resolve the row from the pin's net (model-0260); a `wire=` row map overrides it |
| `joins` | string | Optional. `"<function>.<port>"`: a connector header pin that joins a port of another function of the same part, with no conductor. See `part-file-connectors.md` (parts-0017) |

`links` entries:

| Field | Type | Meaning |
|---|---|---|
| `a` | string | A `name` from this function's `ports` |
| `b` | string | A `name` from this function's `ports` |
| `kind` | string | A `LinkKind` value: `"conductive"`, `"switched"` or `"protective"` |
| `rest` | string | Optional, `switched` only: `"open"` or `"closed"` |

A `protective` link is a fuse or breaker, closed in service. It ends the physical net but not the
supply rail (decision model-0122). An overload's main path is `conductive`.

In a `contact_co` function, every `switched` link joins the `common` port to a `break` or a
`make` port (`CHANGEOVER_LINK`). Two `make` ports and no `break`: `two-make-contact` (`no`, `no2`).

Rest state (decision parts-0008): a `contact_no` or `contact_nc` may omit `rest` and must agree
if it writes it. A `switch` or `generic` function must write `rest`. Lint, all
`ERROR`: `SWITCHED_LINK_WITHOUT_REST`, `REST_DISAGREES_WITH_KIND`, `REST_ON_UNSWITCHED_LINK`,
`CONTACT_WITHOUT_SWITCHED_LINK`, and `SYMBOL_REST_MISMATCH` (`make-contact` is open and
`break-contact` and `emergency-stop` closed).

### `[[supply]]`

Zero or more per file. Maps to the model's `supply` facet, which allows many per part.

| Field | Type | Meaning |
|---|---|---|
| `supplier` | string | |
| `supplier_part_number` | string | |
| `note` | string | Optional |

### `[footprint]`

At most one per file. Maps to the model's `footprint` facet (subject: `Part`).

| Field | Type | Meaning |
|---|---|---|
| `library` | string | A KiCad footprint library name |
| `name` | string | The footprint's name within that library |

Written into the KiCad netlist as `library:name` (design section 7). `fransys_kicad` writes
this reference; it does not read the footprint itself.

### `[cable_product]`

At most one per file. Maps to the model's `cable_product` facet (subject: `Part`).

| Field | Type | Meaning |
|---|---|---|
| `core_count` | integer | The author's checksum: the lint's `CABLE_PRODUCT_CORE_COUNT` compares it with `core_colours`. The model stores no count; it reads `len(core_colours)` (model-0082) |
| `core_colours` | array of strings | One entry per core, in core index order. Each is an IEC 60757 colour code: a base code, two base codes joined (`GNYE`), a base code with a number (`BK1`), or `SH` for a shield (model-0070); anything else is an ERROR |
| `gauge_mm2` | string | Cross-section in mm², read as `Decimal` |
| `shielded` | boolean | |
| `pairs` | array of tables, optional | One `{ cores = [a, b], screen = n }` per twisted pair: two core numbers, and its `SH` core if it has one. The drawing labels the pairs P1, P2 (CC8) |

`CABLE_PAIR_INVALID` (ERROR) refuses a core out of range or in two pairs. It also refuses a pair core that is `SH`, and a screen that is not `SH` or is named twice.

### `[function.block]`

Schema 1 called this table `[function.protection]`. A `protection` function names its device in `type`: `"fuse"`, `"mcb"`, `"motor_breaker"`,
`"overload"` or `"rcd"`. The loader writes it to `FunctionTemplate.protection_type`, null when absent.
Lint: `PROTECTION_WITHOUT_TYPE` (`WARNING`), `PROTECTION_TYPE_ON_NON_PROTECTION`
(`ERROR`), `PROTECTION_LINK_KIND` (`ERROR`, a `switched` link or a kind that does not fit the type)
and `SYMBOL_TYPE_MISMATCH` (`ERROR`, a symbol of another type).
A through link is `protective` for fuse, mcb, motor_breaker and rcd, and `conductive` for overload.

Default symbols (layout-0105). A `symbol` on the part or a layout choice always wins.

| Function | Symbol |
|---|---|
| switch operated by push, open / closed at rest | `push-button` / `push-button-break` |
| switch operated by mushroom, closed at rest | `emergency-stop` |
| switch operated by turn, open / closed at rest | `selector-make` / `selector-break` |
| switch operated by position, open / closed at rest | `position-switch-make` / `position-switch-break` |
| switch, open at rest | `make-contact` |
| switch, closed at rest | `break-contact` |
| `fuse` | `fuse` |
| `mcb`, `motor_breaker` | `circuit-breaker` |
| `overload` | `thermal-overload`, one box per pole |
| `rcd` | `rcd` |
| protection with no type | `circuit-breaker` |

A switch is operated by its own part's `operated_by`, else by the nearest holder's (layout-0220, model-0222). An emergency stop states `operated_by = "mushroom"`.

Poles (F4, model-0128). A pole is a switched or protective link, or a protection function's
conductive link. Poles run in natural marking order, line side on top; no side fact keeps marking order.

The `[function.connector]` table is in `part-file-connectors.md`.

### `[function.plc_channel]`

A sub-table of the `[[function]]` entry it describes (P1): a multi-channel PLC module part has
one `[[function]]`, and one `[function.plc_channel]`, per channel. Maps to the model's
`plc_channel` facet (subject: `FunctionTemplate`).

```toml
[[function]]
name = "di_3"
kind = "plc_channel"
ports = [{ name = "3", role = "generic" }]

[function.plc_channel]
signal = "di"
channel = 3
```

| Field | Type | Meaning |
|---|---|---|
| `signal` | string | An elecdef `Signal`, lowercase: `"di"`, `"do"`, `"ai_current"`, `"ai_voltage"`, `"ao_current"`, `"ao_voltage"`, `"rtd"`, `"tc"`, `"relay"` |
| `channel` | integer | Channel number on the module |

### `[function.signal]`

A `kind = "signal"` function: `signal` (as above), optional `output` (`"transistor"`, `"relay"`, `"triac"`).

### `[rating]`, `[function.rating]` and `[function.operating]`

`[rating]` (top level, at most one per file) is the part's own rating, e.g. a cable's rated
voltage; it maps to the `part_rating` facet (subject: `Part`). `[function.rating]` and
`[function.operating]` are sub-tables of a `[[function]]` entry; they map to the `rating` and
`operating` facets (subject: `FunctionTemplate`). `power_loss` is the heat given off at the rated load. `resistance`, `nominal_power` and
`nominal_current` are stated at the nominal `voltage`; no check reads the first two (model-0125, parts-0009).
A part states `power_loss` once, in `[rating]` or per function: both is `POWER_LOSS_TWICE` (`ERROR`).
A function takes its template's rating, else its part's, as a whole record: a template rating with only an AC value hides the part's DC value
(model-0079, parts-0004).

```toml
[[function]]
name = "coil"
kind = "coil"
ports = [{ name = "A1", role = "generic" }, { name = "A2", role = "generic" }]

[function.rating]
voltage = [{ nom = "250 V", at = ["AC"] }]
```

| Table | Fields, all optional |
|---|---|
| `[rating]`, `[function.rating]` | `voltage`, `current` (lists of figures), `power_loss` (one figure) |
| `[function.operating]` | `voltage`, `max_current`, `fault_current` (lists of figures); `fault_time_constant`, `capacity`, `resistance`, `nominal_power`, `nominal_current` (quantities) |
| `[function.block]` | `type` (a protection type); `breaking_capacity` (a list of figures) for `fuse`; `icn`, `icu`, `ics` (one figure each) for `mcb` and `motor_breaker` |

A quantity is a string: a number, a space and a unit symbol of `elecdef.Unit` (`"24 V"`, `"7.2 Ah"`, `"15 ms"`).
A figure is an inline table `{ role, min, nom, typ, max, at }` of quantities; the role defaults to `rated`
and `at` lists the conditions the figure holds: `"AC"`, `"DC"` and quantities such as `"1000 V"` or `"15 ms"`.
An operating `voltage` is one window figure `{ nom = "24 V", min = "18 V", max = "30 V", at = ["DC"] }`, with a further figure for
each other current kind; `max_current` and `fault_current` hold one `{ max, at }` figure per current kind. Each field takes only its
unit kind (a voltage field a volt unit); a wrong kind is `RATING_VALUE_INVALID`.
A DC breaking figure keeps its time constant as a condition:

```toml
[function.block]
type = "fuse"
breaking_capacity = [{ max = "15000 A", at = ["DC", "1000 V", "15 ms"] }]
```

A breaking figure with no voltage must state `min`: the lowest current a partial-range fuse
(an aBat link) breaks. It bounds no continuous current. `max_current` is a source's continuous current limit, charging included (decision model-0088). Breaking figures live in a function's block; a part-level `[rating]` has none.

A rating figure is above 0; a `[function.operating]` quantity may also be 0 (`"0 V"`: a source's minimum voltage),
decision parts-0006. A bare TOML float is `FLOAT_FORBIDDEN` and an integer is `FIELD_TYPE`. The rating lint codes
(`RATING_TABLE_EMPTY`, `RATING_VALUE_INVALID` and the two checks that read a rating) are in the findings guide. Only `max_current`, `nominal_current` and `fault_current` of the operating values are read. A part
with no current rating limits no branch (model-0088). The loader stores a rating as an elecdef `Rating`.
It stores a block with a breaking figure as a `Fuse` or `Breaker` in a `block` facet (model-0381).

### `[block]`

At most one per file. It holds the breaking figures of a part with one function that states them, e.g. a partial-range fuse link
(`type = "fuse"`, `breaking_capacity = [{ min = "4000 A" }]`).
It takes the keys of `[function.block]` for the type (`fuse`, `mcb` and `motor_breaker`).
It maps to the `block` facet of the part's one function (R853). A part with no or several functions refuses it.
A fuse link fitted in a holder gives the holder its figures. The lint is the one of `[function.block]`.

### `[pcb]`

At most one per file. Maps to the model's `pcb` facet (subject: `Part`); marks a board part.

| Field | Type | Meaning |
|---|---|---|
| `revision` | string | |

### `[connection]`

At most one per file. A terminal part states the conductors each of its points takes. It describes the part's one function.

| Field | Type | Meaning |
|---|---|---|
| `conductors_per_clamp` | integer | Wires and cable cores one point takes; a bridge counts none. Unset: 1, a device pin 2 |

A point with more conductors than this gets ERROR `POINT_OVERFILLED`. The fix is a part that takes more, such as the twin `DEMO-TB-2.5-TWIN`, or a second terminal bridged to this one.

```toml
[connection]
conductors_per_clamp = 2
```

## Rules

- **No floats.** Every table is read with `parse_float=Decimal`. A bare TOML float (`1.5`
  unquoted) is `FLOAT_FORBIDDEN` wherever it sits in the file; write it as a string (`"1.5"`).
- **Quantities are strings read as `Decimal`.** `gauge_mm2` is the example.
- **Lengths are integer millimetres.** A length field is a plain TOML integer.
- **The symbol key is a slug.** `symbol` is lowercase and hyphenated (`"operating-device"`,
  `"change-over-contact"`), naming a key in `electrical-symbols`. `fransys_parts` checks the
  slug's shape only; the layout engine reports an unknown symbol or unbound port.
- **`symbol_port` names a role of the symbol, not a marking of the part.** The symbol knows
  shapes and calls its ports by role (`in`, `out`, `com`, `nc`, `no`). The part knows markings
  and calls the same ports by what is printed on it. `ports.marking` overrides what is printed (design section 6). A changeover binds by its throw roles.
- **Footprint is `library:name`.** Never a bare name.
- **No multi-line strings.** The loader finds a record's line by scanning the file text once for
  table headers (decision parts-0001); a multi-line string could hide a header. No string value
  may contain a line break (lint: `MULTILINE_STRING`, checked on the parsed values).
- **A file that cannot be read is a finding, not a crash.** An unreadable or non-UTF-8 part file is
  `FILE_UNREADABLE`; `lint` and `load_path` still check every other file.

## Worked examples

The demo part library, `examples/demo-parts/`, is the worked example of this contract and the fixture every test builds on. Its files are shown in the parts package README, `packages/fransys-parts/README.md`.

## Packaging and pinning

A part library is an ordinary Python data package: no build step beyond packaging the TOML
files, no Fransys code inside it.

- **Normal use.** A project pins the library as a git dependency with an exact
  revision: `co-parts = { git = "https://...", rev = "<sha>" }` in its `pyproject.toml`.
  `uv.lock` then pins the resolved commit, so a build needs no access to the library
  repository.
- **While authoring new parts.** The project instead points `[tool.uv.sources]` at a local
  checkout (`co-parts = { path = "../co-parts", editable = true }`), so edits to a part file are
  picked up without a commit and a re-pin. This is switched back to the git form before the
  change ships.
- `fransys_parts.lint` is meant to run in the library's own CI, so a bad part fails there and
  never reaches a project's build.

## Versioning

- `schema` (an integer, `2` today) is the part-file schema version, not the library's own `version`.
  A library can ship many releases against one `schema`.
- A breaking change to this contract (a renamed field, a changed meaning, a removed table) bumps
  `schema`. It is never changed in place under the same number.
- The accepted `schema` values are a private set in `fransys_parts` (not public API); today only 2;
  a `schema = 1` file is `PART_SCHEMA_OLD`. `library.toml` and every part file carry `schema`. A value outside
  the accepted set is the lint finding `SCHEMA_UNSUPPORTED`, naming the file and the value
  found. A part file whose `schema` differs from its `library.toml` is `SCHEMA_MIXED`.
- There is no converter: a schema 1 library is rewritten by hand (parts-0026). A library bumps `schema` for every part file in one commit.
