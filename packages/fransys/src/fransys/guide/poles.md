# Poles

> Offline copy. Read the official docs for your version at https://fransys.bondahl.no/X.Y.Z/ (X.Y.Z is `fransys.__version__`), or https://fransys.bondahl.no/X.Y.Z/llms.txt. Use this copy only offline.

This page teaches how pole counts decide what a series wires: the width of a series, how its poles pair and how to take one pole of a multi-pole function. A pole is one conductor path through a function.

Needs: devices and a supply ([Authoring a design](authoring.md), [Supplies](supplies.md)).

The word pole carries the meaning the Terms page gives it: https://fransys.bondahl.no/X.Y.Z/rules/terms/index.md, at your version.

## The circuit in words

A three-phase motor takes three conductors, one on each of L1, L2 and L3. A lamp takes one, and a coil takes its two ends. A breaker, a contactor and the motor each have as many poles as conductors that pass through them. A series wires each pole to the pole of the next element. When the counts differ, it raises and names both.

A function of several poles stands in a series whole: `fr.series(ac, q1.element, k1.main, m1, wire=(BK, 2.5))` wires all three phases with one call.

```python title="design.py"
import fransys as fr
from fransys.colours import BK

d = fr.design("demo_parts")
x0 = d.terminal_strip("X0", "DEMO-TB-2.5-TWIN")
ac = d.ac_supply("400V", 230, x0[1], x0[2], x0[3], n=x0[4])
q1 = d.device("Q1", "DEMO-MCB-3P")
k1 = d.device("K1", "DEMO-CTR-3P-24")
m1 = d.device("M1", "DEMO-MOTOR-4KW")
fr.series(ac, q1.element, k1.main, m1, wire=(BK, 2.5))
```

## Take one pole

Contacts of one coil that join pole k of one multi-pole device draw as one multi-pole symbol by
themselves, and each contact keeps its place in the coil's table. Wire each pole with its own
series, one per pole k: `fr.series(qa.element.pole(k), co.make, m1.motor.pole(k), wire=2.5)`.
`Fn.pole(n)` counts from 1 in pole order; the call is in [Handle methods and layout hints](keywords-handles.md).

## What sets the width of a series

The first element that sets a width decides it. When none does, the call raises and names those elements.

| element | width |
|---|---|
| a function with a line side | its pole count |
| a supply | its phases, with N when it carries it; a DC supply gives its rails |
| a single rail, such as `dc.plus` | 1 |
| a pin tuple, a terminal slice or a tuple of terminals | its count |
| a tuple of functions and pins | its length |
| two lone pins, or pins and whole strips alone | 1 |
| a whole device | none |
| a function with no line side | none: it raises its own pole-pair refusal |

With N, the first element after the supply that sets a width decides: the phases, or the phases and N. Any other count raises.

## How a series pairs

A series wires each element's load poles to the next element's line poles. The rule:

- Poles pair by conductor mark (`L1`, `L2`, `L3`, `N`) when every end has one, else in order.
- A function is an element when its part names its line side (`side = "line"`, `parts.md`).
- A strip or a cable takes the next free terminal or core, on the side the path enters.
- A path from a supply with `n=` joins N only where an element has a pole for it. A path of three poles
  from a three-phase supply leaves N unwired.
- Connectors pair their pins in pin order when they are a series' two ends.
- A tuple of one device's pins, `(s1.x1[1], s1.x1[4])`, is an element, first or last only; the written order is the pole order. `Fn.terminals` lists them. A one-pole function and a pin make a two-wide end the same way: `(f1.element, n1.N)`. A terminal slice has `.outer` and `.inner` as one terminal has: `x1[1:4].outer`.

A refusal starts with one of these texts. Each has one fix.

| refusal starts | fix |
|---|---|
| `<fn> has no line/load pole pair` | a bare function end never pairs its pins by position: pass `<fn>.terminals` (or a slice), or name the pins one by one in `fr.series` |
| `<element> has pins with no conductor mark` | the element is partly marked, so its poles pair neither by mark nor by position: name the pins, wire the poles one by one with `fr.series(pin, pin, wire=...)` |
| `<device> has no function of N poles` | pass the function, such as `K1.main`, not the device |
| `<device>: a and b both have poles, say which` | pass the function you mean |
| `N poles into M: name the pins` | pass elements with equal pole counts |
| `conductors L1, L2 into L1, L3: name the pins` | pass elements whose conductor marks agree |
| `<element> has N poles; a path from S takes` | pass the supply's phases, or the phases and N |
| `row <row> value <n> is a bare number, a size` | give the colour and the size as a tuple, such as `("BK", 1.5)` |
| `<a> leaves with N poles but <b> takes M` | `<a>` has one pin: give `<b>` one pin for this connector, or use a part that models its contacts; `<b>` has one pin: use a function of N poles there, or, only for a pinout the plan fixes, wire the poles one by one with `fr.series(pin, pin, wire=...)`; both have several: name as many pins as the neighbours have poles, or, only for a pinout the plan fixes, wire them with `fr.series(pin, pin, wire=...)` |
| `a changeover is two throws` | pass `K1.co_1.make` or `K1.co_1.brk` |
| `a cable sits between two elements that are not cables` | put a plain element on each side of the cable |
| `<run a> and <run b> both take poles`, `<run> takes poles` | a bridged run in a series, alone or in a parallel, shorts its poles: give each pole its own sized run and take `(x1.run("L1", n, bridged=True)[1], ...)` as a tuple, one terminal per pole |

## The wrong way an agent writes it

An agent that sees `fr.series` as a call over any two things passes a three-pole breaker straight to a lamp:

```text title="wrong: three poles into a one-pole lamp"
fr.series(q1.element, h1.lamp, wire=(BK, 1.5))
```

The call raises: `Q1.element leaves with 3 poles (L1, L2, L3) but H1.lamp takes 1 pole (1)`. Take one pole of the breaker, `q1.element.pole(1)`, or feed the lamp from a single rail.

`fr.poles` is gone, and an agent that remembers it gets `'fr' has no attribute 'poles'`. Wire each pole with `Fn.pole(n)`, and a pole past the last raises and names the range: `K1.main has 3 poles; pole(4) is past the last`.

## Related

- [Wiring a design](series.md): the series that these counts decide.
- [Handle methods and layout hints](keywords-handles.md): `Fn.pole(n)` and the other handle keywords.
- [Supplies](supplies.md): the phases and poles of a supply.
