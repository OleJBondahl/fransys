# ONCE

The drawing rule ONCE and its detail rules.

## ONCE

**Applies to:** every text

A text omits what its frame, page, title block or the cell above already says.

## PAGE-TITLE

**Applies to:** every page title

A page title joins the entries of the groups drawn on the page, a nested unit by its title, in authored order; then first to last when one unit; then the lead and n more; the frame prints the first that fits. A terminal copy adds no group (fransys_layout.core.cut:_drawn_groups, layout-0605); a unit drawn as a black box adds no entry. A strip terminal names its group on a page only if the set draws no symbol of that group that is homed in it and is no strip terminal; a page where no symbol would name a group takes the groups of all of them. A group's title prints on its first page of the set only; each later page prints it as `continued_heading`.

## SCOPE-CELL-FULL-PATH

**Applies to:** every sub-place page's title block

The Scope cell of a sub-place page prints the place's full path (+R+S1), one derive function; the tags on the page stay short (-H1).

## STRIP-TAG-ONCE

**Applies to:** every run of terminals of one strip in one row of one column

A run of terminals of one strip, in one row of one column, prints the strip designation once above it (-X1) and a point text on each terminal (L1:1 L2:1 L3:1). A run holds terminals side by side at the symbols' own pitch; a terminal alone in its run, or a gap from its neighbour, prints the full form (-X1:L2:1) and no strip tag. Bridges show in the terminal table only.

## VALUE-TEXT

**Applies to:** every component tag

A part's value (Part.value, a part-file key, default empty) prints as the tag slot's second line under the designation; no value slot. A symbol drawn as a generic box (a connector included) prints, each left out when empty: the designation, the item's `description=` (never the part's description), the interface name when it differs from the designation's last-level text, the MPN when every function of the item is a connector, the value (`boxed`, passed by el from the pick key)
