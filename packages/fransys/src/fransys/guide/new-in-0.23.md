# New in 0.23

> Offline copy. Read the official docs for your version at https://olejbondahl.github.io/fransys/X.Y.Z/ (X.Y.Z is `fransys.__version__`), or https://olejbondahl.github.io/fransys/X.Y.Z/llms.txt. Use this copy only offline.

This page lists what each 0.23 release added, newest first. What needs a change in your code is in [moving-to-0.23.md](moving-to-0.23.md): the BREAKING lines, the part-file key change, what stays refused and the known issues.

## New in 0.23.52

- A `contact_co` with a `common` port and two `make` ports draws two make contacts joined at a dot (`two-make-contact`; parts.md).
- `rail_source_unit` names a unit by the supplies of its set, not of its cabinet.
- Connect PE with `fr.earth`; the wire's physical route is the mechanical drawing's.

## New in 0.23.51

- A part without a symbol draws as a generic box with pins on all four sides and a two-line tag.
- An input card prints its foot pins under its head pins, pin over pin, whatever the partner order.
- A terminal whose strip has no printable designation is a finding, never a crash.
- A designation tag stands within the ladder bound of its body.
- A row link between two cores of one cable names its cable in its text.
- A mate or conductor stub is read by its ink, on its port's net.

## New in 0.23.50

- `fr.colours.<NAME>` works after `import fransys as fr`.
- New render findings: ERROR `CABLE_UNPLACED` and `DIAGRAM_UNPLACED` (no page for that unit), WARNING `TEXT_HIDES_TEXT`.
- Fixed: a wire that ends along a run of its own net is drawn to its end (KI-1530).

## New in 0.23.49

- A `kind = "signal"` function with `[function.signal]` states a control input or status output: a generic box pin, no PLC channel. A DO to a non-DI warns `SIGNAL_MISMATCH`.
- A contact figure may give a use category in `at` (`["AC", "AC-15"]`); `derive.part_function_rows` rows gain `signal`.
- A strip terminal's tag tries more rungs for room; its `LABEL_NO_ROOM` names the strip.
- Drawings move: a page-cut marker stands at its first slot in the page; a mate stub reserves no length on others' wires.

## New in 0.23.48

- A boundary function of a unit built alone is drawn with open pins, and gives no false `FUNCTION_NOT_WIRED`.
- A product tag literal is a strict designation, and designations sort in natural order, so a few page packings move.
- `SETTING_NEW_ENGINE_ONLY` and `PART_WITHOUT_FOOTPRINT` are now INFO. A fix that no call can give now says "a Fransys layout limit".
- A fan's first load stands plumb under its box-pin driver, and a mating stub keeps its port beside a tag.
- Pins: symdef 0.39.0, refdef 0.4.0 and elecdef 0.8.0.

## New in 0.23.47

- A terminal fed only by its strip's bridge draws as a terminal, never as its net's power symbol. The 0.23.46 note claimed this, but a later landing had undone it.

## New in 0.23.46

- Two cabinets joined by a PE core no longer raise DRAWING_SHORTS_NETS or RAIL_IDENTITY_SHARED, in any port order.
- A bridged terminal never draws its net's power symbol; bridges live in the terminal table only.
- A busbar joined to a mated pin by a series wire to a flagged rail terminal no longer raises CONNECTION_NOT_DRAWN.
- A block-diagram line joins only two boxes that a cable core joins; DIAGRAM_CABLE_FANOUT is gone.
- Declare a device's PE pin with `fr.earth(m1.motor["PE"])`; author a PE terminal strip only when one is built.

## New in 0.23.45

- A mated pin's OFF stub stands at the pin's mating face, off its wire (WIRE_OVER_MARKER over stub text is gone), and WIRE_OVER_MARKER names its point.

## New in 0.23.44

- A split power pin whose only conductor stays in its own unit no longer draws a lead with no stub (a DANGLING_WIRE_END in systems of units joined by cables).

## New in 0.23.21

- Also in 0.23.20: a page title and its title-page index row name only the groups drawn on that page. A group reached only through a copy or stub keeps its own page's title (KI-986).
- `drawn_with=` on `d.device`, `d.terminal_strip`, `d.cable`, `d.harness` and `d.rack` puts a by-others item, and everything under a by-others root, on a unit's PDF: `d.device("M9", None, external=True, pins=("U", "V", "W"), drawn_with=skid)`. It needs `external=True` and a wire to the unit, or the build reports `DRAWN_WITH_UNIT_UNWIRED`.

## New in 0.23.20

- Page references are right on an A2 cover with a long revision table. 0.23.19 counted its cover pages at A3 and printed every reference one page late.
- The number of extra cover pages depends on the paper: a long revision table flows over more cover pages at A3 than at A2.

## New in 0.23.19

- A cover no longer stops a build: COVER_OVERFLOW is gone. 0.23.18 refused a cover whose revision history had grown (KI-985 closed).
- The revision table stays at the foot of the cover while it fits. Else it follows the text and continues on further cover pages, its header repeated.
- Page numbers and page references count the extra cover pages.
- The notes of 0.23.3 to 0.23.18 are now on this page, one section per release.

## New in 0.23.18

- A join between pins at one level draws as a jog with a dot, not a bridge with no conductor behind it. 0.23.16 and 0.23.17 drew such a join wrongly (KI-737 closed).
- Known issue: a chain or hub can be drawn as ink with no conductor behind it. No shipped check counts it yet.

## New in 0.23.17

- `series(parallel, parallel)` joins the members as a star from the first member of the earlier group, not a cycle. The wire list drops one conductor per latch (KI-976).
- A refused set is refused once: its output steps do not run and it is not checked a second time (KI-799 closed).
- A card's pin pitch is its own pin spacing; the pitch floor is gone.
- Known issue: see 0.23.18 (a chain or hub drawn with no conductor behind it).

## New in 0.23.16

- The aspect is refdef's `Aspect` (stored model schema 31); rebuild stored releases.
- A fed end always stands at its last stand, so a refused slot no longer drops a conductor and no connection is missing on the drawing.
- A card keeps only the pieces of a cut column that meet its pins, so no row passes the page. Drawn tags and arrows are the box of their own text.
- A reference marker whose lead would cross a symbol body is not placed there. `WIDER_THAN_PAGE` now names splitting the device or paper A2 as the fix.

## New in 0.23.15

- A lost conductor lays no trunk, so the three pair-return `CONNECTION_NOT_DRAWN` findings of 0.23.14 are gone.

## New in 0.23.14

- A transformer box, or any symbol whose pins share one chain, no longer fails layout with a cycle error (`PLACEMENT_PROBLEM`).
- Known issue: three pair-return `CONNECTION_NOT_DRAWN` findings are not fixed yet. 0.23.15 fixes them.

## New in 0.23.13

- The by-others frame prints no "by others" text by default. A corner text option comes later.

## New in 0.23.12

- A part's function may state `box_side = "top"` or `"bottom"`, and every pin of it keeps that side. The stored model schema is 29; rebuild stored releases.
- A part chooses the transformer-box symbol, a transformer sign in the psu box, through its `symbol`.
- The fan page draws the wires of an overload's poles; they stay separate drawn nets.
- Known issue KI-874: a starter's side tap is not fixed yet.

## New in 0.23.11

- `hide_pe` leaves out every conductor on the PE net, however it is joined, and every unflagged PE terminal it reaches (the lists keep them). An earth-joined PE strip that is no declared rail no longer raises a false `CONNECTION_NOT_DRAWN` ERROR.

## New in 0.23.10

- A lost link's net keeps one tag lane with a pin on every end, so the layout CoreError that this case raised is gone (KI-777, KI-838 and KI-642 closed).
- A pole's two pins are consecutive on its lane (KI-837 closed).
- External roots are framed with the dashed by-others outline.

## New in 0.23.9

- 0.23.9 was tagged but not published. 0.23.10 carries its content: read the 0.23.10 section for the `poles` rename and the layout fixes.

## New in 0.23.8

- A page cut by height gives each lane it holds one head and one foot, which removes a crash in the join step (KI-836).
- A check now verifies that every drawn reference reads back to its target.
- A poles link rule from elecdef 0.7.0 applies: a link that joins a line pin and a load pin is a set of poles.
- Known issue KI-777: still open, see 0.23.7.

## New in 0.23.7

- The 0.23.5 change to page cutting is withdrawn, because it moved the layout error of KI-777 to a later step. Drawings return to their 0.23.4 form.
- Known issue KI-777: a layout CoreError can occur on the net of a lost link. It is fixed in 0.23.10.

## New in 0.23.6

- With `"ring_out"` in `[export] reports`, `fr.write` writes one ring-out sheet for every PDF document that has drawings, not only for each unit. `ring_out_skip` leaves named document presets without a sheet. See `settings.md`.
- Known issue KI-777: see 0.23.7.

## New in 0.23.5

- A ring-out core row's mm2 is its cable's gauge, read from the cable list row.
- A page cut reads the placed row measure. This is withdrawn in 0.23.7.
- Known issue KI-777: see 0.23.7.

## New in 0.23.4

- A set whose layout refused returns its pages and rows, so drawn checks can run on it. `fr.write` still refuses.
- A new export kind `ring_out` writes a ring-out sheet for each unit document. It is off by default.
- A page routed again with equal inputs is reused, which speeds up large builds (KI-815 closed).
- Known issue KI-777: see 0.23.7.

## New in 0.23.1

- A PLC channel's signal name and description print in the PLC list only, never at the pins. The pins draw as in 0.23.0. For `.plc(..., description=)` see `moving-to-0.22.md`, New in 0.23.1.

## New in 0.23.0

- By-others outlines: `unit-outline-by-others` draws a unit that others supply as a dashed outline, and `connector-head` is the symbol for a connector head. Both are `electrical_symbols` symbols.
- `WIDER_THAN_PAGE` and `PAGE_OVERFLOW` name the drawing set, the PDF page, the row and its devices, so you can find the overflow.
- A two-pole switch with a pin turned to the far side draws it as a cross-link; before, a second lane could claim the pin.
