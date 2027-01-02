# injection-box: changes from 1.2 to 1.3

Interface 1 → 2.

## Items

- Renamed `-X1` → `=PWR-X1`.
- Renamed `-X2` → `=PWR-X2`.
- Renamed `-X2:HE2-:1` → `=PWR-X2:HE2-:1`.
- Renamed `-X2:TC1+:1` → `=PWR-X2:TC1+:1`.
- Renamed `-X2:TC1-:1` → `=PWR-X2:TC1-:1`.
- Renamed `-X2:TC2+:1` → `=PWR-X2:TC2+:1`.
- Renamed `-X2:TC2-:1` → `=PWR-X2:TC2-:1`.
- Renamed `-X3` → `=PWR-X3`.

## Boundary

- Renamed `-X2:HE2-:1:terminal` → `=PWR-X2:HE2-:1:terminal`.
- Renamed `-X2:TC1+:1:terminal` → `=PWR-X2:TC1+:1:terminal`.
- Renamed `-X2:TC1-:1:terminal` → `=PWR-X2:TC1-:1:terminal`.
- Renamed `-X2:TC2+:1:terminal` → `=PWR-X2:TC2+:1:terminal`.
- Renamed `-X2:TC2-:1:terminal` → `=PWR-X2:TC2-:1:terminal`.

## Conductors

- Removed between `-X3:L:2` and `=PWR-S1:1`.
- Removed between `-X3:SW:1` and `=PWR-S1:2`.
- Added between `=PWR-S1:1` and `=PWR-X3:L:2`.
- Added between `=PWR-S1:2` and `=PWR-X3:SW:1`.