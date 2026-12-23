# Upgrade to 0.27

> Offline copy. Read the official docs for your version at https://fransys.bondahl.no/X.Y.Z/ (X.Y.Z is `fransys.__version__`), or https://fransys.bondahl.no/X.Y.Z/llms.txt. Use this copy only offline.

This page lists what 0.27.0 changes. Lines marked BREAKING need a change on your side.

## New in 0.27.2

Two pins of one device wired in series across a relay break contact no longer leave the drawing set without a page (PLACEMENT_PROBLEM).

## New in 0.27.1

Four long references under a mating connector no longer make a row too tall for the page (PAGE_OVERFLOW).

## New in 0.27.0

- BREAKING: a connector draws as a box; `connector_pin_views` is gone, and `symbol` on a connector is refused.
- BREAKING: `box_joined_connectors`, `PinView` and the code `CONNECTOR_TERMINAL_NOT_ON_WIRE_SIDE` are removed.
- BREAKING: `ByDigest` is removed from `fransys_kernel` and `fransys_model.kernel`; the digest cache keys on the digest itself, so use `digest_cached`.
- Fixed: two pins that a reference pair already joins no longer also get a wire between them, running through both references.
- Fixed: naming a net with `node=` on a board that is its own unit no longer stops the page with a PLACEMENT_PROBLEM. A board trace is now only what no wire or link joins, so pages of such boards may be laid out differently.
- Added: `d.dc_supply(..., rail=fr.L_MINUS)` states that the supply's minus is L-: it draws the supply bar with its name (`L-` unless `names=`), not the ground symbol.
- Changed: where a design has two or more 0 V potentials, each ground symbol now prints its name. A design with one keeps the nameless symbol.
- Fixed: two DC supplies that both take the default minus name now say how to name them.
- Changed: `model.json` is `schema_version` 46 (a supply rail stores its stated `mark`); a version 45 file is refused.
- New: `[export] device_caption = true` prints more under each device's designation, on every symbol of the device. It prints the `description=` you wrote, then the part's value. Without a value it prints a rating: a protection's current, or a coil's or load's voltage. A rating prints only when every stated figure agrees. Off by default: no drawing or list changes. A model stored by an earlier build is refused: rebuild it (`SCHEMA_VERSION` 47).
- Fixed: on a net drawn as a tag pair, loads in parallel are no longer folded, so its reference stands at the right load. Only this case is fixed; check other references on parallel loads by hand.
- Fixed: a board header pin wired under any of its ports (its own, a role port with `connector =`, or the port it `joins`) now counts as wired everywhere. The PLC list shows its far end and the pin that carries the wire, no `FUNCTION_NOT_WIRED` or spare-function note names it, and `unused=` on it is an error.
- Fixed: two `fr.layout.keep_together` groups whose blocks lie between each other's no longer end the build with a `KeyError`. Both stand on one page when one page holds them together, and else the later one is split and reported with `KEEP_TOGETHER_SPLIT`.
- A generic box's pin markings are now kept off by the text stage. Its views list them, and they move with the pins the layout moves; the box itself is sized as before.
- A layout laid again for a missed marker place is no longer kept when it cannot draw a conductor the first one drew.
- Fixed: a fed bus could end a wire in mid-air on a page that holds none of its pins.
- The wire now runs through that page, and some drawing sets take fewer pages.
- Fixed: a supply with a long name beside another pin's text could lose the wire at a reference, and the build then refused the whole drawing set.
- New: `fr.mate` between two units is drawn. Each mated pin prints its partner pin as a reference. The connector list and `connectors.csv` have a new `mate` column, between `net` and `ends`.
- A mate inside one unit, on a connector with two mates or on a rail pin is still refused (`MATES_DISABLED`).
- New ERRORs: `MATE_NOT_CONNECTOR` and `MATE_PIN_MISSING`.
- Changed: a device's name stands clear of its own outline, 4 G beside its symbol and 1 G below it; strip terminal names stand as before. Most device names move on the drawings.
- Fixed: a terminal that was the only end of its net could be drawn with a wire looping round it from one of its ports to the other. No such conductor exists, and it is no longer drawn.
- The supply bar and the ground triangle are a quarter narrower, so two such symbols on neighbouring pins no longer touch; protective earth and earth keep their size. A touch between power symbols of different potentials is now an `OVERLAP` finding.
- Fixed: a cable screen connected at both ends was drawn as an ordinary wire; it is now refused with SCREEN_DISABLED, as a screen connected at one end is.
- Two-pole boxes wired in series stand in one column whatever the ends of the string are wired to.
- Fixed: a device's name could stand beside another device, so two names read swapped. A device's name now stands beside its own symbol, level with it; strip terminal names stand as before. Every device name moves on the drawings.
- Fixed: where a chain of wires crossed a page break, a reference could name the wrong device and one wire was missing, with no finding. This also happened in v0.26.1, on small designs too.
