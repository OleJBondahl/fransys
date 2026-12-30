# `d` calls

This page has one table for each `d.*` call: each keyword, its default, its effect and an example.
A call that takes only `*args` has no table; one sentence says what it takes.

`location=` is the same on every call that takes it, and takes the `fr.Location` that `d.location` returns: see its table in `authoring.md`.
The `fr.*` functions are in `keywords-output.md`, the handle methods and layout hints in `keywords-handles.md`.

## `d.device`

| keyword | default | effect | example |
|---|---|---|---|
| `designation` | required | The printed tag, with no lowercase letter. `None` numbers the device from its class code and needs `name=`. | `d.device("Q1", P.Q)` |
| [`part`](../parts/index.md#the-typed-parts-module) | required | A part class or an MPN string. `None` makes an `external=True` box of `terminals=`, with no BOM line. | `d.device("Q1", "DEMO-MCB-3P")` |
| [`terminals`](../authoring/index.md#name-a-place-and-a-group-block) | `None` | Names the terminals of a part-less box (`part=None`); each is an attribute (`ext.U`), and a number is `ext[1]`; `ext["U"]` is refused. | `d.device("A1", None, terminals=("1", "2"), external=True)` |
| [`location`](../authoring/index.md#name-a-place-and-a-group-block) | `...` | Where the device stands. | `d.device("Q1", P.Q, location=hold)` |
| [`parent`](../part-file-fields/index.md#an-accessory-in-its-holder) | `None` | The device, strip or cable that holds this one; an accessory prints its holder's designation. | `d.device("J1", P.HSG, parent=k1)` |
| `name` | `None` | The key a released number holds to. Needed when `designation=None`. | `d.device(None, P.Q, name="main-breaker")` |
| [`interface`](../units/index.md#the-interface) | `False` | Marks functions as the unit's boundary: `True` all, a tuple those. | `d.device("X1", P.CONN, interface=True)` |
| [`unused`](../units/index.md#the-interface) | `False` | Marks functions as unused, so no unused-pin finding is raised: `True` all, a tuple those. | `d.device("X1", P.CONN, unused=("x2",))` |
| `mounted_on` | `None` | Mounts the device on a carrier, as a contactor on a protective switch; the carrier's load pins join this device's line pins pole by pole. | `d.device("K1", P.CTR, mounted_on=q1)` |
| `description` | `''` | Designation-list text in place of the part's description. It also prints in a box head, under the designation, wrapped to the box: keep it a short descriptive name such as `Contactors` or `Current Sensor`. The part's catalogue description never prints in a box head. With `[export] device_caption` it prints under every symbol's designation. | `d.device("Q1", P.Q, description="Pump breaker")` |
| `position` | `None` | The physical order within the parent, such as a PLC module's slot. | `d.device("A2", P.DI8, parent=rack, position=2)` |
| `installed` | `True` | `False` keeps the device in drawings but drops it from the BOM. | `d.device("Q9", P.Q, installed=False)` |
| [`external`](../authoring/index.md#name-a-place-and-a-group-block) | `False` | `True` marks the device as supplied by others: no BOM line, and drawings draw it like any other. | `d.device("M1", P.MOTOR, external=True)` |
| [`contacts`](../parts/index.md#add-crimp-contacts) | `None` | Fits a contact part in every pin of a housing, or a pin-to-part mapping for mixed contacts. | `d.device("P1", P.HSG, parent=w1, contacts="DEMO-CRIMP-M")` |

## `d.terminal_strip`

| keyword | default | effect | example |
|---|---|---|---|
| `designation` | required | The printed tag. | `d.terminal_strip("X1", P.TB, 10)` |
| `part` | required | The terminal part. `None` makes part-less terminals with only `.outer`; needs `external=True`. | `d.terminal_strip("X9", None, external=True)` |
| [`count`](../strips/index.md#strips-and-terminals) | `None` | The number of terminals. `X1[3]` makes terminal 3 on first use. | `d.terminal_strip("X1", P.TB, count=10)` |
| `name` | `None` | The identity a released number holds to, when it must differ from the tag. | `d.terminal_strip("X1", P.TB, name="field")` |
| `description` | `''` | Designation-list text in place of the part's. | `d.terminal_strip("X1", P.TB, description="Field strip")` |
| [`location`](../authoring/index.md#name-a-place-and-a-group-block) | `...` | Where the strip stands. | `d.terminal_strip("X1", P.TB, location=hold)` |
| [`pe`](../strips/index.md#strips-and-terminals) | `None` | The part of the strip's protective-earth terminals. A run labelled `"PE"` takes it and raises without one. | `d.terminal_strip("X1", P.TB, pe="DEMO-TB-PE-2.5")` |
| [`interface`](../strips/index.md#strips-and-terminals) | `False` | Marks terminals as the unit's boundary: `True` all, a tuple those. | `d.terminal_strip("X1", P.TB, 4, interface=(1, 2))` |
| [`unused`](../strips/index.md#strips-and-terminals) | `False` | Marks terminals as unused: `True` all, a tuple those. | `d.terminal_strip("X1", P.TB, 4, unused=(3, 4))` |
| [`bridged`](../strips/index.md#bridges) | `False` | Bridges plain terminals: `True` bridges all, `(first, last)` a range, a tuple of ranges several. | `d.terminal_strip("X4", P.TB, 6, bridged=(2, 6))` |
| [`rail`](../strips/index.md#power-rails) | `None` | Declares the strip's one bridged group a power rail of a conductor mark; it prints the mark's marking. Several ranges raise; two unjoined rails of one printed name in a cabinet are `RAIL_IDENTITY_SHARED`. | `d.terminal_strip("X1", P.TB, 4, bridged=True, rail=fr.M)` |
| [`external`](../authoring/index.md#name-a-place-and-a-group-block) | `False` | `True` flags the strip and its terminals as by others. | `d.terminal_strip("X9", P.TB, 4, external=True)` |

## `d.cable`

| keyword | default | effect | example |
|---|---|---|---|
| `designation` | required | The printed tag. | `d.cable("W1", P.CBL)` |
| `part` | required | The cable part, which gives the cores. | `d.cable("W1", "DEMO-CBL-4G1.5")` |
| `length_m` | `None` | The length in metres, stored as whole millimetres, printed in the cable list. | `d.cable("W1", P.CBL, length_m=5)` |
| [`location`](../authoring/index.md#name-a-place-and-a-group-block) | `...` | Where the cable stands. | `d.cable("W1", P.CBL, location=hold)` |
| [`parent`](../cables/index.md#the-circuit-in-words) | `None` | The harness that holds the cable. | `d.cable("W5", P.CBL, parent=h1)` |
| `name` | `None` | The identity a released number holds to, when it must differ from the tag. | `d.cable("W1", P.CBL, name="motor-cable")` |
| `external` | `False` | `True` flags the cable as supplied by others; its cores carry no flag. | `d.cable("W1", P.CBL, external=True)` |

## `d.add`

| keyword | default | effect | example |
|---|---|---|---|
| `definition` | required | The unit made by `fr.unit`. The call returns the unit function's result. | `u1 = d.add(board, "U1")` |
| `designation` | required | The instance's printed tag, with no lowercase letter. | `d.add(board, "U1")` |
| [`location`](../authoring/index.md#name-a-place-and-a-group-block) | `...` | Where the instance stands. | `d.add(board, "U1", location=hold)` |
| `name` | `None` | The identity a released number holds to, when it must differ from the tag. | `d.add(board, "U1", name="module1")` |
| [`from_release`](../documents/index.md#which-document-prints-a-set) | `False` | Says the unit's own release prints its interior: the system document shows its boundary only and the build gives no `UNPRINTED_SET`. | `d.add(board, "U1", from_release=True)` |

## `d.unused`

`d.unused(*points)` takes typed boundary points of nested units, as `d.add` returned them (`pc.x3[3]`, a strip, a device or a function), or a port (`m1.minus`).
It declares them left open on purpose by this design. It has no keywords. A wired point, a point that is no boundary and a point
listed twice are refused; see `units.md`, which holds the worked example.

## `d.ac_supply`

`d.ac_supply(name, voltage, *phases, ...)` takes the phase pins in phase order as `phases`: one or three.

| keyword | default | effect | example |
|---|---|---|---|
| `name` | required | The supply's name. Its rails are `ac.L1` and so on. | `d.ac_supply("230V", 230, x0[1], n=x0[2])` |
| [`voltage`](../supplies/index.md#declare-a-dc-or-ac-supply) | required | Each phase's RMS voltage to the star point. | `d.ac_supply("400V", 400, q1.main.L1, q1.main.L2, q1.main.L3)` |
| [`n`](../supplies/index.md#declare-a-dc-or-ac-supply) | `None` | The neutral pin. A series joins N only where an element has a pole. | `n=q1.main.N` |
| [`names`](../supplies/index.md#declare-a-dc-or-ac-supply) | `None` | Renames the potentials: one name per phase pin, then one for `n`. The rails keep their names. | `names=("A", "B", "C")` |

## `d.dc_supply`

| keyword | default | effect | example |
|---|---|---|---|
| `name` | required | The supply's name. Its rails are `dc.plus` and `dc.minus`. | `d.dc_supply("24VDC", psu.output)` |
| [`source`](../supplies/index.md#declare-a-dc-or-ac-supply) | `None` | A device or function whose L+ and L- pins and voltage are the supply. Without it, `plus`, `minus` and `voltage` are required. | `d.dc_supply("24VDC", g1.output)` |
| [`plus`](../supplies/index.md#declare-a-dc-or-ac-supply) | `None` | The plus pin, with no `source`. | `plus=x1[1]` |
| [`minus`](../supplies/index.md#declare-a-dc-or-ac-supply) | `None` | The minus pin, with no `source`. | `minus=x1[2]` |
| [`mid`](../supplies/index.md#declare-a-dc-or-ac-supply) | `None` | A middle conductor at 0 V; plus and minus are then plus and minus the voltage. | `mid=x1[3]` |
| [`voltage`](../supplies/index.md#declare-a-dc-or-ac-supply) | `None` | The voltage, required when no `source` or its part states none. | `voltage=24` |
| [`names`](../supplies/index.md#declare-a-dc-or-ac-supply) | `None` | Renames the potentials, in the order plus, minus, mid. | `names=("P24", "M24")` |
| [`rail`](../supplies/index.md#declare-a-dc-or-ac-supply) | `None` | `fr.L_MINUS`: the minus is L-; it draws the supply bar with its name (`L-` unless `names=`). | `rail=fr.L_MINUS` |

## `d.group`

| keyword | default | effect | example |
|---|---|---|---|
| [`name`](../authoring/index.md#name-a-place-and-a-group-block) | required | The group block's name, printed `=name`: a plain label or a code like `C1`, never a sign, `-`, `.` or `C01`. Devices made inside the `with` block belong to it, which sets their designation. | `with d.group("RUN", "Pump run"):` |
| [`text`](../authoring/index.md#name-a-place-and-a-group-block) | required | The block's description, printed on the pages that draw it. | `with d.group("RUN", "Pump run"):` |

A group block that holds only a connection draws nothing of its own. Put the devices of that circuit in the block, and the circuit draws there.

## `d.location`

| keyword | default | effect | example |
|---|---|---|---|
| [`name`](../authoring/index.md#name-a-place-and-a-group-block) | required | The place's tag, printed `+name`: a plain label or a code like `C1`, never a sign, `-`, `.` or `C01`. | `d.location("HOLD", "Engine hold")` |
| [`text`](../authoring/index.md#name-a-place-and-a-group-block) | required | The place's description. | `d.location("HOLD", "Engine hold")` |
| [`within`](../authoring/index.md#a-place-inside-a-place) | `None` | The outer place, which must exist; the place prints `+outer+name`. `None` puts it at the root. | `d.location("BATT", "Batteries", within="HOLD")` |

## `d.harness`

A harness is drawn and listed by the document of the unit it stands in; a harness of the design itself by the `SYSTEM` document.

| keyword | default | effect | example |
|---|---|---|---|
| [`designation`](../authoring/index.md#add-a-harness) | `None` | The part-less harness's tag. `None` numbers it and needs `name=`. | `d.harness("H1")` |
| `name` | `None` | The key a released number holds to. | `d.harness(None, name="main-loom")` |
| [`location`](../authoring/index.md#name-a-place-and-a-group-block) | `...` | Where the harness stands. `None` gives it no place. | `d.harness("H1", location=None)` |
| `external` | `False` | `True` flags the harness as by others. | `d.harness("H1", external=True)` |

## `d.rack`

| keyword | default | effect | example |
|---|---|---|---|
| `designation` | required | The part-less PLC rack's tag. Modules go under it with `parent=`. | `d.rack("U1")` |
| `name` | `None` | The key a released number holds to. | `d.rack("U1", name="plc")` |
| [`location`](../authoring/index.md#name-a-place-and-a-group-block) | `...` | Where the rack stands. `None` gives it no place. | `d.rack("U1", location=hold)` |
| `external` | `False` | `True` flags the rack as by others. | `d.rack("U1", external=True)` |

## Connection calls

The `fr.*` calls that connect things are in [keywords-connections.md](../keywords-connections/index.md).

## `d.project`

| keyword | default | effect | example |
|---|---|---|---|
| [`title`](../authoring/index.md#title-block-revision) | required | The project title, printed in every title block. | `d.project(title="Pump", ...)` |
| [`number`](../authoring/index.md#title-block-revision) | required | The drawing number, printed in the title block. | `number="DC-1"` |
| [`customer`](../authoring/index.md#title-block-revision) | required | The customer, printed in the title block. | `customer="Demo Ltd"` |
| `revision` | required | The current revision, an integer from 1; its date is the matching `d.revision` entry's. | `revision=2` |
| [`author`](../documents/index.md#name-pages-cover-and-notes-text) | required | The author, printed in the Author cell. | `author="AB"` |
| [`notice`](../documents/index.md#name-pages-cover-and-notes-text) | `None` | Not accepted: passing it raises `AuthorError`. Use `fr.document(notice=)`. | `fr.document(preset, None, cover=c, notice="...")` |
| `version` | `1` | The project's release version, which `d.revision` entries take by default. Set it before any `d.revision`. | `version=2` |

## `d.revision`

| keyword | default | effect | example |
|---|---|---|---|
| [`revision`](../units/index.md#recording-revisions) | required | The revision number of this history entry. | `d.revision(1, date="2026-01-01", text="first", created="AB")` |
| [`date`](../units/index.md#recording-revisions) | required | The entry's date, shown in the title block for the current revision. | `date="2026-01-01"` |
| [`text`](../units/index.md#recording-revisions) | required | What the revision changed. | `text="first issue"` |
| [`created`](../units/index.md#recording-revisions) | required | Who made the revision. | `created="AB"` |
| `checked` | `''` | Who checked it. | `checked="CD"` |
| `approved` | `''` | Who approved it. | `approved="EF"` |
| [`version`](../units/index.md#recording-revisions) | `None` | The entry's version. `None` takes the project's version, or 1 before `d.project`. | `version=2` |

## `d.draft`

`d.draft()` takes nothing. It returns the records written so far, without freezing or merging the library: `fr.build` does both.


