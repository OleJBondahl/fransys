# WORDS

The drawing rule WORDS and its detail rules.

## WORDS

**Applies to:** every word, letter code and designation

Every word, letter code and designation is the IEC one and is the same on the drawing and in every list. Orders a reader sees are natural unless authored.

## IEC-WORDS

**Applies to:** every printed page, list or column heading

A printed page, list or column heading uses the IEC term for its concept, with its source in the decision record.

## TEXT-FORMS

**Applies to:** every printed text and sequence

One derive function per text and order; shortest unique form; one symbol one designation; reference and stub forms. A path prints its labels with sigils ("+R+S1"); a lone label prints bare ("C1"). On a page of no unit, a name that items at two or more places share prints an item of a unit behind its place path ("+ER+C1-X2:2").

## DESIGNATION-SCHEME

**Applies to:** every item, pin, terminal point

IEC 81346-2 class table; U, J, X; printed pin names; numbering per code in the unit, from [designation] number_start (rack and child-cable members: WORDS); feeder numbers shared; the drawn label and every list print the same text, scoped to the document's unit (the project root in the top-level set); a product designation with a location is unique plant-wide; a designation number prints no leading zero (K01 prints K1). A pin of an item with two or more connector functions prints -U2-X1:1 (connector label = [function.connector].marking, else the function name); one connector stays -J1:1. A part item with no function and no authored tag, whose parent is a part item and not a board, prints its parent's designation and is left unnumbered (a fuse link in -F11 reads -F11). A list end prints the pin's marking when it is non-empty and unique among the ports under its printed prefix (`-U2-J3`, `connector_designation`), else the pin's name (derive.port_marking list_end); a drawing prints the marking, else the name. A port that names a connector pin (`connector = "j3.1"`) prints under that connector as that pin, and is counted once under the connector's own port of that name (`derive.designation_connector.port_connector`). Every reader of whether a header pin is wired reads the whole pin (`derive.facts.same_pin.same_pin`: its own port, each that names it and its `joins` partner): the connector list's far ends and net, the PLC list's far ends and pin (the port that carries the wire), the spare and not-wired findings, `unused=`, and the drawing's power symbols and joints. An item made inside a group, a terminal strip like a device, prints that group as its function aspect.

## SIZE-TEXT

**Applies to:** every printed cross section

A cross section prints as the kernel's decimal_text, no trailing zero and no exponent ('1.5 mm²', '10'), in the drawing, every list and the CSV
