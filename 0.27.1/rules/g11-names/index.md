# G11-NAMES

The drawing rule G11-NAMES and its detail rules.

## G11-NAMES

**Applies to:** every printed text and every order a reader sees

One function per text (designation, port, path, stub, marker, list end) and per order; the shortest unique form on a page; the same text on the drawing and in every list; a result never depends on id text. Rack modules are numbered flat (DI1, DI2); members of a device with a child cable read through (-W3-X1).

## RELEASE-PIN-SEEDING

**Applies to:** every build given a releases folder

With releases=, a build seeds assigned and reserved designations from the pins stored for the unit's release before numbering: a retired, gone or moved pin is reserved once per release however many instances share it, so its number is not reused; an item outside the unit or already tagged is skipped; without releases= nothing is seeded.

## TEXT-FORMS

**Applies to:** every printed text and sequence

One derive function per text and order; shortest unique form; one symbol one designation; reference and stub forms. A path prints its labels with sigils ("+R+S1"); a lone label prints bare ("C1").

## DESIGNATION-SCHEME

**Applies to:** every item, pin, terminal point

IEC 81346-2 class table; U, J, X; printed pin names; numbering per code in the unit, from [designation] number_start (rack and child-cable members: G11-NAMES); feeder numbers shared; the drawn label and every list print the same text, scoped to the document's unit (the project root in the top-level set); a product designation with a location is unique plant-wide; a designation number prints no leading zero (K01 prints K1). A pin of an item with two or more connector functions prints -U2-X1:1 (connector label = [function.connector].marking, else the function name); one connector stays -J1:1. A part item with no function and no authored tag, whose parent is a part item and not a board, prints its parent's designation and is left unnumbered (a fuse link in -F11 reads -F11). A list end prints the pin's marking when it is non-empty and unique among the ports under its printed prefix (`-U2-J3`, `connector_designation`), else the pin's name (derive.port_marking list_end); a drawing prints the marking, else the name. A port that names a connector pin (`connector = "j3.1"`) prints under that connector as that pin, and is counted once under the connector's own port of that name (`derive.designation_connector.port_connector`). Every reader of whether a header pin is wired reads the whole pin (`derive.facts.same_pin.same_pin`: its own port, each that names it and its `joins` partner): the connector list's far ends and net, the PLC list's far ends and pin (the port that carries the wire), the spare and not-wired findings, `unused=`, and the drawing's power symbols and joints.

## NUMBER-SORT

**Applies to:** every order a reader sees and every drawn element

Every order a reader sees has one home key in `fransys_model.derive.order`; no id, which follows the instance path, decides it. A page draws its symbols, wires and texts top-down, left to right, a tie in the order the layout gave them. Where nothing else decides an order, designations sort alphabetical and numerical (natural).

## RANK-INVARIANCE

**Applies to:** every tie the layout core decides

A general technique's result (cut points, whether a net routes, which pin a reference names) is a function of the ranks and costs it is passed, never of id text. Two inputs that differ only in id text give the same drawing, up to the ids.

## SCOPE-CELL-FULL-PATH

**Applies to:** every sub-place page's title block

The Scope cell of a sub-place page prints the place's full path (+R+S1), one derive function; the tags on the page stay short (-H1).

## AUTHOR-DEVICE-PART

**Applies to:** every device and item the engineer adds

A part argument is an MPN string, else a part class's mpn, else its key. A device with no part is an external box: it needs a tag, external=True and terminals=, and a part takes no terminals=.
