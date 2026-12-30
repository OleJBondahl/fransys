# Tweak a drawing

> Offline copy. Read the official docs for your version at https://fransys.bondahl.no/X.Y.Z/ (X.Y.Z is `fransys.__version__`), or https://fransys.bondahl.no/X.Y.Z/llms.txt. Use this copy only offline.

Fransys lays out every page. You change what it reads, rebuild, and look again. This page lists what you can change, what you cannot, and how each tweak is still checked.

Needs: a build with a document ([Add documents to a build](documents.md)).

## The loop

1. Build: `result = fr.build(d, doc)`.
2. Write the pages where you can look at them: `fr.write(result, out, intermediates=Path(".fransys/pages"))` writes one `<page>.svg` per drawn page there. They never land in `out`.
3. Open the SVGs, and read `fr.readability(result)`: per page, `symbols`, `markers`, `fill_percent`, `wire_crossings`, `wire_bends`, `wire_length_g`, `struck_labels` and `text_overlaps` ([Read the pages as numbers](readability.md)).
4. Find the line behind what you see: `fr.origin(result, value)` takes a `data-item`, `data-function`, `data-group` or `data-port` value of the SVG and returns its source lines.
5. Change one control below, and rebuild.

A build with an `ERROR` writes no page SVG: fix the `ERROR` first ([Building a design](build.md)).

## What you can change

| You want | Control | What it does |
| --- | --- | --- |
| Circuits drawn as one block | `with d.group("P1", "Pump 1") as p1:` | Layout packs whole blocks and never reorders them to fill a gap. Split a crowded group into two. |
| Another order | `fr.layout.order(p1, p2)`, or group names (`P01` before `P02`) | Moves `p2`'s blocks after `p1`'s. Other groups keep their places. |
| Another order in a group | `fr.layout.order(s1, k1.coil)` | Draws the circuits of `s1` before the circuit of `k1.coil`; a device means all its circuits. An order that cannot be drawn is an `ORDER_NOT_DRAWN` WARNING. |
| Circuits that share pages | `fr.layout.sheet(p1, p2)` | The groups stand together on a run of pages no other group's circuits enter. A run no page holds is a `SHEET_OVERFLOWS` WARNING. `title=` names the run's pages. |
| A circuit on pages of its own | a unit (`d.add(fn, "U1")`, [Units](units.md)) | The unit gets its own drawing set and pages. |
| More room on a page | `fr.settings(paper={fr.PageKind.SCHEMATIC: "A2"})` | A2 instead of A3: fewer page breaks and splits. |
| A connector as single pins | `fr.layout.connector_view(fr.ConnectorView.PINS, x1)` | Each wired or mated pin of `x1` is a male or female contact in its own circuit, by the part's gender; `fr.ConnectorView.BOX` (the default) is one box. For every connector of a design or unit: `d.layout.profile(connector_view=fr.ConnectorView.PINS)`, over which a hint wins. |
| Fewer pins on boxes | `d.layout.profile(hide_unused_pins=True)` | Hides box pins with no conductor, on drawings only. |
| No PE on drawings | `[export] hide_pe` in the settings file | Leaves PE conductors and symbols off every drawing sheet. |

`fr.series` argument order is wiring, not a layout hint.

## From the SVG to the control

| On the element | `fr.origin` gives | Control that moves it |
| --- | --- | --- |
| `data-group` | the `d.group` line | `fr.layout.order` or `fr.layout.sheet` with that group's handle, written in the unit body that made the group |
| `data-item`, `data-function` | the line that added the part | the control of its group; or put it in another group or a unit |
| `data-port` | the port's part line, then the lines that connected its drawn net | the group of the part; no control moves one wire |
| a text's `data-owner` | nothing: it is usually the `id` of an element on the page (the tag of a terminal strip names none) | as for that element |

## What you cannot change

Positions, spacing, row gaps and the look of symbols are Fransys's, the same for every design. There is no coordinate, page number or spacing to set, and a settings file naming `[layout]`, `[profile]` or `[look]` raises. A hint names a group; it never names a place.

## Every tweak is still checked

Each control only changes what the one layout reads, so every check runs on the result. These findings judge a page: `CONNECTION_NOT_DRAWN`, `DRAWING_SHORTS_NODES`, `CONNECTION_DRAWN_TWICE`, `OVERLAP`, `TEXT_HIDES_TEXT` and `OUT_OF_PAGE`. A hint on a group that draws nothing is an `ERROR`: `ORDER_GROUP_DRAWS_NOTHING` for `fr.layout.order`, `SHEET_GROUP_DRAWS_NOTHING` for `fr.layout.sheet`.

## Recipes

- **A crowded page.** Split the group into two groups, or draw the kind on A2.
- **Related circuits apart.** Order them next to each other with `fr.layout.order`: groups, or devices and functions of one group.
- **A circuit split over two pages.** Name its group in `fr.layout.sheet`; the cut keeps the whole run on one page when one page holds it.
- **One circuit per page.** `fr.layout.sheet(p1)` gives `p1` pages of its own: every other group stays off them, also when one wired supply feeds them all. With a supply declared by `d.dc_supply` every such page looks the same, since no shared wire is drawn. For a unit's own drawing set, make it a unit.
- **What stands elsewhere.** A supply in no group that feeds more than one of them stands on the pages after the sheets. A circuit that runs through parts of two groups stands whole with one of them, and the page title names both. A circuit on a pin of a drawn device stands with that device.

The block below draws two pump circuits on one supply and one page. Then it gives the second pump a page of its own. The first keeps one, and the supply follows.

```python title="design.py"
from pathlib import Path

import fransys as fr
from fransys.colours import BU

Path("cover.md").write_text("# Cabinet\n", encoding="utf-8")


def pump(d, g, n):
    k, h = d.device(f"K{n}", "DEMO-RLY-2CO-24"), d.device(f"H{n}", "DEMO-LAMP-24")
    fr.series(getattr(g.output, "+"), k.co_1[11], wire=(BU, 0.5))
    fr.series(k.co_1[14], h.lamp[1], wire=(BU, 0.5))
    fr.series(h.lamp[2], getattr(g.output, "-"), wire=(BU, 0.5))


def pages(own_page):
    d = fr.design("demo_parts", location="CAB")
    d.project(title="Pumps", number="P-1", customer="Example Co", revision=1, author="XX")
    d.revision(1, date="2026-12-18", text="First issue", created="XX")
    cab = d.location("CAB", "Cabinet")
    g = d.device("G1", "DEMO-PSU-24")  # one supply for both pumps, in no group
    with d.group("P1", "Pump 1") as p1:
        pump(d, g, 1)
    with d.group("P2", "Pump 2") as p2:
        pump(d, g, 2)
    fr.layout.order(p1, p2)
    if own_page:
        fr.layout.sheet(p2)  # P2 stands on pages of its own
    result = fr.build(d, fr.document("cab", cab, pages=(fr.PageKind.COVER, fr.PageKind.SCHEMATIC), cover=Path("cover.md")))
    fr.write(result, Path("out"), intermediates=Path(".fransys/pages"))  # look at the SVGs
    return [row.symbols for row in fr.readability(result).pages]


assert len(pages(False)) == 1
assert len(pages(True)) == 3  # pump 1, pump 2, then the supply
```
