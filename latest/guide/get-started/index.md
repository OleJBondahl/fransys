# Get started

Build a small motor starter from the demo parts, from an empty folder to a PDF of its schematic.
You need Python 3.15 and [uv](https://docs.astral.sh/uv/).

## 1. Install

Fransys is not on PyPI yet. In a new folder, write this `pyproject.toml`:

```toml title="pyproject.toml"
[project]
name = "starter"
version = "0.1.0"
requires-python = ">=3.15"
dependencies = ["fransys", "demo-parts"]

[tool.uv.sources.fransys]
git = "https://github.com/OleJBondahl/fransys"
tag = "vX.Y.Z"
subdirectory = "packages/fransys"

[tool.uv.sources.demo-parts]
git = "https://github.com/OleJBondahl/fransys"
tag = "vX.Y.Z"
subdirectory = "examples/demo-parts"
```

Replace `vX.Y.Z` with the release you pin, and run `uv sync`. `demo-parts` is a small invented part
library; your own parts come later ([Parts](../parts/index.md)).

`uv run python -m fransys help fr.build` now prints the entry for `fr.build`.

## 2. Write the motor starter

A breaker, a contactor and an overload relay feed a motor, and a 24 V circuit latches the
contactor. Save this as `starter.py`:

```python title="starter.py"
"""A small motor starter, built and written as PDFs into out/."""

from pathlib import Path
from typing import NamedTuple

import fransys as fr
from fransys.colours import BK, BU


class Starter(NamedTuple):
    x1: fr.TerminalStrip
    pe: fr.Run


@fr.unit(
    "motor-starter", title="Motor starter", number="MS-1",
    revision=1, interface_version=1, date="2026-10-06",
    text="v1", by="OJ",
)
def starter(c: fr.Design) -> Starter:
    x0 = c.terminal_strip("X0", "DEMO-TB-2.5")
    ac = c.ac_supply("400V", "230", x0[1], x0[2], x0[3])
    dc = c.dc_supply("24VDC", c.device("G1", "DEMO-PSU-24"))
    q0 = c.device("Q0", "DEMO-MCB-3P")
    q1 = c.device("Q1", "DEMO-CTR-3P-24")
    f1 = c.device("F1", "DEMO-OVERLOAD-3P")
    s1, s2 = (c.device(t, "DEMO-CTR-BLOCK-1NO1NC") for t in ("S1", "S2"))
    x1 = c.terminal_strip("X1", "DEMO-TB-2.5", pe="DEMO-TB-PE-2.5", interface=True)
    fr.series(ac, q0.element, q1.main, f1.main, x1, wire=(BK, 2.5))
    hold = fr.parallel(s2.make, q1.aux)
    control = (dc.plus, s1.brk, hold, f1.aux, q1.coil, dc.minus)
    fr.series(*control, wire=(BU, 0.75))
    return Starter(x1, x1.run("PE", 1))


d = fr.design("demo_parts")
field = d.location("F1", "Field")
s = d.add(starter, "U1")
m1 = d.device("M1", "DEMO-MOTOR-4KW", location=field)
w1 = d.cable("W1", "DEMO-CBL-4G1.5", location=field)
fr.series(s.x1, w1, m1.motor, wire=(BK, 2.5))
fr.earth(m1.motor.PE, s.pe[1])
cover = Path("cover.md")
cover.write_text("# Motor starter\n", encoding="utf-8")
K = fr.PageKind
pages = (K.COVER, K.SCHEMATIC, K.TERMINAL_LIST, K.CONNECTOR_LIST, K.CORE_LIST, K.PARTS_LIST)
targets = {"motor-starter": "motor-starter", "field": field}
docs = [fr.document(name, t, pages=pages, cover=cover) for name, t in targets.items()]
result = fr.build(d, *docs)
fr.write(result, Path("out"))
```

You now have `starter.py`. The cabinet is a unit with its own number and revision. The motor and its cable stand outside it,
in the top design.

## 3. Build and write

```bash title="Terminal"
uv run python starter.py
```

The last two lines of the script do the work. `fr.build` freezes the design into a model and lays
out its schematics. `fr.write` writes the PDFs and the lists, and raises instead if the build
holds an `ERROR`. Add `print(fr.report(result))` to see the warnings with their fixes.

You now have an `out/` folder with the PDFs, and their lists in `out/data/`.

## 4. Open the PDF

Open `out/motor-starter-v1.1.pdf`. Its first schematic sheet is the power and control circuit you
just wrote.

<figure class="sheet" markdown="span">
  [![Motor power circuit, from page 2 of 4. Devices: -W1, -X0, -Q0, -Q1, -F1, -X1](../../assets/home-detail.png){ .detail width=257 height=637 loading=lazy }](../../assets/motor-starter.pdf#page=2){ target=_blank }
  <figcaption markdown="span">Motor power circuit, from page 2 of 4. [Full sheet](../../assets/home.png) · [Download PDF](../../assets/motor-starter.pdf)</figcaption>
</figure>

## Next

- [Find the call for a task](../index.md): every task with its one spelling.
- [Worked examples](../examples/index.md): more circuits from the demo parts.
- [Use Fransys with a coding agent](../AGENTS/index.md): the block to paste into your project.
- For a full build script end to end, read `examples/pump-station/build.py` in the public `fransys`
  repository, at the tag you pinned. It has its own parts library, two units and several documents.
