# G01-CONNECTED

The drawing rule G01-CONNECTED and its detail rules.

## G01-CONNECTED

**Applies to:** every finished drawing

Read from the finished pages with no model, the ports of one net lie in one drawn piece and no piece holds two nets; every function and terminal is drawn where it is wired. Every wire, symbol and mark stands for a thing the engineer declared; a drawing states nothing else.

## WHERE-WIRED

**Applies to:** every function, net, page

Drawn where wired; a copy per conductor; the unwired listed; one page one wire per conductor, never one for ends no conductor joins (a turn-back is LEAD-STRAIGHT), a cut, a row wrap, a body between the ends and a wire with no path each a reference pair (REFERENCE-PAIR), out a stub; a terminal wired into several sets of its document is drawn in each, a copy per set; each set stubs the ends it holds whose far end lies outside the sets joined to it; a net with every end inside the joined sets joins through each copy's where-text; no stub (`placement_sets._joined`); a set draws as one net only the pieces it joins itself; a cross-document end keeps its stub; placement ranks first. A parallel element stands beside the column it shares both nets with, joined by short horizontals; `beside=` only overrides which host. A terminal is drawn at its wire, never a reference: there is never a reason to place a reference instead of a terminal symbol (layout-0216).

## DRAWN-NETLIST

**Applies to:** every net of a finished drawing

Read from the drawing alone, the ports of one net lie in one drawn piece (wires, dots, a bundle trunk, a link group's sides, a reference pair, the pages of a copied hub, a bridge in the terminal table), and no piece holds two nets. A marker joins its piece to another piece; it never joins the ports of one piece to each other. A hub copied onto another page is one device drawn on both, so the copy joins that page to the hub's, keyed on its copy's where-text. A terminal is one point on the page; its inner and outer side print in the terminal list.

## LEFT-OUT-LISTED

**Applies to:** every function, terminal or lane wire the pages leave out

What the pages leave out is listed, and named in a Finding that names the fix when its absence loses information. A function on no net is FUNCTION_NOT_WIRED and a lane pair that gets no wire is LANE_WIRE_DROPPED. A whole device on no net is a WARNING; a spare contact or terminal of a wired device is an INFO or nothing. A terminal no conductor reaches in any set is spare: the terminal table lists it, it is not drawn, and one INFO finding per document (SPARE_TERMINALS) names the count and the strips. A terminal a conductor of another set reaches is drawn where it is wired, a copy per set, with the cut's reference pair (WHERE-WIRED); its net is never dropped for it (no NET_CUT_BY_SET). A function declared `unused=` is listed as spare (SPARE_FUNCTIONS, INFO) whatever its item's wiring. A boundary function of a unit built alone is no loose function; it is drawn with open pins, except that one declared `unused=` stays a spare function and an unwired interface strip terminal is a spare terminal.

## DRAWING-SUBJECT

**Applies to:** every drawn symbol and every owned text

Every drawn symbol and every owned text maps to its subject function through fransys_el.drawn_subjects; a free text has none.

## NET-DECLARED

**Applies to:** every declared net

A declared net states intent: wires, links or a board realise it, otherwise NODE_UNREALISED warns; it never joins physical_nets.

## CORE-ACCOUNT

**Applies to:** every directed conductor end of a problem, after the core's last round

Each directed end (near, far) is in exactly one state. DRAWN: a wire joins its two pins, read from the router's pieces (`PageRoutes.pieces`: the pins each connected piece of a page's wires reaches) and the ports one symbol node ties. NAMED: not drawn, and the piece of its near pin holds a pin that a placed marker, an anchor, a fan lane or a join stands at or for. An end in neither state, or in both (a wire and a stub that names it, or two stubs), raises CONNECTION_NOT_ACCOUNTED, an ERROR (CL1 postcondition). A net the router draws no wire for is flagged or given its fallback, never silent.

## BOX-CONTACT

**Applies to:** every box device that also has a contact function

The box keeps its box-drawn functions (inputs on top, output below); the contact stands in the circuit it switches, labelled with the device tag and the box's position.

## DRAWN-LEDGER

**Applies to:** every conductor end and every function symbol of a drawing

The model lists what a drawing must show, and each item is drawn, carried by a named reason, or an ERROR.

## SAME-PAGE-BLACK-BOX-WIRE

**Applies to:** every black-box unit on the page of a device it is wired to

A unit's black box and a device on the same page are joined by a drawn wire; arrows and stubs only for an end on another page.

## LONE-PIN-NO-NET

**Applies to:** every pin with no second end

A pin with no second end is no net and gives no drawn net or Skipped; the unwired function of such a pin is listed by its own warning.

## SKIPPED-REASONS

**Applies to:** every function or net the drawing skips

Each skipped function or net gets one finding by its reason: a function with no symbol and a net under two drawn pins are errors, an unwired function is a warning, a region that is not series and parallel is a note; a skipped the model does not hold is refused.

## SUPPLY-ONE-MEANING

**Applies to:** every declared supply

A supply name means one supply: declarations of one name that differ in current or rails are SUPPLY_DIFFERS (ERROR), naming the differing fields. A potential belongs to one supply: a potential that is a rail of supplies of more than one name is POTENTIAL_IN_TWO_SUPPLIES (ERROR), reported once. Both are contradictions in what the engineer wrote; neither checks a voltage against a device.

## NODE-POTENTIAL-CONFLICT

**Applies to:** every physical net

A physical net that joins declared rails of two potentials is NODE_POTENTIAL_CONFLICT (ERROR) naming the rails: the drawing would show one net at two potentials.

## AUTHOR-STRIP-RUNS

**Applies to:** every terminal strip and run

A terminal takes the group block open when it is first used; with none open it stays unplaced. A run labelled exactly PE takes the strip's pe= part, and raises without one.

## AUTHOR-PIN-SIDE

**Applies to:** every terminal a wire or series names

A terminal of an ordinary strip lands on its inner side; a terminal of a nested unit's strip, named from a design that holds the unit, lands on its outer side. A bridge sits on a terminal's inner port, or on the only port of a part-less external terminal.

## AUTHOR-CABLE-CORES

**Applies to:** every cable core the engineer leaves unwired

spare() marks every conductor core not wired or marked so far, never a screen; spare(core, at=pin) parks one core on a pin. A protective core lands on the PE port of each neighbour that has one: a load's PE port takes the far end, the strip's next free PE terminal the near end. With a PE port on one side only, the core opens on that side and the pin is earthed; with none, the core is spare.
