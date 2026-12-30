# MEASURED

The drawing rule MEASURED and its detail rules.

## MEASURED

**Applies to:** every symbol, reference and text

Every symbol and reference asks for and takes the room of its ink and given text, by one measure. No room is held for a text or mark that is not drawn. A where-text's room is measured with two page digits.

## ROOM-BY-MODEL

**Applies to:** every text room

The room kept for a text is that of its widest form in any document. It does not depend on which documents are declared. The box drawn is that of the printed text, and of the lanes it reaches over, inside that room.

## REF-BOX-OWN-LENGTH

**Applies to:** every reference marker box

A reference box is as long as its own text needs, never as long as a worst case no tag prints. The widest line a layout reserves for a tag leads with no document scope, since every end of a reference stands in one set that one document prints. A tag's box is the box of the lines it prints, its count from the reference's other ends (every target distinct, so never undercounted), measured as the marker is stood in the routing loop; each line is as long as the widest line the layout reserves for a tag (KI ANNEX-TEXT-LENGTH).

## OPTION-FIELDS

**Applies to:** every page, column, label and reference marker

The layout core names no turn, corner or view of its own: the caller passes them as option values. A blocked label may move up to the passed number of standing labels, each once to a free place, before the pages are cut again. A designation takes the first free corner of its symbol in the passed order, top left by default. A marker's box turns to face the side of its pin by the passed turn for each side. Pieces that a cut leaves apart and that must join stand as references, not announced as a lost path.

## TEXT-BOX-MEASURED

**Applies to:** every slot that carries text

A slot's box is measured from its text by symdef (measure), read once in the layout symdef layer; the measured box is the obstacle: placement reserves it, and OVERLAP and OUT_OF_PAGE see its ink. A longer text widens its box and is never refused; no fixed-width slot box and no overflow finding. `slot_ink` is the slot text's ink (`symbols.ink_boxes`), not its measured room. Room is the measured size of what is drawn; no room is reserved for a text or mark that is not drawn. Where a text follows placement, a place-measure-replace loop solves it, and a loop that does not settle is an ERROR. Until MEASURE-LOOP these still reserve: where_room, the block's reserved room, the arrow's reserved height, the anchored symbol's straight-pose box.

## ARROW-MARKER-WIDEST

**Applies to:** every marker box at a pin

An arrow marker reserves the widest line the pages can print, and a tag reserves each of its lines at that width; a stub or copy marker reserves the box of its own text at its pin, or the plain marker's box (until MEASURE-LOOP: this breaks TEXT-BOX-MEASURED).
