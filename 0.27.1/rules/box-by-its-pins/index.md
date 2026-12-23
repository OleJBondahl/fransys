# BOX-BY-ITS-PINS

The drawing rule BOX-BY-ITS-PINS and its detail rules.

## BOX-BY-ITS-PINS

**Applies to:** every box wired to one function with more ports

A part stands next to the box pins it is wired to: under or over them at their x when it hangs on one box. A box hangs on a host of its own unit when all its wired far ends are on one function with strictly more ports (`derive.hangs_on`); equal counts never hang, and a box whose host hangs does not. It stands on its pins when both are boxes, it has no column, its pins are on one edge and its host pins on the other, the host pins rise in its marking order and the boxes of one host edge fit the page without interleaving; else it stands as a card. A host and its hung rows stand on one page, a row never mixing tiers.
