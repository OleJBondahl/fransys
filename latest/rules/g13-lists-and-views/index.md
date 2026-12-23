# G13-LISTS-AND-VIEWS

The drawing rule G13-LISTS-AND-VIEWS and its detail rules.

## G13-LISTS-AND-VIEWS

**Applies to:** every list, export and secondary drawing

A document's lists cover what its drawings draw, one table per device, flowing in two columns, never split, a PLC channel's pins on one page and in one column, no empty page; the cable page, block diagram, overview and readability report derive from the same model facts; export names and CSV form are settings.

## WIRE-COLOUR

**Applies to:** every conductor row

The default table holds a colour for every row, PE and OTHER included (DC_SUPPLY RD, DC_GROUND BK, PE GNYE, L1 BN, L2 BK, L3 GY, N BU, control and signal rows WH) and no size; a stated size wins, else 0.5 mm2 unless the wire is on a power path, which is refused with the fix wire= (WM1); design and unit rows override. The house rows are the example project's override table; lists change, drawings do not.

## LISTS

**Applies to:** every list page and table

Builder-facing rows; one table per device; share flow; a list or text table of fewer than four rows never splits, and a longer one splits where its column or page ends, between rows, at least two rows on each side, repeating its header row and, when it has a title, that title marked as continued; the revision, contents and page index tables repeat their header row where they split; a PLC channel's pins stay on one page and in one column (the split moves to the channel boundary); no empty page; the columns and their PDF and CSV headings are the [[lists.<name>.columns]] settings. A document's lists cover exactly what its drawings draw.

## CORE-LIST

**Applies to:** every core list page and every cores.csv

The core list prints one row per core of every cable its document draws, spares included, in the cable list's order, then core number. Each end is the device and pin in one cell as the cable drawing prints it, a core on a terminal printing the terminal; colours are the IEC 60757 codes. The PDF prints one table per cable headed by its designation; cores.csv is flat, cable first, and holds the same rows.

## EXPORT-FILES

**Applies to:** every file the write puts in the output folder

The report set, the name signs, the data folder and suffixes and the CSV form (delimiter, encoding, quoting, newline) are the [export] settings; the defaults reproduce the shipped names and bytes; only a .csv takes the CSV encoding; the release manifest lists every workspace package.

## STALE-EXPORT-CLEAN

**Applies to:** every write into an output folder

A write first deletes the exports an earlier write left in the output folder and its data folder, no deeper, and does so before the ERROR gate, so a build that raises leaves no old export; a file that is no export, and every subfolder, stays.

## EXPORT-OPTION-CHECKS

**Applies to:** every [export] setting

A report kind, csv_quoting or ring_out_skip value outside its known list, a csv_delimiter of other than one character and a csv_encoding that is no Python codec are refused at build with SettingsError, naming the key and the value.

## NOTES-PAGE

**Applies to:** every document

A document has a notes page only when it has notes text: the document call reads the file beside the cover named like it with .notes.md, and with no such file the page is left out.

## RELEASE-CHANGES

**Applies to:** every system write given a releases folder

With releases= and a project, the overview's Changes layer marks what differs from the release stored at the model's own revision, else the previous one; with no folder, no stored release or a unit write, there are no changes.

## EXPORT-NAMES

**Applies to:** every export file name the write composes

Each path component of a composed export file name is fit on Windows: no union character, no trailing dot or space, no device name before the first dot; a name Windows refuses is EXPORT_NAME_CHARACTER.

## CABLE-DRAWING

**Applies to:** every cable on a cable page

A cable box with heading and core rows; the unit end on top in core order; the far end's pins in the order their cores land on top, free pins after them in pin order; packed by part. A row link (a core whose two ends stand in one row) is drawn at the row, outside the box, and its text names its cable (`-W1:3 GY`); the block check compares that text with the model's. A cable block the placer cannot route has no page and is an ERROR naming the unit and cable.

## BLOCK-DIAGRAM

**Applies to:** every block diagram

Units as boxes; one line per cable with its designation; tabs at landings; no location frames.

## READABILITY

**Applies to:** every page row of fr.readability

A page row names the unit of its one drawing set (none at the top), counts the symbols of the reference-marker keys as its markers, and gives fill_percent, the share of the content box that the placed ink spans. A count the Drawing does not carry (page_cuts) is not in the row, and no field reports a constant 0.

## OVERVIEW-MEMBERSHIP

**Applies to:** every item on an overview page

The pages an item is on are written per drawing set: a set replaces its own membership rows and leaves the rows of every other set, so a document of several sets keeps all their memberships.

## DESIGN-DECIDES

**Applies to:** every design call and part file

One keyword with one spelling; the drawing reads the fact; parts as sold; a finding names the hint.

## PAGE-BREAK-HINT

**Applies to:** every group named by fr.layout.break_before

An authored page break starts a page at the group's first block; the cut places the rest.

## KEEP-TOGETHER-HINT

**Applies to:** every group named by fr.layout.keep_together

An authored keep-together hint keeps the group's blocks on one page when one page holds them; a group no page holds whole gives KEEP_TOGETHER_SPLIT naming the fix; groups whose blocks interleave merge while one page holds them all, else the later one is split.

## SETTINGS

**Applies to:** every size, gap and weight the layout core reads

One key each in fransys_layout/layout.toml; the facade passes the table; core code types no size, weight or default.

## FAMILY-ENCODING

**Applies to:** every stored value of a family-library class in a Model, a part file or a stored release

A family enum is stored by member name; a frozen family dataclass by field and rebuilt through its constructor; At by its items and Ranges as a list; a union or base-class slot stores the class tag of its value and decode reads the tag; a frozenset is stored as a list in canonical order; SCHEMA_VERSION moves with any change of this encoding.

## STORE-SCHEMA-VERSION

**Applies to:** every stored model and release

A store carries SCHEMA_VERSION; a change to a stored record kind or field bumps it; an older store is refused by version with the fix 'rebuild the release with fr.release'; no loader migrates.

## CABLE-DRAWING-LOOK

**Applies to:** every cable drawing

C1: no colour is written on a cable drawing. D2: the cable heading does not say shielded, and no shield geometry is drawn. G2: by-others shows on the external end's box (dashed, marked) and on the cable box if the cable is. H2: a blank end is bare wire ends with short stubs and no text, only where the end is blank (a nested unit document). I1: a wire label stands in the core row only, when set, with no separator. J1: one drawing per harness, the cables' solid boxes inside one dashed harness box.

## CABLE-LABEL-SIDE

**Applies to:** every placed cable end, core text and cable block

An end's label is centred on its box, above a top end and below a bottom one; a blank end draws no box, label or cell; a core's text is turned to read upward along its wire, centred on it, and a link's text reads level, centred on its point. A cable block's shapes come first in its SVG, then every text row by row, each row left to right.

## DOCUMENT-FINDINGS

**Applies to:** every document's page set

A document check names what is missing and what it covers: mixed sheet formats name each format with its pages; a drawing set with no drawing, a missing drawing key or a harness page with no cable is DOCUMENT_NO_DRAWINGS; a set of only black-box replicas, a system with no top-level cable and a list with no rows are not errors, and each page is left out.

## PLC-LIST-WIRING

**Applies to:** every PLC list

The PLC list is a wiring list: one row per pin, with the pin (-A2:5), the channel's own name, the signal, the signal name, its description (`description=` on `.plc`, empty for none; shown in the list only, never drawn) and the pin's far end (where the builder wires it). A two-pin channel takes two rows. The signal kind prints as a datasheet word (DI, DO, AI (V), AI (mA), AO (V), AO (mA)); a channel with no function prints "spare"; the CSV keeps the enum value.

## WAGO-CDP-MODULES

**Applies to:** the <Modules> of the Wago I/O-server XML of every rack

The module and channel text follows the CDP reference file, with no setting: a module is `<order>_<channels><kind>_<letter>` (kind DI, AI, DO or AO from the signal's form and direction) or, when its channels mix kinds, the bare order number for the first of its mpn and `<order>_<letter>` for each later one; a channel is its bare signal name, else `<kind><Nr>`; an analogue channel has no Nr; a mixed module lists outputs first and Nr restarts per direction; routing, a spare's name and a channel left out (`configured=False`, Nr keeps its number) are written as set; the module Description is the part's catalogue wording, else its description. Two devices of one controller with one signal name are an ERROR (PLC_SIGNAL_NAME_TWICE).

## PLC-CHANNEL-SCALING

**Applies to:** every analogue PLC channel with a .scale call

A channel's engineering range is an installation fact on the channel, never a part fact: unit, raw low and high, engineering low and high. It prints in the Wago rack XML only (unit attribute and scaling points), as in 0.21.2; the PLC list carries no range. The unit is optional (`None` writes no Unit; a blank one raises at the call), and a spare analogue channel takes a scale on its handle. An invalid range, a non-analogue channel or a second .scale is an ERROR.

## CABLE-TABLE-ORDER

**Applies to:** every cable table page

Cable table pages group cables by part, part runs by part number, cables by designation; cables with no part number form one last run.

## WIRE-CAPTION

**Applies to:** every single wire of a harness block

A harness block wire's caption is its two end designations, then colour and cross_section.

## BOM-STRIP-ONCE

**Applies to:** every terminal strip in a BOM line

A BOM line's designations cell prints a terminal strip by its own designation, once per strip (`-X15`); the terminals' own numbers (`-X15:1`) are not listed. The quantity stays the terminal count.

## TERMINAL-TABLE

**Applies to:** terminals.csv, the PDF terminal table, every reader of `TerminalRow`

A terminal row states the terminal's designation, group and index; on each side (internal, external) only the conductors landed on it and their far ends, in far-end order, open cores after; a bridge to a neighbouring terminal is no side entry and stands in `bridged_run` only, numbered per strip from 1 in row order; an unused terminal has empty sides; `feed_through` is true when a conductive link joins the two sides. Every output prints the row as given.

## DIAGRAM-CLEAR

**Applies to:** every block diagram and system overview view

On a block diagram or an overview view no two boxes, tabs or texts overlap; each line ends on its box or tab, crosses no other box, shares no track and passes through no label; a view the placer cannot fit is an ERROR, as G06 and G10, on a view.

## UNIT-DESIGN-SET

**Applies to:** every unit written by release name and placed several times

A unit written by release name and placed several times is written as the unit design: lists only, with no cell naming a thing outside the unit and no document file; its PDF is the build of the unit alone; a release by that name is refused.

## NOTES-MARKDOWN

**Applies to:** every pipe table in a document's cover or notes text

A header row, a `---` separator row and body rows of the header's cell count is drawn as a table of equal-width columns by the list tables' builder (`_tables.table_source`), its cells in bold and italic runs; a block that is not so shaped, or whose rows hold an unsupported inline construct, stays MARKDOWN_UNSUPPORTED, one finding per row.

## REFERENCE-ONLY-MARK

**Applies to:** every conductor end of a placed symbol

A conductor end is listed as a reference when a marker names its pin and no wire reaches it, and as drawn otherwise; a placed symbol's port rows are drawn.

## PLC-ALLOCATION

**Applies to:** every PLC request

A request binds to one channel function of its signal, or gets a finding; a request that already has a binding is skipped and its channel stays taken. Channels are served in rack, module and channel-number order, never designation order. A request wired to no channel takes the first free channel of the nearest unit on its chain (its own unit, then each parent, the top level last) that declares a channel of its signal; siblings never share and nothing reaches downward. When that unit's channels are all taken, or the chain declares none, the request is PLC_REQUEST_UNSERVABLE, with no fall-through; a request wired out through the boundary of a standalone unit gets no finding. A channel that carries its own settings (a name, routing, a scaling or configured=False) never enters the pool, and a request wired to one is PLC_CHANNEL_HAS_SETTINGS naming both.

## PLC-WIRED-PICK

**Applies to:** every PLC request wired to a channel

The wiring decides before any queue. W1: the candidates are the free channels on the request's net whose own net holds no other request (W1a); with none, the free channels on its net whatever else they carry (W1b). W2: keep the candidates of the asked signal; with none, all stay and PLC_BINDING_SIGNAL_MISMATCH fires. W3: keep the candidates one conductor from the request (terminals, links and mates do not count); with none, all stay. W4: one left binds; more than one is PLC_REQUEST_AMBIGUOUS naming every tied channel, and the request binds nothing, not even from the free queue. W5: two or more requests of the channel's own signal that picked one channel bind nobody by wiring and get one PLC_CHANNEL_CONTESTED naming the channel and every request; a pick of the wrong signal yields to a matched pick of that channel.
