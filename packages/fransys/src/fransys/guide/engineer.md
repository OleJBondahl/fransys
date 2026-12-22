# Design a circuit the way an engineer does

> Offline copy. Read the official docs for your version at https://fransys.bondahl.no/X.Y.Z/ (X.Y.Z is `fransys.__version__`), or https://fransys.bondahl.no/X.Y.Z/llms.txt. Use this copy only offline.

An agent writes calls the API accepts; an engineer writes circuits that work when built.
This page is the engineer's method, step by step, with one worked cabinet that follows it.

Needs: a part library ([Use a part library](parts.md)) and the task table ([Find the call for a task](index.md)).

## The words

The electrical words on this page carry the meaning the Terms page gives them: connection point,
conductor, potential, current path, series, parallel, PE, cable and core. Read them at
https://fransys.bondahl.no/X.Y.Z/rules/terms/index.md, at the same version path.

## The method

Think in current, not in connections. A current leaves a supply, flows through real parts and
returns to the same supply. Every step below serves that one fact.

1. List the loads: each motor, coil, lamp, valve and heater the cabinet powers.
2. For each load, name four things: the supply that feeds it, the protection, the control that
   switches it, and the return to that same supply.
3. Choose each part by its role and its rating. A circuit breaker or a fuse protects, a contact
   switches, a coil or a lamp is a load. Its voltage, current and poles match the circuit.
4. Declare each supply where it starts: `d.ac_supply` on the incoming terminals, `d.dc_supply` on
   the 24 V terminals.
5. Distribute each potential through a bridged run of a terminal strip. Each consumer takes its
   own free point, so no connection point takes more conductors than it is built for.
6. Write one `fr.series` per current path, supply first: from a supply pole, through protection,
   control and load, to that supply's return. Members between the same two points are one
   `fr.parallel` (series.md).
7. Put each circuit in its own function block, `with d.group(tag, text):`, with every device of
   the circuit inside it. One unit per cabinet (units.md). A block chosen to shape the page hides
   a layout defect: report the page instead.
8. Where a conductor leaves the cabinet, run it through a cable. Its green-yellow core lands on PE
   (series.md, Cables).
9. Join the real PE pins with `fr.earth`, and no other pin (series.md, Earth pins).
10. Request each PLC channel on the function it drives or reads (plc-channels.md).
11. A circuit that repeats is a Python function around these calls, fed by a table (examples.md).
12. Build, read `fr.check(result)`, and fix each finding at its cause (build.md). Then read the
    design against `selfcheck.md`.

## A worked cabinet

The cabinet powers three loads: lamp H1, the coil of relay K1, and lamp H2.

- Supply: 230 V AC enters on X0. Breaker Q1 protects the power supply G1, which makes 24 V DC.
  Breaker F1 protects every 24 V circuit.
- Distribution: X1 is a bridged 24 V run and X2 a bridged 0 V run. Each consumer takes its own
  free point of each.
- Control: push button S1 switches H1. Push button S2 switches the coil of K1, and the make
  contact of K1 switches H2.
- Return: each 24 V current path ends on X2, which returns to G1. The 230 V path returns on N.
- PE: G1 has a PE pin, so one green-yellow conductor joins it to the PE terminal of X0.

```python title="design.py"
import fransys as fr
from fransys.colours import BK, BU, GNYE

d = fr.design("demo_parts")
with d.group("PWR", "24 V supply"):
    x0 = d.terminal_strip("X0", "DEMO-TB-2.5", pe="DEMO-TB-PE-2.5")
    ac = d.ac_supply("230V", "230", x0[1], n=x0[2])
    pe = x0.run("PE", 1)
    q1 = d.device("Q1", "DEMO-MCB-C6")
    g1 = d.device("G1", "DEMO-PSU-24-PE")
    fr.series(ac.L1, q1.element, g1.input, ac.N, wire=(BK, 1.5))
    fr.series(g1.input.PE, pe[1], wire=(GNYE, 1.5))
    fr.earth(g1.input.PE, pe[1])
    f1 = d.device("F1", "DEMO-MCB-C6")
    plus = d.terminal_strip("X1", "DEMO-TB-2.5").run("24V", bridged=True)
    minus = d.terminal_strip("X2", "DEMO-TB-2.5").run("0V", bridged=True)
    fr.series(getattr(g1.output, "+"), f1.element, plus, wire=(BU, 0.75))
    fr.series(minus, getattr(g1.output, "-"), wire=(BU, 0.75))
    d.dc_supply("24VDC", plus=plus[1], minus=minus[1], voltage=24)
with d.group("H1", "Lamp test"):
    s1 = d.device("S1", "DEMO-PB-NO")
    h1 = d.device("H1", "DEMO-LAMP-24")
    fr.series(plus, s1.sw, h1.lamp, minus, wire=(BU, 0.75))
with d.group("H2", "Run lamp"):
    s2 = d.device("S2", "DEMO-PB-NO")
    k1 = d.device("K1", "DEMO-RLY-2CO-24")
    h2 = d.device("H2", "DEMO-LAMP-24")
    fr.series(plus, s2.sw, k1.coil, minus, wire=(BU, 0.75))
    fr.series(plus, k1.co_1.make, h2.lamp, minus, wire=(BU, 0.75))

result = fr.build(d)
warnings = [f.code for f in fr.check(result) if f.severity is not fr.Severity.INFO]
assert warnings == [], warnings
```

Each `fr.series` above is one current path: it starts on a supply pole or on the bridged 24 V
run, and it ends on that supply's return. No pin takes two conductors, and no device is wired
to itself.

## Related

- [Check a design](selfcheck.md): the list to read this design against.
- [Worked examples](examples.md): whole circuits, the easy way and the efficient way.
- [Wiring a design](series.md): series, branches, cables and earth pins.
- [Authoring a design](authoring.md): places, devices, strips, bridges and supplies.
