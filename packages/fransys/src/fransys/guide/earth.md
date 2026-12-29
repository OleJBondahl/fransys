# Earth

> Offline copy. Read the official docs for your version at https://fransys.bondahl.no/X.Y.Z/ (X.Y.Z is `fransys.__version__`), or https://fransys.bondahl.no/X.Y.Z/llms.txt. Use this copy only offline.

This page teaches how to join pins to protective earth with `fr.earth`, how a PE terminal and a cable's GNYE core land, and what draws the earth symbol. PE is the protective earth conductor.

Needs: a design with devices and a terminal strip ([Strips and bridges](strips.md)).

## The circuit in words

Protective earth joins the exposed metal of a device to earth, so that a fault current has a path. A motor's PE pin lands on the strip's PE terminal, and a cable to the motor carries the earth on its green-yellow (GNYE) core. Nothing else uses a PE pin, and PE is never a signal or a return.

`fr.earth(*pins)` declares the `PE` net; a wire to the PE terminal builds it. A unit has one `PE` net: each further `fr.earth` call in it adds its pins to that net.
Call fr.earth before draft(); a later call raises.
A device pin joined by `fr.earth` that ends no conductor draws the PE symbol. A device pin that no drawn conductor reaches and `fr.earth` does not list draws no symbol. A PE terminal draws as a terminal with its wires and no symbol, unless its strip is flagged (`rail=fr.PE`) or `fr.earth` joins it with no wire reaching it. Such a terminal or pin draws its earth symbol. A unit holding only such terminals gets its page. A wire to a PE terminal adds its list row. A series through a cable lands its GNYE core on the load's PE port and the strip's next free PE terminal, else open and earthed. With no PE end and more poles than non-earth cores, the series raises an error.
It names the cable and both counts; pick a cable with that many non-earth cores. A load with no PE port leaves the far end open, the near end on the strip's PE terminal. With no PE port on either side, the GNYE core is spare. Connect PE with `fr.earth`; the mechanical drawing or the electrician decides where the wire runs physically. A single wire to a PE terminal is `fr.series(pin, pe[1], wire=...)`: see `detail.md`.

```python title="design.py"
import fransys as fr
from fransys.colours import GNYE

d = fr.design("demo_parts")
x1 = d.terminal_strip("X1", "DEMO-TB-2.5", pe="DEMO-TB-PE-2.5")
pe = x1.run("PE", 2, bridged=True)
m1 = d.device("M1", "DEMO-MOTOR-4KW")
w1 = d.cable("W1", "DEMO-CBL-4G1.5", length_m=3)
w1.core(GNYE, m1.motor.PE, pe[1])
fr.earth(m1.motor.PE, pe[1])
```

## The wrong way an agent writes it

An agent writes the earth after the build has read the draft, or a PE run on a strip made with no PE part. Both raise.

```text title="wrong: fr.earth after the build"
fr.build(d)
fr.earth(m1.motor.PE, pe[1])
```

The call raises: `fr.earth came after the draft was read (fr.build or d.draft()): make every fr.earth call first`. A run labelled `"PE"` on a strip with no `pe=` part raises too: `X1 has no PE terminal part: terminal_strip(..., pe=P.X)`.

A cable with no GNYE core between a breaker and a motor with a PE pin raises: `W1 has no GNYE core for the PE end of the last element`. Pick a cable with a GNYE core, or connect PE with `fr.earth`.

## Related

- [Strips and bridges](strips.md): the PE strip and its bridged run.
- [Wiring a design](series.md): a series through a cable lands its GNYE core.
- [Use the detail calls](detail.md): a single wire to a PE terminal.
