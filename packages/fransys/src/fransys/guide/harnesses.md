# Harnesses

> Offline copy. Read the official docs for your version at https://olejbondahl.github.io/fransys/X.Y.Z/ (X.Y.Z is `fransys.__version__`), or https://olejbondahl.github.io/fransys/X.Y.Z/llms.txt. Use this copy only offline.

This page covers harnesses. A harness is refused for now: `d.harness` stops with `MATES_DISABLED`, an ERROR, as a cable screen stops with `SCREEN_DISABLED`. `authoring.md` states the rule: a mate inside one drawing, a function on two mates and a harness line are refused for now. A mate between two drawings is allowed. Draw the link as a cable or wires, as `authoring.md` shows.

## Add crimp contacts

`d.device("P1", "DEMO-HSG-4M", contacts="DEMO-CRIMP-M")` fits that contact part in every
used pin of a connector item: a plug, a housing, or any part with a connector function.
A mapping gives mixed contacts: `contacts={"1": "DEMO-CRIMP-M", "2": "DEMO-CRIMP-F"}`.

A used pin is one where a wire or a core lands. The BOM gets one line per contact part. Its count is
the used pins, and its designations are the housings, so one more wire adds one contact.
`contacts=` on a part with no connector function, an unknown pin name or an unknown part raises
`AuthorError`, and the call adds nothing. The contact part is a part file with no function.

## Read a harness line's texts

These functions read a harness line's texts from a model. Harness lines are refused for now, so they apply once the refusal lifts.

A cable or harness draws as a harness line when its line carries two or more conductors, cores and single wires together. A cable on a
harness answers for its harness. Read the conductors from `fr.derive.conductors`.

`fransys.derive.harness_line_ends(model, subject)` returns one `HarnessLineEnd` per end of a harness or
cable line. It holds `branch` (the n of `-W13.n`), `plug` or `ports`, and the function `plug` mates.
Cable ends and single-wire ends merge into one order, plugs first by designation. Read the branch
number from it; never number ends yourself.

`fr.derive.line_designation(model, harness, branch)` prints `-W13` between two ends and `-W13.n` on a branch of
three or more. A leaving line prints one stub, `-W3 → +EXT-M1 p2:4A`: the line designation, then each far device with where it is drawn in the same drawing set. A one-conductor cable keeps the per-core form.
A schematic page prints no wire label but a harness line's designation (`-W13`), with one leg per wire
where no plug stands. `line_designation` takes the `unit` of the document that
prints it: on a unit's own document no text names that unit's tag.

