# DXF-BLOCKS

The drawing rule DXF-BLOCKS and its detail rules.

## DXF-BLOCKS

**Applies to:** every page DXF a write puts in the output folder

With `[export] page_dxf`, `write` puts one `dxf/<document>-p<n>.dxf` for each schematic page of each document, made from that page's SVG. Every drawn element of the SVG is in it, and every text stands where the page prints it. Each symbol that holds a shape is an insert of the block of its shape, and the lines it owns are the insert's attributes. Without the switch the folder gets no DXF.
