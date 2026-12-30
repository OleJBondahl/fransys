# Names and types

> Offline copy. Read the official docs for your version at https://fransys.bondahl.no/X.Y.Z/ (X.Y.Z is `fransys.__version__`), or https://fransys.bondahl.no/X.Y.Z/llms.txt. Use this copy only offline.

This page lists the public names of the facade's handles and signal types, then the keyword
arguments of the record constructors. The keywords of the `d.*` calls are in `keywords-design.md`, those of the connection calls in `keywords-connections.md`.
Those of the handle methods and layout hints are in `keywords-handles.md`, those of the `fr.*` functions in `keywords-output.md`.

## Signal types and short names

A signal type says what kind of PLC channel or field signal a function asks for. The facade
gives the common ones short names. `fr.DI`, `fr.DO`, `fr.AI` and `fr.AO` are all members of
`fr.elecdef.Signal`, and each is passed as the `signal` of `plc`.

- `DI`: a digital input, `Signal.DI`.
- `DO`: a digital output, `Signal.DO`. `DO` belongs with `DI`, `AI` and `AO` as one of the four short names.
- `AI`: an analog input, the 4-20 mA current loop, `Signal.AI_CURRENT`. Analog voltage inputs have no short name.
- `AO`: an analog output, the 4-20 mA current loop, `Signal.AO_CURRENT`. Analog voltage outputs have no short name.

The short names cover only the current loops and the
two digital kinds. Use the full member, `fr.elecdef.Signal.<NAME>`, for the rest:

- `fr.elecdef.Signal.AI_VOLTAGE` and `fr.elecdef.Signal.AO_VOLTAGE`: analog voltage inputs and outputs.
- `fr.elecdef.Signal.RTD`: a resistance temperature detector, such as a Pt100.
- `fr.elecdef.Signal.TC`: a thermocouple.
- `fr.elecdef.Signal.RELAY`: a relay signal.

```python title="design.py"
import fransys as fr

assert fr.DI is fr.elecdef.Signal.DI
assert fr.AI is fr.elecdef.Signal.AI_CURRENT
rtd = fr.elecdef.Signal.RTD  # no short name; pass it as the `signal` of `plc`
```

## Handle types

Handles are the objects a design returns and the reader holds. A consumer does not build them.

- `Device`: one device, such as `Q1`. It reaches a function by name (`Q1.coil`); a pin is on its function (`Q1.main[2]`). An unknown function raises and lists the candidates. `Q1.designation` is the designation the call gave, or `None`. It is generic, `fr.Device[Names, Gives]`, and the bare `fr.Device` is every device but a box: the device of `d.device(designation, None, external=True, terminals=...)` is a `fr.Device[Any, fr.Terminal]` (its attributes are pins).
- `Fn`: one function of a device, such as `K1.coil`. It reaches a pin by brackets (`Q1.main[2]`) or by name (`K1.coil.A1`). An unknown pin raises and lists the pins it has. It is generic in the pin numbers, `fr.Fn[Numbers]`; the bare `fr.Fn` accepts any. `Fn.plc` requests a PLC channel.
- `Terminal`: one connection point of one `Fn`. It has an `id`, an authoring `key`, a `name` that brackets match, and a `role`, such as `INTERNAL` or `EXTERNAL`.
- `Run`: a run of terminals on a strip, from `x1.run(...)`. It reaches a terminal by brackets (`run[1]`).
- `Cable`: one cable from `d.cable`. `w1.core(BN, a, b)` wires a core.
- `AcSupply`: what `d.ac_supply` returns. It holds the rails `L1`, `L2`, `L3` and `N` when it was given one.
- `DcSupply`: what `d.dc_supply` returns. It holds the rails `plus`, `minus` and `mid`.
- `SupplyRail`: one rail of a supply, such as `supply.L1` or `supply.plus`.
- `UnitDef`: what `@fr.unit` returns, the release of one unit. `d.add(definition, "U1")` builds it; a function that takes build arguments returns one.
- `Throw`: one throw of a changeover, `k1.co.make` or `k1.co.brk`. It stands in a `fr.series` call as an element. A consumer does not build one (its `fns` are the changeover functions). A generated parts module declares it on every changeover function.
- `Location`: a declared place, what `d.location(name, text)` returns. `location=` on `d.device`, `d.cable`, `d.terminal_strip`, `d.add` and `d.rack` takes it; a name string is refused.
- `TypedDevice`: the base a generated parts module subclasses once for each part. Its `mpn` (or `key`, for a part with no MPN) is its whole contract. It adds no behaviour: the subclass only declares functions and pins.
- `TypedFn`: the base a generated parts module subclasses for one function of one part. It adds no behaviour. Its subclass declares pins for the type checker.
- `BuildResult`: the result of `fr.build`, and only `fr.build` makes one: `BuildResult(...)` raises `TypeError`, and so does `dataclasses.replace` with another `model` or `findings`; annotate with it and never construct it. It holds `model`, the frozen and laid-out `Model`, `findings`, every finding collected while building it, and `settings`, the `Settings` the build used. `drawings` holds each schematic page's `Drawing`, with its placed `rows` (see `readability.md`); `later_drawings` holds the `Drawing` of each page a second document shows, keyed by document and page, with that document's numbers. `page_svgs` holds each schematic page's SVG, drawn once and reused by `check` and `write`. `diagrams` holds the block-diagram sheets the document keeps, and is empty when it keeps none.
- `Settings`: the frozen value of `fr.settings(...)`, with the fields `paper`, `paper_by_kind`, `pdf`, `look` and `layout` (settings.md).
- `SettingsError`: raised by `fr.settings` for a file or `paper=` that is wrong. Its message names the file, the key and the keys known there.

## Type checking

A script written in this guide's spellings type-checks with no `ty: ignore` and no `Any`. Your ty settings need nothing.

- For full checking, generate a parts module (`fr.parts_module`, parts.md) and pass its classes to `d.device`. Each function and pin is a typed attribute, brackets take only the part's pin numbers, and a misspelt name is a type error.
- A device made from an MPN string is checked only at run time: a call on it checks nothing. Annotate it `fr.Device` to check the calls on it.
- A box device (`d.device(..., external=True, terminals=...)`) is annotated `fr.Device[Any, fr.Terminal]`.
- A `fr.Device` has no pins of its own: `q1[2]` and `q1.A1` are refused with the function spelling (`q1.main[2]`, `q1.coil.A1`). A part-less box is the exception.
- Every handle in "Handle types" has a name on `fr`, so `fr.Device`, `fr.AcSupply` or `fr.UnitDef[Io]` annotates a parameter or a return.
- A function of a device is a `fr.Fn`: `k1.coil` and `q1.main` type as `fr.Fn`. A pin is a `fr.Terminal`: `k1.coil.A2`, `q1.main[2]` and `k1.coil.A1`. `k1.co.make` and `k1.co.brk` are changeover throws (`fr.Throw`); a generated changeover function declares both.
- A pin chosen by an `int` loop variable is a ty error against a typed part's pin names: loop over `fn.terminals`. A computed name, `f"CH {n}"`, is a ty error too.
- A wrong function or pin name is a run-time error. It raises and lists the names the part has. A pin named `+` or `-` is the attribute `_plus` or `_minus`.
- A unit with build arguments is a factory that returns `fr.UnitDef` (units.md, "Variants and revised copies").

## Severity

`Severity` says how much a `Finding` blocks a downstream output. The facade alone decides which
severities block which outputs.

- `ERROR`: blocks every export. `write` raises and writes nothing while any error finding remains. There is no escape hatch.
- `WARNING`: worth a look. It blocks nothing under the facade's policy.
- `INFO`: worth noting. It blocks nothing under the facade's policy.

## Model and Finding

The facade builds these records. A consumer reads them and does not construct them. `freeze`
builds a `Model`, and the domain validators and the facade build the `Finding` values.

### Model

`Model` is the immutable, validated result of `freeze`. Everything reachable from it is deeply immutable, and `freeze` checks that.

- `schema_version`: the model schema number. `freeze` stamps the number this build knows. Reading data with a number this build does not know raises an error.
- `aliases`: a map from a retired id to the id that replaces it. `freeze` rewrites every reference to a retired id into one to its replacement. `Draft.alias` fills it.
- `origins`: a map from an id to its `Origin`, the file, line and note where the record was authored. It sits outside the tables. Moving a line does not change the digest.
- `digests`: one digest for each registered namespace, such as `core`, `facet` or `layout`. A change to `layout` records leaves the `core` and `facet` digests alone.
- `digest`: one digest that combines the `digests`. A generated parts module records it as its library digest. `fr.design` refuses a stale module, so a library change must be regenerated before use.
- `Model.origin_of` and `Model.key_of` read `origins` and the tables. See `target` below.

### Finding

`Finding` is one reported engineering problem. Every domain validator emits this one shape. All four fields are required keyword arguments.

- `code`: a stable `UPPER_SNAKE` string, such as `NODE_UNREALISED`. The module that emits it lists it. The reader sees it in the findings list. The order is error, warning, then info, and inside each band by `code`, then `subjects`, then `message`.
- `severity`: a `Severity`. Only `ERROR` stops an export. See the Severity section above.
- `subjects`: the ids the finding is about. They are stored once each, in id order, so the order a validator found them in does not matter.
- `message`: the text a reader sees. For a `write` finding the facade's `describe` turns it into printed text first. A `release` finding prints its message as written.

## Draft calls

A `Draft` collects records from input files before `freeze`. Inputs call these methods. A consumer
rarely does.

- `origin` on `Draft.add` and `Draft.extend`: the `Origin` the records are attributed to. It is required, with no default. An identical record already present keeps the smaller origin by `(file, line, note)`, so call order does not matter. A different record under the same id raises a merge conflict. `extend` is not atomic: a conflict leaves the records before it in place.
- `old` on `Draft.alias`: the id that has been retired. The `new` argument is its replacement. It raises when `old` is `new`, the two are of different kinds, or `old` is already retired in favour of another id. The input decoder and the merge both call it.
- `target` on `Draft.key_of`, `Draft.origin_of` and `Draft.record_of`: the id to look up. `key_of` returns the record's authoring key, `origin_of` returns its `Origin`, and `record_of` returns the record itself. Each returns `None` when nothing is held. `record_of` does not follow an alias.
- `target` on `Model.key_of` and `Model.origin_of`: the same lookup on a frozen `Model`. `key_of` returns `None` when no record holds the id. `origin_of` returns the `Origin` or `None`. The `describe` function asks it where an id was written.
