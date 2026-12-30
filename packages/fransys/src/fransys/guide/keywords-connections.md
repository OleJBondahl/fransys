# Connection calls

> Offline copy. Read the official docs for your version at https://fransys.bondahl.no/X.Y.Z/ (X.Y.Z is `fransys.__version__`), or https://fransys.bondahl.no/X.Y.Z/llms.txt. Use this copy only offline.

One table for each connection call: each keyword, its default, its effect and an example.
A call that takes only `*args` has no table; one sentence says what it takes.

Needs: the handles of a design ([d calls](keywords-design.md)).

## `fr.earth`

`fr.earth(*pins)` takes the pins to join to protective earth, one `PE` net. A terminal lands on its inner side. It writes no conductor: a device pin with none draws one earth symbol; a terminal point needs its series wire. Example: `fr.earth(x1[3], q1.PE)`.

## `fr.interlock`

States a mechanical interlock between two devices of one unit; each coil's tag names the other.

| keyword | default | effect | example |
|---|---|---|---|
| [`a`](authoring.md#interlock-two-contactors) | required | A contactor or relay: a device with one coil. | `fr.interlock(k1, k2)` |
| [`b`](authoring.md#interlock-two-contactors) | required | The other device, with one coil. | `fr.interlock(k1, k2)` |

## `fr.mate`

Plugs two connectors of two different units into each other; each pin prints its partner.

| keyword | default | effect | example |
|---|---|---|---|
| [`a`](authoring.md#plug-a-connector) | required | The connector to plug in: a one-function device, or that function. | `fr.mate(j1, j2)` |
| [`b`](authoring.md#plug-a-connector) | required | The connector `a` plugs into. | `fr.mate(j1, j2)` |

## `fr.series`

`fr.series(*elements, ...)` takes the elements to wire end to end, each one's load to the next one's line. A pin or a tuple of one device's pins starts or ends it.

| keyword | default | effect | example |
|---|---|---|---|
| [`wire`](series.md#colour-by-what-a-wire-carries) | `None` | The wire of every pole: a size, a table of rows that replaces only those rows, one `(colour, size)`, or a tuple of them in pole order; `fr.BUSBAR` joins by a link and makes no wire. `None` uses the rows' defaults; a row with no size is `WIRE_ROW_UNRESOLVED`. A series through a cable whose part has a core table needs no `wire=`, unless a parallel group stands beside the cable. | `fr.series(dc.plus, k1.aux, h1.lamp, dc.minus, wire=(BU, 0.75))`; `fr.series(x1[1:4], q1.element, wire=((BN, 1.5), (BK, 1.5), (GY, 1.5)))` |
| [`node`](series.md#wire-along-a-current-path) | `None` | The name of the net the wired pins belong to. Every series in one scope that names it adds its pins to that one net; two scopes that each name it have two nets. `None` leaves the net unnamed. | `fr.series(a, b, wire=(BU, 0.5), node="SDA")` |

## `fr.pair`

`fr.pair(a, cable, b)` joins two ends through a cable pin for pin: core `i` runs from `a`'s pin `i` to `b`'s pin `i`, with no line or load direction.

| keyword | default | effect | example |
|---|---|---|---|
| [`a`](detail.md#when-a-detail-call-is-right) | required | The first end: terminals (`x8[1:3]`; field side), a function (`b1.sig`, pins in connector order), or pins (`b1.sig[1]`), as `fr.series` reads them. | `x8[1:3]` |
| [`cable`](detail.md#when-a-detail-call-is-right) | required | The cable between the ends. | `w3` |
| [`b`](detail.md#when-a-detail-call-is-right) | required | The second end, with as many pins as `a`; a strip or a device raises. Both ends need the same number of pins, or the call raises. | `b1.sig` |

Example: `fr.pair(x8[1:3], w3, b1.sig)`.

## `fr.parallel`

`fr.parallel(*members)` takes the members to group, so a series puts each between the previous load and the next line. It connects nothing alone. A series wires it as a loop: the feed to the first member, then member to member, one location at a time, then by designation. Example: `fr.series(dc.plus, fr.parallel(h1.lamp, h2.lamp), dc.minus)`.
