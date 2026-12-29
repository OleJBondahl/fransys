# Build and library load

> Offline copy. Read the official docs for your version at https://fransys.bondahl.no/X.Y.Z/ (X.Y.Z is `fransys.__version__`), or https://fransys.bondahl.no/X.Y.Z/llms.txt. Use this copy only offline.

Codes the build, `release` and the library load emit when no model check names them. Who acts is explained in [`findings.md`](findings.md).

## Stage `build`

| Code | Severity | Stage | Who acts | Meaning | Fix |
| --- | --- | --- | --- | --- | --- |
| DESIGNATION_DUPLICATE | ERROR | build | consumer | Two items or unit instances under one parent print one designation: a tag equal to a sibling's text, or a retired or moved released one. | Give each item or unit instance under one parent its own tag, one no released revision reserved. Write: d.device("X2", "DEMO-CONN-2P") |
| HARNESS_END_AMBIGUOUS | ERROR | build | consumer | Two or more ends of one cable print the same text in its drawing. | Give each cable end its own text with distinct locations or distinct tags. Write: a2 = d.location("A2", "Field"), then d.device("X2", "DEMO-CONN-2P", location=a2) |
| ORDER_HINT_CYCLE | ERROR | build | consumer | Authored `fr.layout.order` hints contradict each other in a cycle (a before b, b before a), so no page order can honour them. | Drop one hint of the cycle the message names. Write: fr.layout.order(a, b) for one direction only |
| PLC_CHANNEL_CONTESTED | ERROR | build | consumer | Two or more PLC requests of the channel's signal are wired to the same channel. The finding names the channel's pins and every request; none of them binds, and none goes to the free queue. | Keep one PLC request per channel and wire each other request to a channel of its own. Write: fr.series(k1.coil.A1, a1.di_1) |
| PLC_REQUEST_AMBIGUOUS | ERROR | build | consumer | A PLC request is wired so that several free channels of its signal tie: its net reaches them all, or all by a direct conductor. It gets no binding. | Wire the request straight to one channel of its signal, or free the other channels. Write: fr.series(k1.coil.A1, a1.di_1) |
| PLC_REQUEST_UNSERVABLE | ERROR | build | consumer | No free PLC channel of the requested signal type on the request's unit chain (its unit declares none, or every one is taken). | Add a PLC module with a free channel of the requested signal type to the unit or a parent unit, or move another request off one. Write: d.device("A1", "DEMO-PLC-DI-16") |
| PRODUCT_DESIGNATION_DUPLICATE | ERROR | build | consumer | Two items print the same product designation (location plus own label): both at one location or, unplaced, both unnumbered alike in one unit instance. | Give each item a distinct location or label: place one elsewhere, or tag it. Write: a2 = d.location("A2", "Field"), then d.device("X2", "DEMO-CONN-2P", location=a2) |
| REFERENCE_DESIGNATION_DUPLICATE | ERROR | build | consumer | Two items in the function or location aspect print the same full reference designation (e.g. two unit instances at one location). | Place the two items at different locations so their designations differ. Write: a2 = d.location("A2", "Field"), then d.device("X2", "DEMO-CONN-2P", location=a2) |
| TERMINAL_DESIGNATION_DUPLICATE | ERROR | build | consumer | Two or more ports of one item print the same designation text, so a drawing or list cannot tell them apart. | Give each port of one item its own printed pin marking in the part file. Write: marking = "A2" |
| WIRE_ROW_UNRESOLVED | ERROR | build | consumer | A series or detail wire was written without a row, and at build end its net carries no rail of its unit, states no `source_row` and holds no PLC channel signal, or carries rails of two rows. The message names the net and the wire's two pins. | Give the wire a (colour, size), or a size with a row table; a rail never crosses a unit boundary. Write: fr.series(a, b, wire=(fr.colours.BU, 0.75)) |

## Stage `library load`

| Code | Severity | Stage | Who acts | Meaning | Fix |
| --- | --- | --- | --- | --- | --- |
| FILE_UNREADABLE | ERROR | library load | consumer | A part-file could not be read (missing file, permission error, or bad encoding). | No call clears this: fix the path, the file permissions or the UTF-8 encoding, then load again. |
| FLOAT_FORBIDDEN | ERROR | library load | consumer | A part-file has a bare TOML float, which the contract forbids (quote values as strings). | A number is a quoted string in a part file, never a bare TOML float. Write: capacity = "7.2 Ah" |
| MULTILINE_STRING | ERROR | library load | consumer | A part-file string contains a line break, which the contract forbids. | A string stays on one line; a line break is written as TOML's escaped `\n`. Write: description = "one line" |
| PART_LIBRARY_VERSION_CONFLICT | ERROR | library load | consumer | Two `PartLibrary` records share a name but declare different versions. | Load one version of each named part library. Write: fr.design("demo-parts") |
| TOML_INVALID | ERROR | library load | consumer | A part-file is not valid TOML. | The file is valid TOML: fix the syntax error the message names. Write: name = "value" |

## Stage `release`

| Code | Severity | Stage | Who acts | Meaning | Fix |
| --- | --- | --- | --- | --- | --- |
| DESIGNATION_MOVED | ERROR | release | consumer | An item or unit instance pinned in the previous release now prints a different designation, written or numbered. | No call clears this: restore the released tag on <subject>; only a new version may change it. |

## Stage `build, release`

| Code | Severity | Stage | Who acts | Meaning | Fix |
| --- | --- | --- | --- | --- | --- |
| DESIGNATION_NEW_IN_REVISION | INFO | build, release | note | A new untagged item or unit instance took the next free number in a later revision. | Nothing is wrong; tag it if its number must stay fixed. |
| DESIGNATION_OLD_NAME_TAKEN | WARNING | build, release | consumer | A new designation prints exactly what an earlier release held as one name that is no legal label today. | Give <subject> its own designation; add name=<value> only if it is the same device. Write: d.device(<tag>, <mpn>) |

## Stage `validators`

| Code | Severity | Stage | Who acts | Meaning | Fix |
| --- | --- | --- | --- | --- | --- |
| EXPORT_NAME_CHARACTER | ERROR | validators | consumer | A project number, release name or document cover stem holds a sign character the export file name would turn into the reference sign, so two names could become one file; or a composed export file name that Windows refuses (a character such as a colon or a question mark, a trailing dot or a device name such as CON). | Rename it without "=", "+", a colon, a question mark or a device name, or set a ref_sign the name does not hold. Write: [export] ref_sign = "-" |
| NAME_KEY_TWICE | ERROR | validators | consumer | Two nets of one scope, or two items of one scope with an explicit name=, differ only in case or in the designation signs the export folds, so they would be one name in a file, a net or a signal. | Rename one so they differ by more than case or a designation sign. Write: d.dc_supply("24VDC", d.device("G1", "DEMO-PSU-24")) |
