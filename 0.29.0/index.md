# Fransys

Fransys turns a short Python script into the schematic, the lists and the exports of an electrical cabinet or harness. Beta until 1.0.

- Write devices, wires and cables as Python calls against a part library.
- Fransys checks the design as it builds, and an error stops the export.
- Pages are drawn for you, with IEC 60617 symbols and IEC 81346 designations.
- Parts, terminal, cable and PLC lists, KiCad and WAGO exports come from the same model.

<div class="fr-hero" markdown>
<div markdown>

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

</div>
<div markdown>

<figure class="sheet" markdown="span">
  [![Motor power circuit, from page 2 of 4. Devices: -W1, -X0, -Q0, -Q1, -F1, -X1](assets/home-detail.png){ .detail width=257 height=637 loading=lazy }](assets/motor-starter.pdf#page=2){ target=_blank }
  <figcaption markdown="span">Motor power circuit, from page 2 of 4. [Full sheet](assets/home.png) · [Download PDF](assets/motor-starter.pdf)</figcaption>
</figure>

</div>
</div>

<div class="fr-cards" markdown>

- [**Get started** From an empty folder to your first schematic PDF.](guide/get-started/index.md)
- [**Guides** Every task with its one spelling.](guide/index.md)
- [**Examples** Whole designs with their sheets and exports.](examples/index.md)
- [**Reference** Every name the public surface exports.](api/index.md)

</div>

Agents: read [llms.txt](llms.txt).

Fransys is released under the MIT licence.
