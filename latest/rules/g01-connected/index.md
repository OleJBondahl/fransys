# G01-CONNECTED

The drawing rule G01-CONNECTED and its detail rules.

## G01-CONNECTED

**Applies to:** every finished drawing

Read from the finished pages with no model, the ports of one net lie in one drawn piece and no piece holds two nets; every function and terminal is drawn where it is wired, and what the pages leave out is listed, and named in a Finding when its absence loses information.

## WHERE-WIRED

**Applies to:** every function, net, page

Drawn where wired; a copy per conductor; the unwired listed; one page one wire per conductor, never one for ends no conductor joins (a turn-back is NO-180-ROUTE), a cut a reference pair (except ROW-WRAP and CROSS-HALF-TAGS), a wire with no path a reference pair (ROUTE-FALLBACK-REFERENCE), out a stub; a terminal wired into several sets of its document is drawn in each, a copy per set; each set stubs the ends it holds whose far end lies outside the sets joined to it; a net with every end inside the joined sets joins through each copy's where-text; no stub (`placement_sets._joined`); a set draws as one net only the pieces it joins itself; a cross-document end keeps its stub; placement ranks first. A parallel element stands beside the column it shares both nets with, joined by short horizontals; `beside=` only overrides which host. A terminal is drawn at its wire, never a reference: there is never a reason to place a refrence instead of a terminal symbol (layout-0216).

## DRAWN-NETLIST

**Applies to:** every net of a finished drawing

Read from the drawing alone, the ports of one net lie in one drawn piece (wires, dots, a bundle trunk, a link group's sides, a reference pair, the pages of a copied hub, a bridge in the terminal table), and no piece holds two nets. A marker joins its piece to another piece; it never joins the ports of one piece to each other. A hub copied onto another page is one device drawn on both, so the copy joins that page to the hub's, keyed on its copy's where-text.

## SPARE-TERMINALS

**Applies to:** every terminal no conductor of any set reaches: a spare terminal, a bridged terminal with no wire

A terminal no conductor reaches in any set is spare: the terminal table lists it, it is not drawn, and one INFO finding per document names the count and the strips. A terminal a conductor of another set reaches is drawn where it is wired, a copy per set, with the cut's reference pair (WHERE-WIRED); its net is never dropped for it (no NET_CUT_BY_SET). Severity of an unwired thing: a whole device on no net is a WARNING (NO-SILENT-DROP); a spare contact or terminal of a wired device is an INFO or nothing.

## NO-SILENT-DROP

**Applies to:** every function or lane wire the page leaves out

A thing the drawing leaves out is a Finding that names it and the fix: a function on no net (FUNCTION_NOT_WIRED, from el) and a lane pair that gets no wire (LANE_WIRE_DROPPED). A whole device on no net is a WARNING; a spare contact or terminal of a wired device is no finding of this row (SPARE-TERMINALS), and a function declared `unused=` is a spare function (SPARE_FUNCTIONS, INFO) whatever its item's wiring. A boundary function of a unit built alone is no loose function; it is drawn with open pins, except that one declared `unused=` stays a spare function (SPARE_FUNCTIONS, INFO) and an unwired interface strip terminal is a spare terminal (SPARE-TERMINALS).

## DRAWING-SUBJECT

**Applies to:** every drawn symbol and every owned text

Every drawn symbol and every owned text maps to its subject function through fransys_el.drawn_subjects; a free text has none.

## NET-DECLARED

**Applies to:** every declared net

A declared net states intent: wires, links or a board realise it, otherwise NET_UNREALISED warns; it never joins physical_nets.

## MATE-REFERENCE

**Applies to:** every mate whose halves stand in no common drawing

A mate whose halves stand in no common drawing draws an OFF stub at each mated pin that is drawn, standing at the pin's mating face, off its wire, naming the partner pin; no ink runs between the pins. A flag step holds the measured ink of what stands in it; a hung stub's room is where it hangs.

## ROUTE-FALLBACK-REFERENCE

**Applies to:** every connection of a drawing

Symbols are placed and pages split first; the wires are routed; every connection the router did not draw, a page crossing or a lost route alike, is drawn as a reference (a tag pair between two pins, a stub at a pin naming the far end) by the one reference planner with its room reserved; designations and texts come last. A lost route re-enters the routing as a fact and is planned in the next round. One INFO WIRE_AS_REFERENCE per fallback; no wire kind is a special case.

## CORE-ACCOUNT

**Applies to:** every directed conductor end of a problem, after the core's last round

Each directed end (near, far) is in exactly one state. DRAWN: a wire joins its two pins, read from the router's pieces (`PageRoutes.pieces`: the pins each connected piece of a page's wires reaches) and the ports one symbol node ties. NAMED: not drawn, and the piece of its near pin holds a pin that a placed marker, an anchor, a fan lane or a join stands at or for. An end in neither state, or in both (a wire and a stub that names it, or two stubs), raises CONNECTION_NOT_ACCOUNTED, a WARNING (CL1 postcondition). A net the router draws no wire for is flagged or given its fallback, never silent.

## DRAWN-LEDGER

**Applies to:** every conductor end and every function symbol of a drawing

The model lists what a drawing must show, and each item is drawn, carried by a named reason, or an ERROR.
