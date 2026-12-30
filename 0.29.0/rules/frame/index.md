# FRAME

The drawing rule FRAME and its detail rules.

## FRAME

**Applies to:** every frame

A frame encloses exactly what is physically inside it, and frames on circuit pages nest as places nest. A wire crosses a frame line; a non-member never stands inside.

## UNIT-OUTLINE

**Applies to:** a nested unit drawn on its parent unit's page (nested only; a place or top-level page gets a frame of a unit only for a touching pair), and an external root (by others) drawn on a page with no unit above it, which is a unit outline of that root

A unit drawn on a page that is not the page's unit stands inside a dash-dot frame with its title along the top, at the left unless a wire crosses it there, then as far left as is clear of wires, the frame widened to hold it; with no such place the frame's edge at the title moves out until the title stands past the wires with the label gap to them on both sides (the top rises; under a mating top edge the bottom edge sinks); where the top has no such spot either, the title stands at the frame's foot, the bottom edge sunk past what stands there, and with no spot at the foot, or in a frame with a mating edge, it stays on its wire. The title is its instance designation as the page's device tags read it, then its label and revision (`-U1 demo-board rev 1`), then the number of the document that draws it in full, if it has one. An external root (by others) stands in the same frame drawn solid with no title by default (a consumer corner text is planned), one frame per outermost root; every unit run is labelled; a by-others run carries no label by default; its symbols are framed on a page with no unit above it, never on a nested unit's own page. The frame holds only that unit's devices. Wires cross it: a member's wire and stub marker may cross its unit's frame line; a non-member never sits inside it. No symbol, text or marker touches its line. No wire runs along it; a wire may cross it. A line a wire would run along moves out to the first free grid line. A frame with no free line is drawn as one frame per height its members stand at, where that frees it. A unit drawn in parts on one row draws one frame per run of members. A box joins a run of its unit's frame only while the frame as drawn, its mating edge included, holds no non-member and no member of another run, and its line runs on no member that does not touch there. The label keeps its title's whole width, so no symbol, text or marker sits under the title and the frame is at least as wide as it. A unit's members stand in one row of a page when one row holds them; else it draws one frame per row, and OUTLINE_SPLIT names the fix where no row holds them. Where a pair touches (MATE-TOUCHING), the frame's edge on the mating side is the shared edge: it carries no title, which stands on the far side, and the plug may meet it.
