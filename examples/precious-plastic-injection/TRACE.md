# Trace: Precious Plastic injection electric schematic

Source: https://github.com/ONEARMY/precious-plastic-starterkit-machine
commit 44f2e4b64c36541779415e454bede6c179ef48dc, path
`3. Build the machines/2. Injection/Blueprints/11_injection electric schematics.pdf`.
Licence: CC BY-SA 4.0, Stichting One Army.

Regenerate: `uvx --from pymupdf python -I make_trace.py <pdf> TRACE.md` (this file is
generated; the `Fransys` column comes from the `FRANSYS` table in `make_trace.py`).
Places are PDF points on the A4 sheet. A wire end is the terminal, mark or device whose
box is nearest the path end. Two coloured paths drawn twice at the same place count once.

| id | kind | place | source text | Fransys |
|---|---|---|---|---|
| S01 | device | pt: 203.0, 19.6, 268.0, 88.6; top centre, power box | Power 230V | mains: -X0:L:1/-X0:N:1 (build.py:126-130) via -F1 (131-135) to -X1 (76), distributed on -X3 L and N runs (77-83) |
| S02 | device | pt: 215.8, 139.0, 253.3, 176.5; below power box, centre, switch |  | -S1 `u.device("S1", P.P_1801_1102)` (build.py:84) |
| S03 | device | pt: 163.0, 281.0, 240.0, 388.5; left controller body | Temperature controllor General | -A1 `u.device(f"A{n}", P.REX_C100FK02_V_AN)` in `zone()` (build.py:41, called at 95) |
| T03.1 | terminal | pt: 143.0, 281.0, 163.0, 302.5; left controller, pin 1 | 1 | -A1:1 (build.py:43), wire from -X3:N:2 |
| T03.2 | terminal | pt: 143.0, 302.5, 163.0, 324.0; left controller, pin 2 | 2 | -A1:2 (build.py:44), wire from -X3:SW:1 |
| T03.3 | terminal | pt: 143.0, 324.0, 163.0, 345.5; left controller, pin 3 | 3 | -A1:3: pin of the part, no wire on the sheet and none here |
| T03.4 | terminal | pt: 143.0, 345.5, 163.0, 367.0; left controller, pin 4 | 4 | -A1:4 (build.py:45), wire to -K1:3 |
| T03.5 | terminal | pt: 143.0, 367.0, 163.0, 388.5; left controller, pin 5 | 5 | -A1:5 (build.py:46), wire to -K1:4 |
| T03.6 | terminal | pt: 240.0, 281.0, 260.0, 302.5; left controller, pin 6 | 6 | -A1:6: pin of the part, no wire on the sheet and none here |
| T03.7 | terminal | pt: 240.0, 302.5, 260.0, 324.0; left controller, pin 7 | 7 | -A1:7: pin of the part, no wire on the sheet and none here |
| T03.8 | terminal | pt: 240.0, 324.0, 260.0, 345.5; left controller, pin 8 | 8 | -A1:8: pin of the part, no wire on the sheet and none here |
| T03.9 | terminal | pt: 240.0, 345.5, 260.0, 367.0; left controller, pin 9 | 9 | -A1:9 (build.py:50), wire to -X2:TC1-:1 |
| T03.10 | terminal | pt: 240.0, 367.0, 260.0, 388.5; left controller, pin 10 | 10 | -A1:10 (build.py:49), wire to -X2:TC1+:1 |
| S04 | device | pt: 358.7, 281.0, 435.7, 388.5; right controller body | Temperature controllor Nozzle | -A2 `u.device(f"A{n}", P.REX_C100FK02_V_AN)` in `zone()` (build.py:41, called at 100) |
| T04.1 | terminal | pt: 338.7, 281.0, 358.7, 302.5; right controller, pin 1 | 1 | -A2:1 (build.py:43), wire from -X3:N:3 |
| T04.2 | terminal | pt: 338.7, 302.5, 358.7, 324.0; right controller, pin 2 | 2 | -A2:2 (build.py:44), wire from -X3:SW:2 |
| T04.3 | terminal | pt: 338.7, 324.0, 358.7, 345.5; right controller, pin 3 | 3 | -A2:3: pin of the part, no wire on the sheet and none here |
| T04.4 | terminal | pt: 338.7, 345.5, 358.7, 367.0; right controller, pin 4 | 4 | -A2:4 (build.py:45), wire to -K2:3 |
| T04.5 | terminal | pt: 338.7, 367.0, 358.7, 388.5; right controller, pin 5 | 5 | -A2:5 (build.py:46), wire to -K2:4 |
| T04.6 | terminal | pt: 435.7, 281.0, 455.7, 302.5; right controller, pin 6 | 6 | -A2:6: pin of the part, no wire on the sheet and none here |
| T04.7 | terminal | pt: 435.7, 302.5, 455.7, 324.0; right controller, pin 7 | 7 | -A2:7: pin of the part, no wire on the sheet and none here |
| T04.8 | terminal | pt: 435.7, 324.0, 455.7, 345.5; right controller, pin 8 | 8 | -A2:8: pin of the part, no wire on the sheet and none here |
| T04.9 | terminal | pt: 435.7, 345.5, 455.7, 367.0; right controller, pin 9 | 9 | -A2:9 (build.py:50), wire to -X2:TC2-:1 |
| T04.10 | terminal | pt: 435.7, 367.0, 455.7, 388.5; right controller, pin 10 | 10 | -A2:10 (build.py:49), wire to -X2:TC2+:1 |
| S05 | device | pt: 145.4, 432.9, 257.7, 509.1; left SSR relay | input 3 - 32V SSR RELAY output 24 - 380 V | -K1 `u.device(f"K{n}", P.SSR_40DA)` in `zone()` (build.py:42) |
| T05.IL | terminal | pt: 145.4, 430.9, 201.5, 434.9; left SSR, input, left end |  | -K1:3 (input +; sheet input left end): the sheet cannot tell + from -, wired by datasheet polarity 4->3 |
| T05.IR | terminal | pt: 201.5, 430.9, 257.7, 434.9; left SSR, input, right end |  | -K1:4 (input -; sheet input right end): 5->4 by datasheet polarity |
| T05.OL | terminal | pt: 145.4, 507.1, 201.5, 511.1; left SSR, output, left end |  | -K1:1 (output, sheet output left end; port order by position, build.py:47) |
| T05.OR | terminal | pt: 201.5, 507.1, 257.7, 511.1; left SSR, output, right end |  | -K1:2 (output, sheet output right end; build.py:48) |
| S06 | device | pt: 340.8, 432.9, 453.1, 509.1; right SSR relay | input 3 - 32V SSR RELAY output 24 - 380 V | -K2 `u.device(f"K{n}", P.SSR_40DA)` in `zone()` (build.py:42) |
| T06.IL | terminal | pt: 340.8, 430.9, 397.0, 434.9; right SSR, input, left end |  | -K2:3 (input +; sheet input left end): the sheet cannot tell + from -, wired by datasheet polarity 4->3 |
| T06.IR | terminal | pt: 397.0, 430.9, 453.1, 434.9; right SSR, input, right end |  | -K2:4 (input -; sheet input right end): 5->4 by datasheet polarity |
| T06.OL | terminal | pt: 340.8, 507.1, 397.0, 511.1; right SSR, output, left end |  | -K2:1 (output, sheet output left end; port order by position, build.py:47) |
| T06.OR | terminal | pt: 397.0, 507.1, 453.1, 511.1; right SSR, output, right end |  | -K2:2 (output, sheet output right end; build.py:48) |
| S07 | device | pt: 131.3, 708.2, 218.3, 799.8; symbol and label | HEATING ELEMENT 3x 220V 190W | -E1, -E2, -E3 `d.device(f"E{heater_no}", P.a12022000ux0095)`, three in parallel (build.py:162), each on cable -W1, -W2, -W3 (build.py:163) |
| M07.+ | mark | pt: 136.1, 696.8, 173.7, 704.3; left half of line, + mark | "+" (vector glyph, no PDF text) | -E1:1, -E2:1, -E3:1 (heater port 1, + side; cable core 1, build.py:164) |
| M07.- | mark | pt: 173.7, 696.8, 211.3, 704.3; right half of line, - mark | "-" (vector glyph, no PDF text) | -E1:2, -E2:2, -E3:2 (heater port 2; cable core 2, build.py:165) |
| S08 | device | pt: 233.7, 708.2, 308.9, 801.0; symbol and label | TEMP. MEASURE type K | -B1 `d.device(f"B{n}", P.a18111600ux0387)` (build.py:166), cable -W5 (build.py:167) |
| M08.+ | mark | pt: 234.8, 696.8, 272.4, 704.3; left half of line, + mark | "+" (vector glyph, no PDF text) | -B1:1 (TC port 1, + side by choice; cable -W5 core 1, build.py:168) |
| M08.- | mark | pt: 272.4, 696.8, 315.9, 704.3; right half of line, - mark | "-" (vector glyph, no PDF text) | -B1:2 (TC port 2; cable -W5 core 2, build.py:169) |
| S09 | device | pt: 330.0, 708.2, 416.9, 799.8; symbol and label | HEATING ELEMENT 1x 220V 190W | -E4, one heater in zone 2 (build.py:162), cable -W4 (build.py:163) |
| M09.+ | mark | pt: 335.9, 696.8, 373.5, 704.3; left half of line, + mark | "+" (vector glyph, no PDF text) | -E4:1 (cable -W4 core 1, build.py:164) |
| M09.- | mark | pt: 373.5, 696.8, 411.1, 704.3; right half of line, - mark | "-" (vector glyph, no PDF text) | -E4:2 (cable -W4 core 2, build.py:165) |
| S10 | device | pt: 442.5, 708.2, 517.7, 801.0; symbol and label | TEMP. MEASURE type K | -B2 (build.py:166), cable -W6 (build.py:167) |
| M10.+ | mark | pt: 443.6, 696.8, 481.2, 704.3; left half of line, + mark | "+" (vector glyph, no PDF text) | -B2:1 (cable -W6 core 1, build.py:168) |
| M10.- | mark | pt: 481.2, 696.8, 518.7, 704.3; right half of line, - mark | "-" (vector glyph, no PDF text) | -B2:2 (cable -W6 core 2, build.py:169) |
| W01 | wire | pt: 268.0, 40.4, 338.7, 291.8; path T04.1 to S01 | blue #1475bc: T04.1 "1" -> S01 "Power 230V" | -X3:N:3 -> -A2:1 (build.py:43); via X3: -X1:N:1 -> -X3:N:1 (83) |
| W02 | wire | pt: 132.0, 82.7, 203.0, 291.8; path T03.1 to S01 | blue #1475bc: T03.1 "1" -> S01 "Power 230V" | -X3:N:2 -> -A1:1 (build.py:43); via X3: -X1:N:1 -> -X3:N:1 (83) |
| W03 | wire | pt: 268.0, 56.0, 358.7, 700.5; path M09.+ to S01 | blue #1475bc: M09.+ -> S01 "Power 230V" | -X3:N:5 -> -X2:HE2+:1 (93) -> cable -W4 core 1 -> -E4:1 (164); via X2 and X3 |
| W04 | wire | pt: 88.5, 56.0, 203.0, 700.5; path M07.+ to S01 | blue #1475bc: M07.+ -> S01 "Power 230V" | -X3:N:4 -> -X2:HE1+:1 (92) -> cable -W1, -W2, -W3 core 1 -> -E1:1, -E2:1, -E3:1 (164), bridged run; via X2 and X3 |
| W05 | wire | pt: 455.7, 378.3, 473.7, 700.5; path M10.+ to T04.10 | blue #1475bc: M10.+ -> T04.10 "10" | -A2:10 -> -X2:TC2+:1 (49) -> cable -W6 core 1 -> -B2:1 (168); via X2 |
| W06 | wire | pt: 260.0, 378.3, 264.0, 700.5; path M08.+ to T03.10 | blue #1475bc: M08.+ -> T03.10 "10" | -A1:10 -> -X2:TC1+:1 (49) -> cable -W5 core 1 -> -B1:1 (168); via X2 |
| W07 | wire | pt: 117.0, 355.8, 169.0, 432.9; path T03.4 to T05.IL | blue #1475bc: T03.4 "4" -> T05.IL | -A1:4 -> -K1:3 (build.py:45) |
| W08 | wire | pt: 313.1, 355.8, 365.1, 432.9; path T04.4 to T06.IL | blue #1475bc: T04.4 "4" -> T06.IL | -A2:4 -> -K2:3 (build.py:45) |
| W09 | wire | pt: 254.3, 155.0, 338.7, 313.3; path S02 to T04.2 | red #da1c5c: S02 -> T04.2 "2" | -X3:SW:3 -> -A2:2 (44); via X3: -S1:2 -> -X3:SW:1 (86) |
| W10 | wire | pt: 118.4, 155.0, 214.9, 313.3; path S02 to T03.2 | red #da1c5c: S02 -> T03.2 "2" | -X3:SW:2 -> -A1:2 (44); via X3: -S1:2 -> -X3:SW:1 (86) |
| W11 | wire | pt: 134.0, 378.3, 235.5, 432.9; path T05.IR to T03.5 | red #da1c5c: T05.IR -> T03.5 "5" | -A1:5 -> -K1:4 (build.py:46) |
| W12 | wire | pt: 327.1, 378.3, 431.6, 432.9; path T06.IR to T04.5 | red #da1c5c: T06.IR -> T04.5 "5" | -A2:5 -> -K2:4 (build.py:46) |
| W13 | wire | pt: 107.7, 73.4, 203.0, 535.8; path T05.OL to S01 | red #da1c5c: T05.OL -> S01 "Power 230V" | -X3:L:3 -> -K1:1 (47); via X3: -X1:L:1 -> -X3:L:1 (82) |
| W14 | wire | pt: 268.0, 73.4, 363.5, 535.8; path T06.OL to S01 | red #da1c5c: T06.OL -> S01 "Power 230V" | -X3:L:4 -> -K2:1 (47); via X3: -X1:L:1 -> -X3:L:1 (82) |
| W15 | wire | pt: 455.7, 356.3, 493.4, 700.5; path T04.9 to M10.- | red #da1c5c: T04.9 "9" -> M10.- | -A2:9 -> -X2:TC2-:1 (50) -> cable -W6 core 2 -> -B2:2 (169); via X2 |
| W16 | wire | pt: 260.0, 356.3, 281.7, 700.5; path T03.9 to M08.- | red #da1c5c: T03.9 "9" -> M08.- | -A1:9 -> -X2:TC1-:1 (50) -> cable -W5 core 2 -> -B1:2 (169); via X2 |
| W17 | wire | pt: 392.0, 509.1, 431.6, 700.5; path T06.OR to M09.- | red #da1c5c: T06.OR -> M09.- | -K2:2 -> -X2:HE2-:1 (48) -> cable -W4 core 2 -> -E4:2 (165); via X2 |
| W18 | wire | pt: 187.8, 509.1, 238.8, 700.5; path T05.OR to M07.- | red #da1c5c: T05.OR -> M07.- | -K1:2 -> -X2:HE1-:1 (48) -> cable -W1, -W2, -W3 core 2 -> -E1:2, -E2:2, -E3:2 (165), bridged run; via X2 |
| W19 | wire | pt: 234.6, 88.6, 234.6, 139.0; path S02 to S01 | red #da1c5c: S02 -> S01 "Power 230V" | -X3:L:2 -> -S1:1 (85); via X3: -X1:L:1 -> -X3:L:1 (82) |
| A01 | added | not on the sheet |  | mains supply `d.ac_supply("mains", 230, up_l[1], n=up_n[1])` on the upstream strip -X0 (build.py:126-130); not on the sheet |
| A02 | added | not on the sheet |  | -F1 breaker 5SY6506-7 1P+N, wired -X0 -> -F1 -> -U1-X1 (build.py:131-135); not on the sheet |
| A03 | added | not on the sheet |  | interface strips -X1 (mains, build.py:75-76), -X2 (machine side, 88-91) and internal distribution -X3 (77-81); not on the sheet |
| A04 | added | not on the sheet |  | heater cables -W1 to -W4 `d.cable(f"W{heater_no}", P.P_2x1_5_heater_lead, length_m=2)` (build.py:163); not on the sheet as cables |
| A05 | added | not on the sheet |  | thermocouple cables -W5, -W6 `d.cable(f"W{4 + n}", P.P_2x0_5_thermocouple_lead, length_m=2)` (build.py:167); not on the sheet as cables |

## Counts

| kind | source elements | trace rows |
|---|---|---|
| device | 10 | 10 |
| terminal | 28 | 28 |
| mark | 8 | 8 |
| wire | 19 | 19 |
| text labels (words) | 68 | each in exactly one box |
| added (not from source) | 0 | 5 |
21 coloured paths in the PDF, 2 drawn twice and merged.

## Elements left out

| id | reason |
|---|---|
| A01 | added by the Fransys design, not on the sheet: mains supply |
| A02 | added by the Fransys design, not on the sheet: breaker |
| A03 | added by the Fransys design, not on the sheet: interface terminal strip |
| A04 | added by the Fransys design, not on the sheet: heater cables -W1 to -W4 |
| A05 | added by the Fransys design, not on the sheet: thermocouple cables -W5 and -W6 |

## Cables (not on the sheet as cables)

The sheet draws the heater and thermocouple leads as single wires. Here each lead is a 2-core cable: core 1 lands on pin 1 of its device, core 2 on pin 2. Heater cables -W1 to -W4 (A04, part P_2x1_5_heater_lead, one per heater). Thermocouple cables -W5 and -W6 (A05, part P_2x0_5_thermocouple_lead). The parts are generic 2-core leads with no maker datasheet.
