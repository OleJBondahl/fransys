# Tweak a drawing

> Offline copy. Read the official docs for your version at https://fransys.bondahl.no/X.Y.Z/ (X.Y.Z is `fransys.__version__`), or https://fransys.bondahl.no/X.Y.Z/llms.txt. Use this copy only offline.

Fransys lays out every page. You change what it reads, rebuild, and look again. This page lists what you can change, what you cannot, and how each tweak is still checked.

Needs: a build with a document ([Add documents to a build](documents.md)).

## The loop

1. Build: `result = fr.build(d, doc)`.
2. Write the pages where you can look at them: `fr.write(result, out, intermediates=Path(".fransys/pages"))` writes one `<page>.svg` per drawn page there. They never land in `out`.
3. Open the SVGs, and read `fr.readability(result)`: per page, `symbols`, `markers`, `fill_percent`, `wire_crossings`, `wire_bends`, `wire_length_g`, `struck_labels` and `text_overlaps` ([Read the pages as numbers](readability.md)).
4. Change one control below, and rebuild.

A build with an `ERROR` writes no page SVG: fix the `ERROR` first ([Building a design](build.md)).

## What you can change

| You want | Control | What it does |
| --- | --- | --- |
| Circuits drawn as one block | `with d.group("P1", "Pump 1") as p1:` | Layout packs whole blocks and never reorders them to fill a gap. Split a crowded group into two. |
| Another order | `fr.layout.order(p1, p2)`, or group names (`P01` before `P02`) | Moves `p2`'s blocks after `p1`'s. Other groups keep their places. |
| A new page at a group | `fr.layout.break_before(p2)` | `p2` starts a page. The layout places the rest. |
| A group on one page | `fr.layout.keep_together(p1, p2)` | Each group's blocks stay on one page when one page holds them. A group no page holds is a `KEEP_TOGETHER_SPLIT` WARNING. |
| A circuit on pages of its own | a unit (`d.add(fn, "U1")`, [Units](units.md)) | The unit gets its own drawing set and pages. |
| More room on a page | `fr.settings(paper={fr.PageKind.SCHEMATIC: "A2"})` | A2 instead of A3: fewer page breaks and splits. |
| Fewer pins on boxes | `d.layout.profile(hide_unused_pins=True)` | Hides box pins with no conductor, on drawings only. |
| No PE on drawings | `[export] hide_pe` in the settings file | Leaves PE conductors and symbols off every drawing sheet. |

`fr.series` argument order is wiring, not a layout hint.

## What you cannot change

Positions, spacing, row gaps and the look of symbols are Fransys's, the same for every design. There is no coordinate, page number or spacing to set, and a settings file naming `[layout]`, `[profile]` or `[look]` raises. A hint names a group; it never names a place.

## Every tweak is still checked

Each control only changes what the one layout reads, so every check runs on the result. These findings judge a page: `CONNECTION_NOT_DRAWN`, `DRAWING_SHORTS_NODES`, `CONNECTION_DRAWN_TWICE`, `OVERLAP`, `TEXT_HIDES_TEXT` and `OUT_OF_PAGE`. A hint on a group that draws nothing is an `ERROR`: `ORDER_GROUP_DRAWS_NOTHING` for `fr.layout.order`, `PAGE_BREAK_GROUP_DRAWS_NOTHING` for `fr.layout.break_before`, `KEEP_TOGETHER_GROUP_DRAWS_NOTHING` for `fr.layout.keep_together`.

## Recipes

- **A crowded page.** Split the group into two groups, or draw the kind on A2.
- **Related circuits apart.** Order them next to each other with `fr.layout.order`.
- **A circuit split over two pages.** Name its group in `fr.layout.keep_together`; the cut keeps the whole group in one row of a page when one row holds it.
- **One circuit per page.** `fr.layout.break_before` starts a page at the group's first block; a member joined by a net to an earlier group may stay before the break. For a whole circuit on its own page, make it a unit.

The block below draws two pump circuits on one page, then starts a page at the second.

```python title="design.py"
from pathlib import Path

import fransys as fr
from fransys.colours import BU

Path("cover.md").write_text("# Cabinet\n", encoding="utf-8")


def pump(d, n):
    k, h, g = d.device(f"K{n}", "DEMO-RLY-2CO-24"), d.device(f"H{n}", "DEMO-LAMP-24"), d.device(f"G{n}", "DEMO-PSU-24")
    fr.series(getattr(g.output, "+"), k.co_1[11], h.lamp[1], wire=(BU, 0.5))
    fr.series(h.lamp[2], getattr(g.output, "-"), wire=(BU, 0.5))


def pages(page_break):
    d = fr.design("demo_parts", location="CAB")
    d.project(title="Pumps", number="P-1", customer="Example Co", revision=1, author="XX")
    d.revision(1, date="2026-12-18", text="First issue", created="XX")
    cab = d.location("CAB", "Cabinet")
    with d.group("P1", "Pump 1") as p1:
        pump(d, 1)
    with d.group("P2", "Pump 2") as p2:
        pump(d, 2)
    fr.layout.order(p1, p2)
    if page_break:
        fr.layout.break_before(p2)  # a page starts at the first block of P2
    result = fr.build(d, fr.document(fr.DocumentPreset.CABINET_SCHEMATIC, cab, cover=Path("cover.md")))
    fr.write(result, Path("out"), intermediates=Path(".fransys/pages"))  # look at the SVGs
    return [row.symbols for row in fr.readability(result).pages]


assert len(pages(False)) == 1
assert len(pages(True)) == 2
```
