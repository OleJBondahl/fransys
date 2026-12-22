# electrical-symbols

Electrical graphical symbols as data. Every symbol is drawn from scratch in our own geometry, after
the conventions of IEC 60617. They are not IEC's drawings, and this repo is not affiliated with or
endorsed by IEC. The geometry is our own and has not been checked against the standard's drawings,
so every symbol carries `status = "unverified"`.

Status: version 0.23.11, shipped only inside its workspace's GitHub release; not published on PyPI.

## What is here

- `symbols/`: one TOML file per symbol. The file stem is the symbol's slug, which is also its
  `reference.number` and the name other symbols use to compose it.
- `library.toml`: the library's settings, and its `[grid]` and `[font]`, the one home of the drawing grid and the Regular text font (es-0069).
- `src/electrical_symbols/`: a thin Python package exposing `LIBRARY`, loaded from the bundled
  `bundle.json`. It also exposes `font_dir()`, the path to the vendored DejaVu Sans Condensed faces and their
  licence, which the facade passes to the PDF compiler. It also exposes `generic_box(port_names)` and `GENERIC_BOX_KEY`,
  the labelled-box placeholder layout draws for a function with no symbol. And `library_version()` /
  `LIBRARY_VERSION` is the one home of the version string placements record and
  a renderer compares.
- `build/` and `src/electrical_symbols/bundle.json`: the generated output, tracked in git so a
  symbol change shows up as a reviewable diff.

The toolkit `symdef` validates, resolves, lints and renders the files. It is a public library on PyPI, pinned by an exact version in the root `pyproject.toml` (root decisions 0015 and 0128). Later data packages for other
standards follow the same pattern.

## The design

The toolkit's packaged design guide (`symdef`'s `SYMBOL_INTERFACE.html`, read
through `importlib.resources`, root decision 0015 -- the one copy, shipped in its wheel) is the
binding, final spec and file format. Open it in a browser from the toolkit's own repository.
Symbols are definitions with role-named ports (`in`, `out`,
`anode`), explicit connectivity (nodes and paths), text slots for tags and terminal markings, and
composition by anchor instead of copied geometry. Units are modules (M = 2.5 mm).
Every symbol is drawn in our own geometry, after the conventions of IEC 60617; no drawing is
copied from the standard.

## The symbols

| Slug | Name | Kind |
|---|---|---|
| `actuator-mushroom` | Actuator (mushroom head, operated by pushing) | qualifier |
| `actuator-position` | Actuator (position switch, operated by a moving part) | qualifier |
| `actuator-push` | Actuator (operated by pushing) | qualifier |
| `actuator-turn` | Actuator (operated by turning) | qualifier |
| `break-contact` | Break contact | symbol |
| `break-contact-positive-opening` | Break contact with positive opening operation | symbol |
| `bridge-line` | Bridge mark line | element |
| `bridge-tick` | Bridge mark tick | element |
| `cable-column` | Cable column (core) | element |
| `cable-head` | Cable head (heading of a cable box) | element |
| `call-point-manual` | Manual call point | symbol |
| `capacitor` | Capacitor, general symbol | symbol |
| `card` | Card (module with channels) | symbol |
| `change-over-contact` | Change-over break before make contact | symbol |
| `circuit-breaker-function` | Circuit breaker function | qualifier |
| `circuit-breaker` | Circuit breaker | symbol |
| `coil` | Coil, general symbol | symbol |
| `connection-point` | Connection point | symbol |
| `connector-fixed` | Connector, fixed portion of an assembly | symbol |
| `contact` | Connector contact, no stated gender | symbol |
| `contact-female` | Connector contact, female (socket) | symbol |
| `contact-male` | Connector contact, male (plug) | symbol |
| `converter-dc-dc` | DC/DC converter | symbol |
| `current-transformer` | Current transformer, general symbol | symbol |
| `cut-marker` | Cut marker (partner page reference) | element |
| `diagram-box` | Diagram box (block diagram) | symbol |
| `diagram-box-by-others` | Diagram box, by others (block diagram) | symbol |
| `detector-loop-point` | Loop point detector | symbol |
| `detector-loop-point-2out` | Loop point detector, two outputs | symbol |
| `diode` | Semiconductor diode, general symbol | symbol |
| `earth` | Earth, general symbol | symbol |
| `emergency-stop` | Emergency stop, mushroom push-button with latching break contact | symbol |
| `fuse` | Fuse | symbol |
| `generic-box-frame` | Generic box frame | symbol |
| `generic-box-pole` | Generic box pole | symbol |
| `ground` | Ground, reference (0 V) symbol | symbol |
| `group-frame` | Group frame | element |
| `harness-frame` | Harness frame | element |
| `junction-dot` | Junction dot | element |
| `lamp` | Lamp, general symbol | symbol |
| `make-contact` | Make contact, general symbol | symbol |
| `motor-1ph-pe` | Induction motor, single-phase, squirrel-cage, with protective earth terminal | symbol |
| `motor-1ph` | Induction motor, single-phase, squirrel-cage | symbol |
| `motor-3ph-pe` | Induction motor, three-phase, squirrel cage, with protective earth terminal | symbol |
| `motor-3ph` | Induction motor, three-phase, squirrel cage | symbol |
| `operating-device` | Operating device, general symbol; relay coil, general symbol | symbol |
| `pin-cell` | Pin cell (table row) | element |
| `pin-cell-wide` | Pin cell, wide (table row) | element |
| `plc-channel` | PLC channel (column end) | symbol |
| `position-switch-break` | Position switch, break contact | symbol |
| `position-switch-make` | Position switch, make contact | symbol |
| `positive-opening` | Positive opening operation | qualifier |
| `power-supply` | Power supply, rail symbol | symbol |
| `protective-earth` | Protective earth | symbol |
| `psu` | Power supply unit (a.c./d.c. in, d.c. out) | symbol |
| `push-button-break` | Switch, manually operated, push-button, automatic return, break contact | symbol |
| `push-button` | Switch, manually operated, push-button, automatic return | symbol |
| `rcd` | Residual current operated circuit breaker | symbol |
| `rectifier-pe` | Rectifier, with protective earth terminal | symbol |
| `rectifier` | Rectifier | symbol |
| `reference-marker` | Reference marker (continuation flag) | element |
| `reference-arrow` | Marker arrow (reference marker, horizontal text) | element |
| `reference-arrow-turned` | Marker arrow (reference marker, text along the wire) | element |
| `reference-box` | Marker box (shared reference marker) | element |
| `residual-current-core` | Residual current sensing core | qualifier |
| `resistor` | Resistor, general symbol | symbol |
| `selector-break` | Switch, manually operated, turning, with stay-put, break contact | symbol |
| `selector-make` | Switch, manually operated, turning, with stay-put, make contact | symbol |
| `sheet-frame` | Sheet frame | element |
| `sheet-strip-bottom` | Sheet strip cell (bottom) | element |
| `sheet-strip-left` | Sheet strip cell (left) | element |
| `sheet-strip-right` | Sheet strip cell (right) | element |
| `sheet-strip-top` | Sheet strip cell (top) | element |
| `terminal` | Terminal | symbol |
| `terminal-fuse` | Terminal with fuse | symbol |
| `thermal-overload` | Thermal overload relay, thermally operated release | symbol |
| `title-block` | Title block | element |
| `title-block-logo` | Title block logo cell | element |
| `title-block-notice` | Title block with notice | element |
| `title-block-notice-line` | Title block notice line | element |
| `thermistor` | Thermistor, general symbol (NTC, PTC and Pt100 by the value text) | symbol |
| `transformer` | Transformer with two windings, general symbol | symbol |
| `transformer-box` | Transformer with two windings, boxed | symbol |
| `transmitter-3-wire` | Transmitter, 3-wire | symbol |
| `two-make-contact` | Two make contacts on a common | symbol |
| `unit-outline` | Unit outline | element |
| `unit-outline-by-others` | Unit outline, by others | element |
| `wire-marking` | Wire marking | element |
| `capacitor-polarised` | Capacitor, polarized | symbol |
| `crystal` | Piezoelectric crystal unit | symbol |
| `inductor` | Inductor, general symbol | symbol |
| `led` | Light-emitting diode, general symbol | symbol |
| `mosfet-n` | MOSFET, N channel, enhancement | symbol |
| `mosfet-p` | MOSFET, P channel, enhancement | symbol |
| `op-amp` | Operational amplifier | symbol |
| `transistor-npn` | Transistor, NPN | symbol |
| `transistor-pnp` | Transistor, PNP | symbol |
| `zener` | Semiconductor diode, Zener | symbol |

The `-pe` files are our own variants with a protective earth terminal. The two qualifiers are composed
into `push-button` and `circuit-breaker`.

`terminal`'s four stub leads are bound to their ports (`n`/`e`/`s`/`w`); an unwired one is
left out at render, never drawn as a bridge to a neighbour.

## Development

Run from the repository root:

```
uv sync
just ci                         # workspace gates, incl. this package's pytest gates
just build-electrical-symbols   # regenerate the tracked output
```

## Rules moved from docstrings

- `library_version`: a consumer re-uses it and keeps no copy; a renderer compares it with the version a placement records.
- `generic_box` module: layout's `resolve` stage calls it (layout-0042). The placeholder is a real toolkit symbol, converted through the ordinary recipe, not a private struct.
- `_pitch`: a marking shows the model port name, the part after the last `"."` (an item view names a port `<function>.<port>`). Width is about 0.65 M per character at the house text height. Add the 0.25 M wire offset and a gap, then round up to whole M so ports stay on the grid.
