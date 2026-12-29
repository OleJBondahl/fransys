# FRAME

The drawing rule FRAME and its detail rules.

## FRAME

**Applies to:** every frame

A frame encloses exactly what is physically inside it, and frames on circuit pages nest as places nest. A wire crosses a frame line; a non-member never stands inside.

## UNIT-OUTLINE

**Applies to:** a nested unit drawn on its parent unit's page (nested only; a place or top-level page gets no frame of a unit), and an external root (by others) drawn on a page with no unit above it, which is a unit outline of that root

A unit drawn on a page that is not the page's unit stands inside a dash-dot frame with its title along the top, at the left unless a wire crosses it there, then as far left as is clear of wires, the frame widened to hold it; with no such place the frame's top is raised until the title stands above the wire: its instance designation, then its label and revision (`-U1 demo-board rev 1`). An external root (by others) stands in the same frame drawn solid with no title by default (a consumer corner text is planned), one frame per outermost root; every unit run is labelled; a by-others run carries no label by default; its symbols are framed on a page with no unit above it, never on a nested unit's own page. The frame holds only that unit's devices. Wires cross it: a member's wire and stub marker may cross its unit's frame line; a non-member never sits inside it. No symbol, text or marker touches its line. A unit drawn in parts on one row draws one frame per run of members, The label keeps its title's whole width, so no symbol, text or marker sits under the title and the frame is at least as wide as it. A unit's members stand in one row of a page when one row holds them; else it draws one frame per row, never two that overlap, and OUTLINE_SPLIT names the fix.
