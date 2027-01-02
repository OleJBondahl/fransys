# pump-cabinet: changes from 1.14 to 1.15

## Items

- Renamed `-X2` → `=CTL-X2`.
- Renamed `-X1` → `=SUP-X1`.
- Renamed `-X4` → `=SUP-X4`.

## Conductors

- Removed between `-X1:L1:1` and `=SUP-Q1:1L1`.
- Removed between `-X1:L2:1` and `=SUP-Q1:3L2`.
- Removed between `-X1:L3:1` and `=SUP-Q1:5L3`.
- Removed between `-X1:N:1` and `=CTL-F1:3 N`.
- Removed between `-X2:24V:1` and `=CTL-T1:+`.
- Removed between `-X2:GND:1` and `=CTL-T1:-`.
- Removed between `-X4:L1:1` and `=SUP-Q1:2T1`.
- Removed between `-X4:L1:2` and `=CTL-F1:1`.
- Removed between `-X4:L1:3` and `=P1-F11:1`.
- Removed between `-X4:L1:4` and `=P2-F21:1`.
- Removed between `-X4:L2:1` and `=SUP-Q1:4T2`.
- Removed between `-X4:L2:3` and `=P1-F11:3`.
- Removed between `-X4:L2:4` and `=P2-F21:3`.
- Removed between `-X4:L3:1` and `=SUP-Q1:6T3`.
- Removed between `-X4:L3:3` and `=P1-F11:5`.
- Removed between `-X4:L3:4` and `=P2-F21:5`.
- Added between `=CTL-F1:1` and `=SUP-X4:L1:2`.
- Added between `=CTL-F1:3 N` and `=SUP-X1:N:1`.
- Added between `=CTL-T1:+` and `=CTL-X2:24V:1`.
- Added between `=CTL-T1:-` and `=CTL-X2:GND:1`.
- Added between `=P1-F11:1` and `=SUP-X4:L1:3`.
- Added between `=P1-F11:3` and `=SUP-X4:L2:3`.
- Added between `=P1-F11:5` and `=SUP-X4:L3:3`.
- Added between `=P2-F21:1` and `=SUP-X4:L1:4`.
- Added between `=P2-F21:3` and `=SUP-X4:L2:4`.
- Added between `=P2-F21:5` and `=SUP-X4:L3:4`.
- Added between `=SUP-Q1:1L1` and `=SUP-X1:L1:1`.
- Added between `=SUP-Q1:2T1` and `=SUP-X4:L1:1`.
- Added between `=SUP-Q1:3L2` and `=SUP-X1:L2:1`.
- Added between `=SUP-Q1:4T2` and `=SUP-X4:L2:1`.
- Added between `=SUP-Q1:5L3` and `=SUP-X1:L3:1`.
- Added between `=SUP-Q1:6T3` and `=SUP-X4:L3:1`.