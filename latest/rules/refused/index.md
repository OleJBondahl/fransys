# REFUSED

The drawing rule REFUSED and its detail rules.

## REFUSED

**Applies to:** every build

What Fransys cannot show truthfully stops the build with an ERROR and a fix text, and nothing is written: harness lines, a connected screen, a board sharing its unit, a terminal with more than two pins, another sheet format, a device fed by two units.

## FED-DEVICE-ONE-UNIT

**Applies to:** every device fed by the strips of units

A device fed by two units is refused (FED_DEVICE_NOT_PRINTED), because its printed home would be ambiguous; feed it from one unit only.
