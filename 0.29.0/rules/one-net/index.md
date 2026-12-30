# ONE-NET

The drawing rule ONE-NET and its detail rules.

## ONE-NET

**Applies to:** every net and supply

A net with several names prints every name, in natural order. Fransys judges neither names nor potentials.

## NET-DECLARED

**Applies to:** every declared net

A declared net states intent: wires, links or a board realise it, otherwise NODE_UNREALISED warns; it never joins physical_nets.

## NET-NAMES-ALL-PRINTED

**Applies to:** every connector table pin and board netlist net

A conductor joining several declared nets prints every name, in natural order; no declared net name vanishes. A board netlist net prints its earth names too; a bond to PE adds no earth name to another pin's row in a connector table.
