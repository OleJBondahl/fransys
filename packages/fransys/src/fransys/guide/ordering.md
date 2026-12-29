# How lists are ordered

> Offline copy. Read the official docs for your version at https://fransys.bondahl.no/X.Y.Z/ (X.Y.Z is `fransys.__version__`), or https://fransys.bondahl.no/X.Y.Z/llms.txt. Use this copy only offline.

Every list a reader sees follows one order. A rule that fixes an order (page flow, authored order, a numbering record, electrical rank) comes first. Where it leaves a place open, a sequence sorts by the ladder, rung by rung:

1. **L0.** A thing with a designation, then one without.
2. **L1.** The printed designation, in natural order (`-K2` before `-K10`). A pin, port, terminal or function uses its holder's designation.
3. **L2.** The thing's own short printed text, in natural order: a pin marking, a net name. A terminal runs by its group, then its index.
4. **L3.** The authoring key, in natural order part by part. No id decides an order.

Digits come before letters in a natural order: `1, 2, 10, A1`. A device's functions run by their least pin marking; no contact rank puts them last. Named and unnamed nets run together by the name each prints.

A wire's two ends run in ladder order, the lower designation first; a terminal end does not come first. A BOM line sorts by its first printed designation, then by its MPN, release and part key.

A script that needs an order reads the rows in the order a row gives them, so it keeps no second order.

| name | what it orders |
|---|---|
| `NaturalKey` | a printed text, digit runs by value |
| `bom_sort_key` | one item within a BOM line's designations |
| `box_lead` | a generic box group's lead: the candidate of the lowest key |
| `change_key` | a baseline diff row: subject, then field |
| `cores_in_lane_order` | a line's conductors: core index, then the ladder |
| `deepest_node` | the deepest of some nodes, the larger node on a tie |
| `designation_key` | an item by its printed designation (L1) |
| `drawn_on_page` | a page's records: top-down, left to right, then designation |
| `finding_order_key` | one finding within its code |
| `findings_in_order` | findings: key, then message |
| `first_seen` | values without repeats, each where it first appears |
| `function_order_text` | a function: its item's designation, name and key |
| `functions_by_authoring_key` | functions by authoring key, before numbering |
| `functions_in_order` | functions or a pin view's ports |
| `in_designation_order` | items by natural designation, then authoring key |
| `in_place_order` | things by place: top-down, left to right |
| `ladder_key` | any item, port, function, net or conductor (L0 to L3) |
| `location_key` | a `+` location by its label |
| `locations_in_order` | locations of a unit's drawing sets |
| `natural_key` | a printed text in natural order |
| `order_hint_key` | an authored order hint by its authoring key |
| `parallel_order` | a parallel group's ports: one place together, then designation |
| `pin_rungs` | a pin's L2 and L3: marking, then authoring key |
| `placement_key` | a placement: drawing set, page, frame cell |
| `plc_channel_key` | a PLC channel in the PLC list |
| `plc_channel_tie` | a channel within its module |
| `plc_module_key` | a PLC module in its rack |
| `plc_module_ranks` | each PLC module's place over every rack |
| `plc_rack_key` | a PLC rack, like a module |
| `plc_racks` | the racks, the items with a PLC module child |
| `port_designation_key` | a port by its printed designation |
| `port_tie_key` | a port: designation, internal side first, name, authoring key |
| `reading_ranks` | keys by their `(y, x)` place |
| `series_part_key` | a part of a parallel by its first symbol key |
| `stub_far_order` | a reference's far ends |
| `terminal_first` | a wire's ends with its first terminal end moved to the front |
| `throw_key` | a throw at its common, by marking |
| `unit_designation_key` | a unit by its instance designation |
| `units_in_order` | units as their drawing sets follow |

## Related

- [Rows, columns and printed texts](reading-rows.md): the order keys a script can call.
