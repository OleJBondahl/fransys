# Handle methods and layout hints

> Offline copy. Read the official docs for your version at https://fransys.bondahl.no/X.Y.Z/ (X.Y.Z is `fransys.__version__`), or https://fransys.bondahl.no/X.Y.Z/llms.txt. Use this copy only offline.

This page has one table for each handle method and each `d.layout.*` hint: each named keyword, its default, its effect and an example fragment.
A call that takes only `*args` has no table, and one sentence says what it takes.

The design calls are in `keywords-design.md`, the `fr.*` functions in `keywords-output.md` and `keywords-connections.md`.
`d.layout.profile` keeps its table in `layout-numbers.md`.

## `Fn.plc`

| keyword | default | effect | example |
|---|---|---|---|
| [`signal`](plc-channels.md#how-channels-are-numbered) | `None` | Required on a device. The `fr.elecdef.Signal` of the PLC channel this function needs, such as `fr.DI`. It picks the channel kind allocated. A module's channel handle (`ai.ai_3`) already has its signal and takes none. | `k1.coil.plc(fr.DO, "pump-run")` |
| [`name`](plc-channels.md#request-a-plc-channel) | `None` | Required on a device. The channel's name. It prints in the PLC lists and on the channel's address, and is the channel's `Name` in the Wago rack XML. On a spare channel's handle it names the spare (`unused`). | `k1.coil.plc(fr.DO, "pump-run")` |
| [`routing`](plc-channels.md#the-wago-rack-xml-follows-the-cdp-reference) | `None` | The channel's CDP routing path, never parsed. `None` writes no `Routing`, `""` writes `Routing=""`, a path writes the path. | `k1.coil.plc(fr.DO, "pump-run", routing="Controller.Section.Pump_run")` |
| [`configured`](plc-channels.md#the-wago-rack-xml-follows-the-cdp-reference) | `True` | `False` on a module's channel handle leaves the channel out of the Wago rack XML; the other channels keep their `Nr`. It takes no name, routing or scale; a device refuses it. | `ai.ai_4.plc(configured=False)` |
| [`description`](plc-channels.md#request-a-plc-channel) | `None` | One line of text for the PLC list, which prints it in its own column beside the signal name. It stays in the list: the drawing does not print it, and it never reaches the Wago rack XML, where the channel `Name` stays the bare name. A blank string or one with a line break raises. | `k1.coil.plc(fr.DO, "pump-run", description="Start the main pump")` |

`fn.plc(...).scale(...)` sets a per-channel engineering range; see `Fn.scale`. On a spare analogue channel's handle, `scale` scales that channel.

## `Fn.pole`

`fn.pole(n)` takes one pole number, counted from 1 in pole order, and gives that one pole of the function as a series element: `fr.series(s1.main.pole(2), f2.element, wire=(BK, 1.5))`.

A pin, or a tuple of one device's pins, is a series element anywhere. First, its pins are the load ends: `fr.series(k1.coil.A1, a1.di_1, wire=(BK, 1.0))` leaves from A1, where `fr.series(k1.coil, a1.di_1)` leaves from A2. Last, they are the line ends. In the middle a pin is both: it takes as many pins as its neighbours have poles.

`fn.terminals` is the function's pins as a typed tuple in the connector list's order (`1, 2, 10, A1`): `a.terminals[i]` is the i-th pin from 0, and a loop over it types as `fr.Terminal`.

## `Fn.scale`

| keyword | default | effect | example |
|---|---|---|---|
| [`unit`](plc-channels.md#request-a-plc-channel) | `None` | The engineering unit of the scaled value, a member of `fr.elecdef.Unit`. Its symbol prints in the Wago rack XML only, not in the PLC list. `None` writes no `Unit`; a string raises. | `ai.scale(fr.elecdef.Unit.BAR, raw=(0, 27648), eng=("0", "10"))` |
| [`raw`](plc-channels.md#request-a-plc-channel) | required | The raw range as two integers. | `raw=(0, 27648)` |
| [`eng`](plc-channels.md#request-a-plc-channel) | required | The engineering range as two strings or Decimals. Floats are refused. | `eng=("0", "10")` |

## `TerminalStrip.run`

| keyword | default | effect | example |
|---|---|---|---|
| [`label`](strips.md#bridges) | required | The run's label. It prints on each terminal of the run. A run labelled `"PE"` takes the strip's `pe=` part. | `x1.run("24V", 4)` |
| [`count`](strips.md#bridges) | `None` | The number of terminals in the run. With none, the run is bridged and grows as it is used. | `x1.run("24V", 4)` |
| [`bridged`](strips.md#bridges) | `False` | Bridges the run's terminals with bridges: `True` bridges all, `(first, last)` bridges a range. | `x1.run("24V", 4, bridged=True)` |
| [`rail`](strips.md#power-rails) | `None` | Declares the bridged run a power rail of an IEC 60445 conductor (`fr.L1` ... `fr.PE`): its terminals draw as power symbols printing the run's name. A run of one terminal is allowed. | `x1.run("24V", 4, bridged=True, rail=fr.L_PLUS)` |
| [`interface`](units.md#the-interface) | `False` | Marks the run's terminals as the unit's boundary: `True` marks all, a tuple of terminal numbers marks those. | `x1.run("24V", 4, interface=True)` |
| [`unused`](units.md#the-interface) | `False` | Marks the run's terminals as unused: `True` marks all, a tuple marks those. | `x1.run("SPARE", 2, unused=True)` |

`TerminalStrip.label` is the strip's label as the design printed it (`"X5"`); `Run.label` is the run's own label (`"PE"`). Both are read-only. `count` is the terminals a strip or run holds (see [Strips and bridges](strips.md#bridges)).

## `Cable.core`

Use `fr.series` through the cable first: it takes the next free core. Use `core` to choose one core.

| keyword | default | effect | example |
|---|---|---|---|
| [`which`](detail.md#w1core) | required | The core, by colour or by 1-based number. | `w1.core(BN, a, b)` |
| [`a`](detail.md#w1core) | required | The first pin of the core. With no `b`, the core is a shield core, refused for now (`SCREEN_DISABLED`). | `w1.core(1, x1[1], m1.motor.U)` |
| [`b`](detail.md#w1core) | `None` | The second pin of the core. `None` is for a shield core only, which is refused for now. | `w1.core(BN, x1[1], m1.motor.U)` |

## `Cable.spare`

`Cable.spare(*cores, ...)` takes the cores to mark spare, by colour or number. With none, it marks every core not wired or marked so far, so wire first.

| keyword | default | effect | example |
|---|---|---|---|
| `at` | `None` | A pin that parks one spare core. `None` leaves it unparked. An `SH` core refuses it: use `core(which, a)`. | `w1.spare(BK, at=x1[9])` |

## `fr.layout.order`

`fr.layout.order(*groups)` takes function groups: each neighbour pair is drawn in this order. It has no named keyword. Example: `with d.group("PUMPS", "Pumps") as pumps: ...`, then `fr.layout.order(pumps, valves)`. It also takes devices and functions of one group, `fr.layout.order(s1, k1.coil)`: their circuits are drawn in this order, and a device means all its circuits. Groups and devices are never mixed in one call; a name that is no such handle raises `AuthorError`.

## `fr.layout.sheet`

`fr.layout.sheet(*groups, title=None)` takes function groups: they stand together on a run of pages no other group's circuits enter, at the place of the first in the group order. It takes no page number. A name that is not a group handle, no group, or a group in a second call raises `AuthorError`; a group that draws nothing gives the ERROR `SHEET_GROUP_DRAWS_NOTHING`. A run no page holds spills and gives the WARNING `SHEET_OVERFLOWS`: name fewer groups, draw on a larger paper, or drop the call. The warning covers a run inside one drawing set; groups drawn in two sets share no page and give no finding. It acts in the drawing of the unit that made the call. It also takes the calls of a unit below that has no drawing set of its own. A nested unit's own set takes only its own calls. A call whose set draws nothing of its groups acts nowhere. Example: `fr.layout.sheet(valves, pumps)`, with `valves` from `with d.group(...) as valves`.

| keyword | default | effect | example |
|---|---|---|---|
| [`title`](tweak-a-drawing.md#what-you-can-change) | `None` | The title of the run's pages; without it they list their groups. | `fr.layout.sheet(valves, title="Valves")` |

## `fr.layout.connector_view`

`fr.layout.connector_view(view, *connectors)` takes `fr.ConnectorView.BOX` or `fr.ConnectorView.PINS` and connector functions, or devices: a device means all its connector functions. It changes the schematic pages only; the lists do not change, and no finding about wiring does. A handle that has no connector, or two different views for one connector, raises `AuthorError`.

| keyword | default | effect | example |
|---|---|---|---|
| [`view`](tweak-a-drawing.md#what-you-can-change) | required | `fr.ConnectorView.BOX` or `fr.ConnectorView.PINS`. | `fr.layout.connector_view(fr.ConnectorView.PINS, x1)`, with `x1 = d.device("X1", "DEMO-HSG-4F")` |

## Keywords a consumer never passes

- `engine` on `Layout`: the design's engine. `d.layout` builds the layout around it, so you never pass it.
- `pe_mpn` on `TerminalStrip`: the strip's PE terminal part. Pass `pe=` to `d.terminal_strip` instead.
- `rail_group` on `TerminalStrip`: the design's rail declaration. Pass `rail=` with a conductor mark to `run` or `d.terminal_strip` instead.
