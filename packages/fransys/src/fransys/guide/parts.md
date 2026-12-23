# Use a part library

> Offline copy. Read the official docs for your version at https://fransys.bondahl.no/X.Y.Z/ (X.Y.Z is `fransys.__version__`), or https://fransys.bondahl.no/X.Y.Z/llms.txt. Use this copy only offline.

A part library is a Python data package: TOML files describing parts, and no code. This page
covers starting a design from a library, the typed parts module, class codes, linting, load
failures and crimp contacts.

Needs: an installed part library (the examples use `demo_parts`) and `import fransys as fr`.

Fransys never reads a spreadsheet or a manufacturer's own format directly; every part your design
uses comes from an installed library written against the part-file contract. The contract itself is
the "Part file contract" page of the site, at the version you installed. Read it before you write a
library.

## Starting a design

`fr.design` takes the import names of one or more installed part-data packages and returns a
design `d` with every part, function and port of those libraries loaded. A device names its
part by manufacturer part number (MPN), as a string. This is the data-driven path: the part
list can come from a table or a file.

```python title="design.py"
# easy: start a design
import fransys as fr

d = fr.design("demo_parts")
d.device("H1", "DEMO-LAMP-24")
d.device("H2", "DEMO-LAMP-24")
```

A part is either a typed object from the generated parts module or an MPN string. That is one
argument of `d.device`, not two spellings of one task. Use the typed object when you write the
part by hand and want completion and checking, and the string when the MPN comes from data.
Two parts with one MPN from two makers have no spelling in this release.

Name a part's functions by role, then by kind (`part-names.md`).

## The typed parts module

The generator writes one Python module for a library: a class per part, with its functions and
pins as typed attributes. Your editor then completes `H1.lamp[1]` and flags a pin the part does
not have. Regenerate the module whenever the library changes. Run this from a shell:

```text title="Terminal"
python -m fransys parts-module demo_parts demo_typed.py
```

`fr.parts_module("demo_parts")` returns the same module as text, when a script writes the file itself.

A library written in schema 1 (0.21) is refused with `PART_SCHEMA_OLD`. Rewrite each part file and `library.toml` to schema 2 by hand and set `schema = 2`; the converter was removed in 0.23.

The part library generates this module and ships it, and the projects that use the library import it
rather than generate their own. A pin whose marking is not a Python name gets an attribute by the
one name rule (authoring.md): the pin `1/L1` is `k.main.P_1_L1` and `24V1` is `psu.P_24V1`, each checked by ty.
The pin is also `k.main.P_1_L1`. Pass `interface=` a tuple of the part's function names and a
misspelt name is a ty error.

The `part` argument of `d.device` is a string or a generated class. A string is checked when you
build. Two part names that map to one attribute fail generation, and so do two pins of one function.

A function stands in a `fr.series` when its line side is known: a coil's A1 and a contact's odd pin give it, else state `side`.

```toml title="part.toml"
[[function.port]]
name = "output_1"
side = "line"
```

`side` is `line` for the pin that stands toward the supply, or `load`. A two-pin output with no `side` is wired pin by pin: `fr.series(f.output_1, x1[3], wire=(BU, 0.75))`.

A pin that sources a wiring row, such as a drive's `U`, `V` and `W` outputs, states it with `source_row = "AC_L1"` (any `WiringRow` name). A `fr.series` wire from that pin then takes the row's colour without `wire=`.

The module records the library's digest. `fr.design(P, ...)` compares that digest with the
library it loads and raises an error naming the command above when the module is stale. A
whitespace edit in a part file is not stale; any changed fact is. The efficient level of the
task builds the same model with the typed module and a loop:

```python title="design.py"
# efficient: start a design
import subprocess
import sys

import fransys as fr

subprocess.run(
    [sys.executable, "-m", "fransys", "parts-module", "demo_parts", "demo_typed.py"], check=True
)
sys.path.insert(0, ".")
import demo_typed as P

d = fr.design(P)
for tag in ("H1", "H2"):
    d.device(tag, P.DEMO_LAMP_24)
```

## Class codes

A part's `class_code` seeds its printed designation (`-Q1`, `-Q2`). Recommended codes, IEC 81346-2:2019:

| Object | Code |
|---|---|
| Contactor, main switch, switch-disconnector | Q |
| Fuse, MCB (protection) | F |
| Relay, PLC coupler and modules, network switch | K |
| Overload relay, sensor, current transformer | B |
| Signal lamp, meter, display | P |
| Terminal, terminal strip | X |
| Plug, socket, board header (connector) | J |
| Power supply, transformer | T |
| Motor, solenoid actuator | M |
| Suppressor diode, resistor | R |
| Board (PCB), rack | U |
| Cable, harness | W |
| Heater | E |
| Push button, selector, emergency stop | S |

A board with several connectors whose pins repeat (`P01` on each) models one function per connector (kind `connector`); a list end then reads `-U2-J3:P04`.

A connector function states its shape in `[function.connector]`:

```toml title="part.toml"
[function.connector]
style = "header-4p"
poles = 4
gender = "female"
```

`style` and `poles` are required. `gender` (`male`, `female` or `genderless`) is optional; absent means the part does not state it. `marking` and `mates` are optional. `poles` is the elecdef `Connector` field of that name; `pincount` is no longer a key (decision model-0446). A connector function takes no `symbol`: it draws as a box. A `symbol` on one is refused (`CONNECTOR_SYMBOL_NOT_ALLOWED`).

## Loading a library without a design

`fr.parts` takes the same import names and returns a single `Draft` holding every part,
function, port and facet record, each carrying the file and line it came from. Use it to lint a
library or build without a design:

```python title="design.py"
import fransys as fr

parts = fr.parts("demo_parts")
```

Loading several libraries together, as in `fr.design("a", "b")` or `fr.parts("a", "b")`,
merges them into one library.

## Linting a library

`fr.lint(*libraries)` checks one or more libraries against the part-file contract without
building a model. It checks every part file's fields, enum values, port and link shapes, and the
cross-file rules (duplicate parts, duplicate connector labels, and so on), collected as
`Finding`s.

```python title="design.py"
findings = fr.lint("demo_parts")
assert not [f for f in findings if f.severity is fr.Severity.ERROR]
```

The argument is the library's import name, resolved exactly as `fr.parts` resolves it: an
installed package's own root, the directory that directly holds `library.toml`. For the demo
library that is `demo_parts`, the inner package, never `examples/demo-parts`, the outer
project folder that merely contains it (and holds the package's own `pyproject.toml`, not a
part file). Passing the project folder's name is the mistake to watch for. `fr.lint` and
`fr.parts` both want the package's own name, the same one you would give `uv add` or an
`import` statement.

## When a library fails to load

`fr.parts` runs the same checks `fr.lint` does before it builds anything, and refuses to load a
library that fails them. It raises `fr.PartLibraryError`, whose `findings` attribute holds
every finding lint collected, warnings included, not only the errors that caused the raise. So
does `fr.design`. A library with a genuine problem (a part file missing its required `[part]`
table, in this made-up example) never reaches your model.

```python title="design.py"
import sys
from pathlib import Path

Path("bad_parts/parts").mkdir(parents=True)
Path("bad_parts/__init__.py").write_text('"""A broken library, for this example only."""\n')
Path("bad_parts/library.toml").write_text(
    'schema = 2\nname = "bad-parts"\nversion = "0.0.1"\ndescription = "missing its [part] table"\n'
)
Path("bad_parts/parts/broken.toml").write_text("schema = 2\n")
sys.path.insert(0, ".")

try:
    fr.parts("bad_parts")
except fr.PartLibraryError as e:
    assert e.findings[0].code == "FIELD_MISSING"
else:
    raise AssertionError("expected PartLibraryError")
```

Catch `fr.PartLibraryError` around a load whose library you do not control yourself: one built
by a separate team or vendor. An uncaught `PartLibraryError` already stops your script right
there, with Python's own one-line traceback. Catching it instead gets you `e.findings`: every
finding the failed load collected, not only the one that raised. You can then report the library's
whole set of problems at once instead of fixing them one exception at a time.

## Add crimp contacts

`d.device("P1", "DEMO-HSG-4M", contacts="DEMO-CRIMP-M")` fits that contact part in every
used pin of a connector item: a plug, a housing, or any part with a connector function.
A mapping gives mixed contacts: `contacts={"1": "DEMO-CRIMP-M", "2": "DEMO-CRIMP-F"}`.

A used pin is one where a wire or a core lands. The BOM gets one line per contact part. Its count is
the used pins, and its designations are the housings, so one more wire adds one contact.
`contacts=` on a part with no connector function, an unknown pin name or an unknown part raises
AuthorError, and the call adds nothing. The contact part is a part file with no function.

## Part-file fields

The fields a part file states, and what it cannot state, are in [part-file-fields.md](part-file-fields.md).

## Related

- [Describe a part in a part file](part-file-fields.md): the fields a part file states.
- [Function names](part-names.md): how to name a part's functions.
- [Authoring a design](authoring.md): the design that uses the parts.
- [Import the netlist into KiCad](kicad.md): starting a part file from a KiCad symbol.
