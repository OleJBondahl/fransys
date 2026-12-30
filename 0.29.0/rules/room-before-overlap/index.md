# ROOM-BEFORE-OVERLAP

The drawing rule ROOM-BEFORE-OVERLAP and its detail rules.

## ROOM-BEFORE-OVERLAP

**Applies to:** every ink on a page

No ink stands on ink. A thing with no free place follows one ladder that ends in an ERROR naming the thing and the action, never in a warning over unreadable ink.

## NARROW-VIEW

**Applies to:** every symbol that has a narrow view

A symbol with a narrow view that stands in a row wider than the page between its side margins is drawn in that view, the page laid out again, and it stays narrow.

## WIDEN-FLOORED

**Applies to:** every gap beside a blocked label

The gap beside a blocked label is widened to the label's width and the pages are cut again with it. Where that cut leaves a page over, or a row no pitch can hold, the pages are cut without it and the label stays blocked: a label never costs a page its fit.

## TEXT-HIDES-TEXT

**Applies to:** every pair of things on one page that each carry reader text: reference markers, texts, outline labels and slot strings

No two things that each carry reader text overlap with positive area; a marker's slot ink is the marker, and two reader-text slots of one symbol that overlap make a pair; a slot pair that is graphics, not reader text, stays OVERLAP. Counted as TEXT_HIDES_TEXT, one member per pair.

## DIAGRAM-CLEAR

**Applies to:** every block diagram and system overview view

On a block diagram or an overview view no two boxes, tabs or texts overlap; each line ends on its box or tab, crosses no other box, shares no track and passes through no label; a view the placer cannot fit is an ERROR, as G06 and G10, on a view.
