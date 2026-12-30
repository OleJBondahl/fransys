# Settings

> Offline copy. Read the official docs for your version at https://fransys.bondahl.no/X.Y.Z/ (X.Y.Z is `fransys.__version__`), or https://fransys.bondahl.no/X.Y.Z/llms.txt. Use this copy only offline.

This page holds the settings of one build: `fr.settings`, the consumer's TOML file, the paper per drawing type, and the `SettingsError` a wrong key raises. Every build uses our defaults until you pass `settings=`.

`SettingsError` and `BuildFailedError` share the base `FransysError`, which is also a bad argument to a facade call. It is a `TypeError` and a `ValueError`, so `except TypeError` and `except ValueError` still catch it.

## `fr.settings`

`fr.settings(path=None, *, paper=None)` returns a `fr.Settings`, a frozen value. With no arguments it gives our defaults. `path` names a TOML file of your own settings. `paper` maps a `fr.PageKind` to a paper's name.

`fr.Settings` has seven named fields. `paper` holds the paper formats and the default paper. `paper_by_kind` holds the paper for each drawing type. `font` is empty for our font, else the name and the two font files. `symbols` holds the text of each file of your `[symbols]` folder, by file name without `.toml`. `pdf`, `look` and `layout` hold our own values, which a file cannot change. Every other table is read with `Settings.table(name)`; `Settings.table_names` lists their names in file order.

```python title="design.py"
import fransys as fr

base = fr.settings()
assert base.paper["default"] == "A3"
assert base.paper_by_kind[fr.PageKind.BLOCK_DIAGRAM] == "A2"
```

## The TOML file

A consumer's file names only what differs from our defaults. The merge is key by key. A key the file gives replaces ours. A key it leaves out keeps our value. A file that sets only `default` changes only `default`.

A consumer's project might hold this `fransys.toml`:

```toml title="fransys.toml"
# fransys.toml: only what differs from our defaults
[paper]
default = "A2"
```

The build script reads the file and passes the result to the build. The script below writes the same file into a temporary folder, so it runs as it stands.

```python title="design.py"
import tempfile
from collections.abc import Mapping
from pathlib import Path

with tempfile.TemporaryDirectory() as folder:
    file = Path(folder) / "fransys.toml"
    file.write_text('[paper]\ndefault = "A2"\n', encoding="utf-8")
    s = fr.settings(file, paper={fr.PageKind.BLOCK_DIAGRAM: "A2"})

assert s.paper["default"] == "A2"

d = fr.design("demo_parts")
d.device("X1", "DEMO-CONN-2P")
result = fr.build(d, settings=s)
assert result.settings is s
```

A project sets only words, lists and export. The engine numbers (`[layout]`, `[profile]`), the PDF numbers (`[pdf]`), the look (`[look]`) and the stroke widths and dash patterns (`[lines]`, `[dash]`) are ours and fixed. A file that names one of those tables raises `SettingsError`; delete the table.

```python title="design.py"
with tempfile.TemporaryDirectory() as folder:
    file = Path(folder) / "fransys.toml"
    file.write_text("[layout]\nrow_gap = 32\n", encoding="utf-8")
    try:
        fr.settings(file)
    except fr.SettingsError as e:
        assert "[layout] is fixed in 0.22; remove it from your settings" in str(e)
    else:
        raise AssertionError("expected SettingsError")

assert fr.settings().layout["row_gap"] == 24
```

## The font

One build has one font. The grid is the library's fixed 2.5 mm module, so a `[grid]` table raises; delete it.

`[font]` takes the regular and the bold TrueType file, in that order. Each path is relative to the settings file. The widths of the text come from the files themselves. The text sizes are the library's fixed heights: a `[font.heights]` table is refused. The build fails with `SettingsError` when a symbol's fixed text no longer fits its body in the new font, and the PDF is set in the font you name.

```toml title="fransys.toml"
# fransys.toml
[font]
name = "Liberation Sans Narrow"
files = ["fonts/LiberationSansNarrow-Regular.ttf", "fonts/LiberationSansNarrow-Bold.ttf"]
```

A `[grid]` table shows the reason.

```python title="design.py"
with tempfile.TemporaryDirectory() as folder:
    grid = Path(folder) / "fransys.toml"
    grid.write_text("[grid]\nmodule_mm = 2.0\n", encoding="utf-8")
    try:
        fr.settings(grid)
    except fr.SettingsError as e:
        assert "the grid is the library's fixed 2.5 mm" in str(e)
    else:
        raise AssertionError("expected SettingsError")
```

## Your own symbols

`[symbols]` names a folder of your own symbol files, relative to the settings file, and `standard`, the name of your set (default `own`). An empty `folder`, the default, adds none. Each build draws from the library with your symbols added; a file that fails a symbol check raises `SettingsError`. See [Add your own symbol](own-symbols.md).

```toml title="fransys.toml"
[symbols]
folder = "symbols"
standard = "own"
```

## The paper per drawing type

`paper` maps a drawing type to a paper's name, such as `{fr.PageKind.BLOCK_DIAGRAM: "A2"}`. The formats are closed: `A3` and `A2`, all landscape. A TOML `[paper.formats]` table, a portrait sheet or any other size is refused (`SHEET_FORMAT_NOT_SUPPORTED` for an authored sheet). Every PDF that shows that drawing type shows the same layout. Our default puts the block diagram on A2 and every other drawing on A3.

Name the paper per drawing type in Python only. A per-kind key in a TOML file raises.

```python title="design.py"
s = fr.settings(paper={fr.PageKind.BLOCK_DIAGRAM: "A3"})
assert s.paper_by_kind[fr.PageKind.BLOCK_DIAGRAM] == "A3"
assert fr.settings().paper_by_kind[fr.PageKind.BLOCK_DIAGRAM] == "A2"
```

## The words

`[words]` holds the words the drawings and lists print, such as `side_a`, `pin`, `spare`, `no` and `nc`, and the page headings. The PLC list prints the signal words `signal_di`, `signal_do`, `signal_ai_ma`, `signal_ai_v`, `signal_ao_ma`, `signal_ao_v`, `signal_rtd` and `signal_relay_do`. Each word has one key. A key you leave out keeps our word.

```toml title="fransys.toml"
[words]
side_a = "Side A (field)"
```

```python title="design.py"
with tempfile.TemporaryDirectory() as folder:
    file = Path(folder) / "fransys.toml"
    file.write_text('[words]\nside_a = "Side A (field)"\n', encoding="utf-8")
    s = fr.settings(file)

assert s.table("words")["side_a"] == "Side A (field)"
assert s.table("words")["side_b"] == "Side B"
```

## The lists

`[lists.<name>]` holds the columns of one list: `bom`, `plc`, `wires`, `designations`, `cables`, `cores`, `terminal`, `connectors` or `contents`. Each `[[lists.<name>.columns]]` row has the row `field` it prints, the `pdf` word that heads it in the PDF and the `csv` word that heads it in the CSV file. Both words are keys of `[words]`. A list's `pdf_columns` names the fields its PDF prints, when that is fewer than the CSV prints. A consumer's rows replace the list's columns as a whole.

```toml title="fransys.toml"
[[lists.bom.columns]]
field = "mpn"
pdf = "head_mpn"
csv = "csv_mpn"

[[lists.bom.columns]]
field = "count"
pdf = "head_count"
csv = "csv_count"
```

```python title="design.py"
with tempfile.TemporaryDirectory() as folder:
    file = Path(folder) / "fransys.toml"
    columns = '[[lists.bom.columns]]\nfield = "mpn"\npdf = "head_mpn"\ncsv = "csv_mpn"\n'
    file.write_text(columns, encoding="utf-8")
    s = fr.settings(file)

bom = s.table("lists")["bom"]
assert isinstance(bom, Mapping)
assert [row["field"] for row in bom["columns"]] == ["mpn"]
```

A BOM column of the supplier's own part number is the field `supplier_part_number`, headed by the words `head_supplier_part_number` and `csv_supplier_part_number`. The default BOM does not print it.

`[lists.bom] supplier` names the supplier whose `[[supply]]` number each line takes. The default `""` names none. A part with no `[[supply]]` of that supplier prints an empty cell.

A project that wants the column lists its columns, this one included, because its list replaces the default as a whole.

```toml title="fransys.toml"
[lists.bom]
supplier = "Demo Supply"

[[lists.bom.columns]]
field = "mpn"
pdf = "head_mpn"
csv = "csv_mpn"

[[lists.bom.columns]]
field = "supplier_part_number"
pdf = "head_supplier_part_number"
csv = "csv_supplier_part_number"
```

## The export files

`[export]` sets which files `fr.write` makes and how it names, places and encodes them. `reports` lists the whole-model reports, in order: `bom`, `plc`, `wires`, `designations`, `cables`, `cores` and `nets`. The default writes the first six. `nets`, `listing` and `ring_out` are off by default (see below). `listing` writes `data/<set>-listing.json`, the listing a release stores, so a design that writes it needs `d.project(...)`. A name outside those nine raises `SettingsError`. `name_join` joins the prefix, the kind and the fragment of a file name, `version_sign` sits before the version, and `ref_sign` replaces each sign of a designation, so `=A1+C1-K1` gives `A1-C1-K1`.

`data_dir` is the folder of the files that end in one of `data_suffixes`; it is a relative path without `..`. The CSV files follow `csv_delimiter`, `csv_encoding`, `csv_quoting` (`minimal`, `all`, `nonnumeric` or `none`) and `csv_newline`. Only a `.csv` file takes `csv_encoding`; the others stay UTF-8. The defaults give the names and bytes Fransys ships. A `csv_quoting` value outside its list, a `csv_delimiter` that is not one character and a `csv_encoding` that is no Python codec raise `SettingsError` at build, naming the key and the value. `hide_pe` (default `false`, one choice for the whole build) leaves every PE-net conductor, and every unflagged PE terminal it reaches, off every drawing sheet. It also leaves off the PE symbols on device pins, with their markings. The terminal list and the other lists keep them.

`page_svgs` (default `false`) also writes one SVG for each schematic page of each document, `svg/<document>-p<n>.svg`: the bytes the PDF embeds, without the sheet's frame and title block. `n` is the page's number in the PDF. Cable pages and block diagram sheets are left out. `svg_dir` is the folder, a relative path without `..`, `page_sign` is the word before the number, and `name_join` sits between them and the document name.

`page_dxf` (default `false`) also writes the same pages as DXF for editing in CAD, `dxf/<document>-p<n>.dxf` (`dxf_dir`), in mm. Symbols of one shape share a block, and each symbol is an insert of it. The lines a symbol owns are the attributes of its insert: `TAG`, `TAG2` and on, `WHERE`, and `S1`, `S2` and on for the markings at its pins. Wires and frames are plain lines on the layers `WIRES` and `FRAMES`, and other texts are on `TEXTS`. Each line of text is fitted to its width on the page, so a CAD with another font keeps the layout. A longer name typed into an attribute is squeezed into the old width until you change its justification.

`device_caption` (default `false`, one choice for the whole build) prints more under a device's designation, on every symbol of the device and on every page. First the `description=` you wrote; the part's catalogue description never prints. Then the part's `value`, or, when it has none, a rating. A protection prints its current, a fitted fuse link's when there is one. A coil or load prints its voltage, with AC or DC when the part states it. A line with nothing to say is left out, and a figure the part does not state is not guessed. A rating prints only when every stated figure says the same: the ranges, the fitted links, and on a box every function. To print a text where they differ, set the part's `value`. A description is not wrapped, so keep it a short name such as `Pump 1`.

```toml title="fransys.toml"
[export]
reports = ["bom", "wires"]
csv_delimiter = ";"
csv_encoding = "utf-8-sig"
```

```python title="design.py"
with tempfile.TemporaryDirectory() as folder:
    file = Path(folder) / "fransys.toml"
    file.write_text('[export]\ncsv_delimiter = ";"\n', encoding="utf-8")
    s = fr.settings(file)

assert s.table("export")["csv_delimiter"] == ";"
assert s.table("export")["data_dir"] == "data"
```

## The ring-out sheet

Add `"ring_out"` to `reports` and `fr.write` also writes one `.xlsx` for every PDF document that has drawings, named with the PDF's stem (`pump.pdf`, `pump.xlsx`). A unit's sheet lists its own joins; any other document's lists the wires and cores drawn on its pages and the bridges of its strips. The electrician rings out the cabinet line by line on a phone and marks each line. Files in the output folder are replaced on each write, so copy a filled-in sheet out of it before you rebuild. Bridge rows carry no mm²: a bridge is a terminal accessory, not a wire. A core line's mm² is its cable's `cross_section` text, so a stated unknown prints the word `unknown`.

```toml title="fransys.toml"
[export]
reports = ["bom", "ring_out"]
```

The sheet has a title row (the document's title, number and revision) and a frozen, filterable header. One line follows per wire, then per cable core, then per terminal bridge. A bridge line joins two consecutive bridged terminals. Each group keeps the order of its own list. Twenty empty lines headed `ring_extra` end the sheet for joins the drawing lacks. The columns are `No`, `Type`, `From`, `To`, `Wire / core`, `Colour`, `mm²`, `Drawing`, `Status`, `Found instead` and `Comment`. `Drawing` is the page and frame cell of the From end, empty for a bridge, which is not drawn. `Status` is a dropdown of `OK`, `Wrong` and `Not tested`; empty means not tested. OK shows green and Wrong red. The same model always gives the same bytes.

Every word is a `[words]` key with an English default: `ring_sheet`, `ring_no`, `ring_type`, `ring_wire`, `ring_core`, `ring_from`, `ring_to`, `ring_label`, `ring_colour`, `ring_mm2`, `ring_drawing`, `ring_status`, `ring_ok`, `ring_wrong`, `ring_untested`, `ring_found`, `ring_comment` and `ring_extra`. The Bridge type and the revision word are the existing `bridge` and `revision` keys. Override a value to change a word, for example `ring_status = "State"`.

```python title="design.py"
with tempfile.TemporaryDirectory() as folder:
    file = Path(folder) / "fransys.toml"
    file.write_text('[export]\nreports = ["ring_out"]\n\n[words]\nring_status = "State"\n', encoding="utf-8")
    s = fr.settings(file)

assert s.table("export")["reports"] == ("ring_out",)
assert s.table("words")["ring_status"] == "State"
```

## `SettingsError`

`fr.settings` raises `fr.SettingsError` for a file that is missing, is not TOML, or has a key Fransys does not know. It also raises for a value of another type than ours, for library data in a TOML file, and for a paper name that is not a format. Its message names the file, the key and the keys known there.

```python title="design.py"
import tempfile
from pathlib import Path

with tempfile.TemporaryDirectory() as folder:
    typo = Path(folder) / "fransys.toml"
    typo.write_text('[paper]\ndefualt = "A2"\n', encoding="utf-8")
    try:
        fr.settings(typo)
    except fr.SettingsError as e:
        assert "known: default, formats" in str(e)
    else:
        raise AssertionError("expected SettingsError")

    later = Path(folder) / "later.toml"
    later.write_text('[export]\nfrobnicate = 1\n', encoding="utf-8")
    try:
        fr.settings(later)
    except fr.SettingsError as e:
        assert "is not a setting; known:" in str(e)
    else:
        raise AssertionError("expected SettingsError")
```

## `BuildResult.settings`

`fr.build` returns a `BuildResult`, and its `settings` field holds the `fr.Settings` the build used. Without `settings=` it holds our defaults.
