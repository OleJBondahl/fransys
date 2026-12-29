# LIST

The drawing rule LIST and its detail rules.

## LIST

**Applies to:** every list

A list is the builder's work order: one row per thing he handles, in the drawing's words, covering exactly what the drawings draw. Groups are ruled off, a table splits only when taller than a page and repeats its heading, and an empty list prints no page.

## COVER-REVISIONS

**Applies to:** a document's cover and its revision table

The revision table fills the cover and continues on the following pages with its header repeated; no row is cut. Pages after it count on.

## WIRE-COLOUR

**Applies to:** every conductor row

The default table holds a colour for every row, PE and OTHER included (DC_SUPPLY RD, DC_GROUND BK, PE GNYE, L1 BN, L2 BK, L3 GY, N BU, control and signal rows WH) and no size; a stated size wins, else 0.5 mm2 unless the wire is on a power path, which is refused with the fix wire= (WM1); design and unit rows override. The house rows are the example project's override table; lists change, drawings do not.

## LISTS

**Applies to:** every list page and table

Builder-facing rows; one table per device; share flow; a list or text table of fewer than four rows never splits, and a longer one splits where its column or page ends, between rows, at least two rows on each side, repeating its header row and, when it has a title, that title marked as continued; the revision, contents and page index tables repeat their header row where they split; a PLC channel's pins stay on one page and in one column (the split moves to the channel boundary); no empty page; the columns and their PDF and CSV headings are the [[lists.<name>.columns]] settings. A document's lists cover exactly what its drawings draw.

## CORE-LIST

**Applies to:** every core list page and every cores.csv

The core list prints one row per core of every cable its document draws, spares included, in the cable list's order, then core number. Each end is the device and pin in one cell as the cable drawing prints it, a core on a terminal printing the terminal; colours are the IEC 60757 codes. The PDF prints one table per cable headed by its designation; cores.csv is flat, cable first, and holds the same rows.

## NOTES-PAGE

**Applies to:** every document

A document has a notes page only when it has notes text: the document call reads the file beside the cover named like it with .notes.md, and with no such file the page is left out.

## OVERVIEW-MEMBERSHIP

**Applies to:** every item on an overview page

The pages an item is on are written per drawing set: a set replaces its own membership rows and leaves the rows of every other set, so a document of several sets keeps all their memberships.

## CORES-CSV-UNIT-CABLES

**Applies to:** every current loop; every export set

One current loop through two function groups draws as one column, in the group layout picks. A unit's cables stay in the unit's own `cables.csv` and `cores.csv`; the system list holds the cables pulled on site; the default write also writes each unit set in units/<unit>/.

## PLC-LIST-WIRING

**Applies to:** every PLC list

The PLC list is a wiring list: one row per pin, with the pin (-A2:5), the channel's own name, the signal, the signal name, its description (`description=` on `.plc`, empty for none; shown in the list only, never drawn) and the pin's far end (where the builder wires it). A two-pin channel takes two rows. The signal kind prints as a datasheet word (DI, DO, AI (V), AI (mA), AO (V), AO (mA)); a channel with no function prints "spare"; the CSV keeps the enum value.

## CABLE-TABLE-ORDER

**Applies to:** every cable table page

Cable table pages group cables by part, part runs by part number, cables by designation; cables with no part number form one last run.

## BOM-STRIP-ONCE

**Applies to:** every terminal strip in a BOM line

A BOM line's designations cell prints a terminal strip by its own designation, once per strip (`-X15`); the terminals' own numbers (`-X15:1`) are not listed. The quantity stays the terminal count.

## WIRE-LIST-ROWS

**Applies to:** every wire end that lands on a junction

A junction end prints the dot sign and the terminal the junction joins ('• -S1:NC'), never a junction name; a junction has no designation and no part

## WIRE-ROW-PASSIVE

**Applies to:** every hinted wire

A wire's row comes from its nets in one order: a pin's stated row, PE on an earth net, the rail a power path carries with every contact closed, else the rail at rest, a DC channel's signal row, the control row of the rail with contacts closed, else OTHER; two stated rows or two rails are an ERROR, and a row with no size on a power path is refused with the fix wire= (spec WIRE-MARKING WM1)
