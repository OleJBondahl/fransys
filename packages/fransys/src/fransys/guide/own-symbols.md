# Add your own symbol

> Offline copy. Read the official docs for your version at https://fransys.bondahl.no/X.Y.Z/ (X.Y.Z is `fransys.__version__`), or https://fransys.bondahl.no/X.Y.Z/llms.txt. Use this copy only offline.

A symbol the library lacks is one TOML file in a folder of your project. Name the folder in
your settings file, and a part file uses your symbol as it uses a library one.

Needs: a settings file ([Settings](settings.md)) and a part library ([Use a part library](parts.md)).

## Name the folder

```toml title="fransys.toml"
[symbols]
folder = "symbols"
standard = "own"
```

`folder` is relative to the settings file and holds one `.toml` file per symbol. `standard` names
your set (default `own`); every file states it as `reference.standard`. `fr.settings` reads the
folder and checks every file, and each `fr.build` draws from the library with your symbols added.
Each drawing's library version then ends in ` + own` and a 12-character hash of your symbols, so a
changed symbol shows as a changed version.

## Draw a new symbol

A file states the symbol's ports, its lines and its text slots on the M grid (1 M = 2.5 mm). This
valve is a 4 M box with two ports one port pitch (2 M) apart on its top side:

```toml title="symbols/valve-box.toml"
schema = 1
name = "Valve, drawn as a box"
kind = "symbol"
status = "unverified"
reference = { standard = "own", number = "valve-box" }

ports = [
  { id = "a", at = [0, -2], dir = "N" },
  { id = "b", at = [2, -2], dir = "N" },
]

elements = [
  { polyline = [[-2, -2], [2, -2], [2, 2], [-2, 2]], closed = true },
]

lint_allow = [
  { rule = "through-missing", reason = "a valve coil ends its connections at the box; none continues across it" },
  { rule = "port-isolated", reason = "no path of this symbol joins its two ports" },
]

[slots]
tag         = { at = [-2.5, 0], side = "W", box = [6, 1] }
"marking.a" = { at = [0.25, -1.25], side = "E", box = [0.5, 1] }
"marking.b" = { at = [2.75, -1.75], side = "S", box = [1, 0.5], turn = true }
```

The file name is its `reference.number`. The `tag` slot holds the designation, and a
`marking.<port>` slot holds each port's terminal marking. `lint_allow` names a check the symbol
breaks on purpose, with its reason.

## Build one from a library symbol

`parts` places a library symbol by its name, and `ports` and `[slots]` name what the new symbol
takes from it. This end switch is the library's make contact under a name of your own.

```toml title="symbols/valve-make.toml"
schema = 1
name = "Valve end switch, make contact"
kind = "symbol"
status = "unverified"
reference = { standard = "own", number = "valve-make" }

parts = [
  { as = "contact", use = "make-contact" },
]

ports = { in = "contact.in", out = "contact.out" }

[slots]
tag           = "contact.tag"
"marking.in"  = "contact.marking.in"
"marking.out" = "contact.marking.out"
```

## Use it in a part file

A function names your symbol with `symbol` and binds each pin to a port with `symbol_port`, as for
a library symbol ([Describe a part in a part file](part-file-fields.md)). The example copies the
demo set into a project, writes a one-part library and draws the valve on a schematic.

```python title="design.py"
import shutil
import sys
from importlib.resources import as_file, files
from pathlib import Path
from typing import NamedTuple

import fransys as fr
from fransys.colours import BU

with as_file(files("demo_parts") / "symbols") as source:
    shutil.copytree(source, "symbols")
Path("fransys.toml").write_text('[symbols]\nfolder = "symbols"\n', encoding="utf-8")
Path("own_parts/parts").mkdir(parents=True)
Path("own_parts/__init__.py").write_text('"""My parts."""\n', encoding="utf-8")
Path("own_parts/library.toml").write_text(
    'schema = 2\nname = "own-parts"\nversion = "0.1.0"\ndescription = "a valve"\n', encoding="utf-8"
)
Path("own_parts/parts/valve.toml").write_text(
    """schema = 2

[part]
mpn = "OWN-VALVE-24"
manufacturer = "Own"
description = "Solenoid valve, 24 V DC"
category = "generic"
class_code = "M"

[[function]]
name = "coil"
kind = "generic"
symbol = "valve-box"
ports = [
    { name = "A1", role = "generic", side = "line", symbol_port = "a" },
    { name = "A2", role = "generic", side = "load", symbol_port = "b" },
]
""",
    encoding="utf-8",
)
sys.path.insert(0, ".")
Path("cover.md").write_text("# Cabinet\n", encoding="utf-8")


class Cabinet(NamedTuple):
    pass


@fr.unit("cab", revision=1, interface_version=1, date="2026-01-01", text="First", by="XX", title="Cabinet", number="C-1")
def cabinet(c):
    x1 = c.terminal_strip("X1", "DEMO-TB-2.5", 2)
    y1 = c.device("Y1", "OWN-VALVE-24")
    fr.series(x1[1], y1.coil, x1[2], wire=(BU, 0.75))
    return Cabinet()


d = fr.design("own_parts", "demo_parts")
d.add(cabinet, "U1")
doc = fr.document("cab", "cab", pages=(fr.PageKind.COVER, fr.PageKind.SCHEMATIC), cover=Path("cover.md"))
result = fr.build(d, doc, settings=fr.settings("fransys.toml"))
assert "UNKNOWN_SYMBOL_KEY" not in {f.code for f in fr.check(result)}
page = next(iter(result.drawings.values()))
assert "valve-box" in {symbol.key for symbol in page.symbols}
assert " + own " in page.library_version
```

## The rules

- A file name is a slug: lowercase words and digits joined by single hyphens, starting with a letter.
- The file name equals `reference.number`, and `reference.standard` equals `[symbols] standard`.
- A library symbol's name is refused: rename the file and its `reference.number`.
- Every point sits on the M grid. A port sits on the 1 M wiring grid, and ports on one side stand a
  multiple of the port pitch apart.
- A symbol has a `tag` slot and a `marking.<port>` slot for each port.
- A check that fails is an error; a warning is dropped.

## What a refusal looks like

`fr.settings` raises `SettingsError` naming the settings file, each symbol file and its fix:

```python title="design.py"
clash = Path("symbols/make-contact.toml")
clash.write_text(Path("symbols/valve-box.toml").read_text(encoding="utf-8"), encoding="utf-8")
try:
    fr.settings("fransys.toml")
except fr.SettingsError as e:
    assert "make-contact.toml: make-contact is a standard symbol; rename the file" in str(e)
else:
    raise AssertionError("expected SettingsError")
```

## Related

- [Settings](settings.md): the `[symbols]` table.
- [Describe a part in a part file](part-file-fields.md): the `symbol` and `symbol_port` fields.
- The full symbol file format: `SYMBOL_INTERFACE.html` in the installed `symdef` package.
