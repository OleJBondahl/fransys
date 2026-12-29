# SAME-BYTES

The drawing rule SAME-BYTES and its detail rules.

## SAME-BYTES

**Applies to:** every output

One model gives the same bytes on every machine and in any order of input. Nothing drawn or listed depends on an internal id.

## NUMBER-SORT

**Applies to:** every order a reader sees and every drawn element

Every order a reader sees has one home key in `fransys_model.derive.order`; no id, which follows the instance path, decides it. A page draws its symbols, wires and texts top-down, left to right, a tie in the order the layout gave them. Where nothing else decides an order, designations sort alphabetical and numerical (natural).

## RANK-INVARIANCE

**Applies to:** every tie the layout core decides

A general technique's result (cut points, whether a net routes, which pin a reference names) is a function of the ranks and costs it is passed, never of id text. Two inputs that differ only in id text give the same drawing, up to the ids.
