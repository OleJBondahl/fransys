# Finding codes

> Offline copy. Read the official docs for your version at https://fransys.bondahl.no/X.Y.Z/ (X.Y.Z is `fransys.__version__`), or https://fransys.bondahl.no/X.Y.Z/llms.txt. Use this copy only offline.

Every code Fransys can emit, with severity, stage, who acts, meaning and fix, on eight pages by source.

A finding's message names each thing as the drawings print it. An item reads as its designation, a port as its port designation, a wire as its ends. A tagged unit reads as the word unit and its tags from the system level: `unit -U1`, nested `unit -U1-U2`. A unit with no tag reads as its name and revision alone, as its title block prints them. A thing with no printed text reads as its kind alone. A message never prints a `name=` key or an Id. A renamed key changes no message (decision overview-0003). DANGLING_WIRE_END, MISSING_JUNCTION_DOT, DOT_ON_CROSSING, WIRE_OVER_TERMINAL_TIP, WIRE_NOT_ORTHOGONAL and DRAWING_SHORTS_NODES at a dotless T name their page and unit (or the top-level drawings). They also name the ports at their point, else the ports of their wire's net. OVERLAP, TEXT_HIDES_TEXT, WIRE_OVER_REFERENCE, OUT_OF_PAGE, WHERE_TEXT_FAR and DRAWN_READ_INCOMPLETE name their page and unit.

"Who acts" is one of four. `consumer`: change your design as the fix says. `part author`: the part library's author fixes the part file as the fix says. `Fransys`: a defect in layout or an output, so send the smallest model that shows it. `note`: nothing is wrong.

Every `Finding` row carries its own `fix`: `<valid values>. Write: <corrected call>`, filled with that finding's names and values. A test reads `exc.findings` (from `BuildFailedError`) or `fr.check(result)` and finds the template: `<subject>` and `<other>` stand for the finding's first and second subject. `fr.report` and the `BuildFailedError` message print them filled with those subjects' names. A code no call clears starts with `No call clears this:`. The worked example is in `build.md`, under "write".

- [`findings-validators.md`](findings-validators.md): the model checks.
- [`findings-build.md`](findings-build.md): the build, `release` and the library load.
- [`findings-release.md`](findings-release.md): the build, `release`, `verify` and the baseline check.
- [`findings-render.md`](findings-render.md): layout, placement and the page.
- [`findings-wires.md`](findings-wires.md): the wires, junctions and power symbols the drawings show.
- [`findings-pdf.md`](findings-pdf.md): the PDF output.
- [`findings-kicad.md`](findings-kicad.md): the KiCad import.
- [`findings-parts.md`](findings-parts.md): the part-file lint.
