# ACCOUNTED

The drawing rule ACCOUNTED and its detail rules.

## ACCOUNTED

**Applies to:** every view

Every function, terminal and conductor of a view is drawn, listed with its reason, or an ERROR. Every WARNING names the action that removes it.

## PLACEMENT

**Applies to:** every drawn symbol and net end

The layout core places every symbol and net end it is given; nothing drawn is placed after the core, and the core names no electrical word.

## LEFT-OUT-LISTED

**Applies to:** every function, terminal or lane wire the pages leave out

What the pages leave out is listed, and named in a Finding that names the fix when its absence loses information. A function on no net is FUNCTION_NOT_WIRED and a lane pair that gets no wire is LANE_WIRE_DROPPED. A whole device on no net is a WARNING; a spare contact or terminal of a wired device is an INFO or nothing. A terminal no conductor reaches in any set is spare: the terminal table lists it, it is not drawn, and one INFO finding per document (SPARE_TERMINALS) names the count and the strips. A terminal a conductor of another set reaches is drawn where it is wired, a copy per set, with the cut's reference pair (WHERE-WIRED); its net is never dropped for it (no NET_CUT_BY_SET). A function declared `unused=` is listed as spare (SPARE_FUNCTIONS, INFO) whatever its item's wiring. A boundary function of a unit built alone is no loose function; it is drawn with open pins, except that one declared `unused=` stays a spare function and an unwired interface strip terminal is a spare terminal.

## CORE-ACCOUNT

**Applies to:** every directed conductor end of a problem, after the core's last round

Each directed end (near, far) is in exactly one state. DRAWN: a wire joins its two pins, read from the router's pieces (`PageRoutes.pieces`: the pins each connected piece of a page's wires reaches) and the ports one symbol node ties. NAMED: not drawn, and the piece of its near pin holds a pin that a placed marker, an anchor, a fan lane or a join stands at or for. An end in neither state, or in both (a wire and a stub that names it, or two stubs), raises CONNECTION_NOT_ACCOUNTED, an ERROR (CL1 postcondition). A net the router draws no wire for is flagged or given its fallback, never silent.

## DRAWN-LEDGER

**Applies to:** every conductor end and every function symbol of a drawing

The model lists what a drawing must show, and each item is drawn, carried by a named reason, or an ERROR.

## DOCUMENT-FINDINGS

**Applies to:** every document's page set

A document check names what is missing and what it covers: mixed sheet formats name each format with its pages; a drawing set with no drawing, a missing drawing key or a harness page with no cable is DOCUMENT_NO_DRAWINGS; a set of only black-box replicas, a system with no top-level cable and a list with no rows are not errors, and each page is left out.

## LONE-PIN-NO-NET

**Applies to:** every pin with no second end

A pin with no second end is no net and gives no drawn net or Skipped; the unwired function of such a pin is listed by its own warning.

## SKIPPED-REASONS

**Applies to:** every function or net the drawing skips

Each skipped function or net gets one finding by its reason: a function with no symbol and a net under two drawn pins are errors, an unwired function is a warning, a region that is not series and parallel is a note; a skipped the model does not hold is refused.
