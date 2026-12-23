# Supplies

> Offline copy. Read the official docs for your version at https://fransys.bondahl.no/X.Y.Z/ (X.Y.Z is `fransys.__version__`), or https://fransys.bondahl.no/X.Y.Z/llms.txt. Use this copy only offline.

This page teaches how to declare the supply every load is fed from: `d.dc_supply` and `d.ac_supply`. A supply is the source of a design's current paths, and each path goes back to it.

Needs: a design and a part library ([Authoring a design](authoring.md)).

## The circuit in words

A load works when current flows from a supply pole through it and back to the supply's other pole. The supply names those poles. `fr.series` then starts on one pole and ends on the return, and it takes the wire row of each conductor from the pole it left.

## Declare a DC or AC supply

`d.dc_supply(name, source)` declares a DC supply from the L+ and L- pins of a device; its rails are
`dc.plus` and `dc.minus`, and a series starts or ends on them. With no source device, such as a 24 V
feed on terminals, give the pins and `voltage=`: `d.dc_supply("24VDC", plus=X1[1], minus=X1[2], voltage=24)`.
A source whose part states a nominal voltage takes no `voltage=`. `mid=` adds a middle conductor, as
on a plus and minus 15 V supply.

Without `mid`, `minus` is 0 V and `plus` carries the voltage. With `mid`, `mid` is 0 V, `plus` is
plus the voltage and `minus` is minus the voltage. `names=(plus, minus, mid)` renames the potentials; `ac_supply` takes one name per phase pin, then one for `n`.

Two 0 V rails are two supplies.

State `rail=fr.L_MINUS` where the minus is a negative conductor, not a zero-volt reference, as on a
battery string. Its pins then draw the supply symbol, not the ground symbol, with the rail's name.
The name is `L-` unless `names=` gives one. A ground symbol is nameless only where the design has one 0 V potential;
with two or more each prints its name.

A nested unit's declaration of a supply name its container also declares is not a source.

`d.ac_supply(name, voltage, *phases, n=None, names=None)` declares an AC supply on one or three phase pins in
phase order. Its rails are `ac.L1`, plus `ac.L2` and `ac.L3` for three phases. On three phases `voltage` is each phase's RMS to the star point: 230 for a 400 V supply. A pin's side and order
on a rail come from the supply you declare. A rail draws its power symbol only when declared. A fused
branch or a second source of one voltage is not a supply: make it a strip with a `description`, or
wire it point to point. `ac_supply` on a fuse's pins raises "a fused branch is not a supply".
A branch from the common feed is a second series; one looped at the line screws starts at its line pins (`index.md`).

```python title="design.py"
import fransys as fr

d = fr.design("demo_parts")
x0 = d.terminal_strip("X0", "DEMO-TB-2.5", 2)
x1 = d.terminal_strip("X1", "DEMO-TB-2.5", 3)
mains = d.ac_supply("230V", 230, x0[1], n=x0[2])
dc = d.dc_supply("24VDC", plus=x1[1], minus=x1[2], voltage=24)
```

## The wrong way an agent writes it

A fuse or a breaker feeds a branch. It does not source one. An agent that sees a pin with a voltage on it declares it as the supply:

```text title="wrong: a breaker pin as the supply"
q0 = d.device("Q0", "DEMO-MCB-3P")
d.ac_supply("230V", 230, q0.element[1])
```

The call raises: `a fused branch is not a supply`. Declare the supply on the source, here the terminals that feed `Q0`, and start the branch as a second series from the common feed.

A load wired to a supply pole with nothing wired to the return builds and draws the load open at its return. End every series on the supply's other pole: `fr.series(dc.plus, h1.lamp, dc.minus, wire=(BU, 0.75))`.

## Related

- [Authoring a design](authoring.md): places, devices and strips.
- [Strips and bridges](strips.md): one terminal for each consumer of a supply.
- [Wiring a design](series.md): the series that starts on a supply pole.
