# Gaps

Where this rebuild differs from the published sheet, or Fransys cannot draw it cleanly. Evidence:
`fr.check` at salt "-" gives 0 ERROR, 0 CONNECTION_NOT_DRAWN and 3 ALIGN_DROPPED WARNING. Salts a-e
were not run: `fr.build` has no salt argument in the public API. Row ids are TRACE.md's.

## Open

- **ALIGN_DROPPED (3 WARNING)**, pages 3 and 4 of "-U1-X2" and page 5 of "-U1-X3" of the box unit:
  layout dropped the row alignment of the strips' members because the stacks in their columns
  contradict it (the three heaters on the bridged run HE1+/HE1-). Page 4 of "-U1-X2" is new. The finding
  guide says no call clears it: a Fransys layout limit (KI-127). Action:
  none for the consumer; it goes away when layout fixes those entries. No wire is lost
  (CONNECTION_NOT_DRAWN 0).
- **FILL_UNDER_MIN (INFO)**: page 4 of "-U1-X2" is filled 6% (minimum 25%). Nothing is wrong here.
  It is a layout and looks matter, measured later (PAGE-FILL row).
- **DIAGRAM_LOOSE_WIRE (4 INFO)**: the four mains supply wires `-X0:L:1 -> -F1:1`,
  `-X0:N:1 -> -F1:3 N`, `-U1-X1:L:1 -> -F1:2` and `-U1-X1:N:1 -> -F1:N 4` are single wires with no
  cable. Action: a cable for the mains supply side is a later step. The heater and thermocouple
  wires are cables W1-W6 now, so DOCUMENT_NO_TOP_LEVEL_CABLES is gone.

## Safety gap (EP11)

Found while rebuilding. The source sheet shows no PE conductor and no fuse for the 230 V heaters,
which sit on a metal barrel. This rebuild stays faithful to the source and adds no PE. A real machine
needs a protective earth to the barrel and the heaters, and overcurrent protection per heater zone.
The only protection here is the added mains breaker -F1 (not on the sheet, A02) at the supply.
Action: the machine builder must add PE and protection before building it. This example is a drawing
exercise, not a build instruction.

## Not on the sheet, added (A01-A05)

- **A01-A03**: mains supply, breaker `-F1` and the interface strip `-X1`, so the box is a unit with
  an interface. The sheet has no PE conductor and no earth symbol: the box has none either.
- **A04-A05**: the cables W1-W6 are added as cables. The sheet draws plain wires; the parts are
  generic 2-core leads with no maker datasheet.
- **`via X2` / `via X3`**: a pin takes one conductor and a terminal point one, so each sheet wire
  that fans out is realised as wire, terminal, wire: W01-W04, W13, W14, W19 through the bridged runs
  of `-X3` (L, N, SW), and W03-W06, W15-W18 through the machine-side strip `-X2`. The net is the
  sheet's net; only the terminals are added.
- **Polarity guesses**: the sheet cannot tell the SSR input's + from -, so wires W07/W08 go 4 -> 3
  and W11/W12 go 5 -> 4 by the datasheet. The thermocouple sheet marks are wired 10 -> port 1 and
  9 -> port 2 (port 1 is chosen as the + side; the part states no polarity). SSR output left/right
  are ports 1 and 2 by position.

## Cut

Nothing is cut: every one of the 19 wires is drawn.
