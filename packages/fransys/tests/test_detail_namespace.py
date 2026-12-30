"""`d.detail` holds the detail calls, and the old names on `d` raise (author-0042, A2)."""

import fransys as fr
import pytest
from _factory import built
from fransys.colours import BK

# The digest of this design built with d.wire, d.net and d.busbar at main 8650e4af9, without the rail_bond call (RAIL-FLAG R900 G3 deleted it).
# The digest covers the demo part library, so it moved with the library, never with the move:
# 54c87f08d (main f6f5720e4), 60889bbd4 (DEMO-LAMP-24 rating, parts-0022) and 7597e12be (demo
# motor and relay coil draw, model-0232). At the batch merge of each of the last two, the merged
# tree with that change's part files set back gave the digest from before it (API-BATCH), and
# COIL-FAN-PINS's `plc-do-16ch.toml` (layout-0208 R1), checked the same way.
# ELECDEF-PIN-0-11 (R5376): elecdef 0.11.0 adds TerminationPoint.clamping_units; SCHEMA_VERSION 42 to 43 re-pinned it.
# SCHEMA_VERSION 19 to 20 (model-0256) moved it too. LEGACY-SHORTS (2026-10-15) adds the demo
# parts `actuator-4p-2sw.toml` and `cable-8g0_75.toml`; with those two files removed the digest is
# the pin before it (2e734886c..., checked at base 121e32099 and at HEAD minus the two files).
# CORPUS-MCC (2026-10-15) adds five demo parts (`switch-disconnector-4p`, `pb-no`,
# `timer-star-delta`, `vfd-4kw`, `motor-11kw-star-delta`); with those five files removed the
# digest is the pin before it (7449c9999..., checked on a copy of the library at HEAD).
# CORPUS-BOARD (2026-10-15) adds `rcd-4p.toml` and `mcb-3pn.toml`; with those two files removed the
# digest is the pin before it (fe7d8f55c..., checked on a copy of the merged library without them).
# CORPUS-PANEL (2026-10-15) adds ten demo parts; with all
# seventeen added files (MCC 5, BOARD 2, PANEL 10) removed the digest is the pin before them
# (7449c9999..., checked on a copy of the merged library).
# PLC-CHANNEL-ORDER-FIX (2026-10-15) adds `plc-dio-mixed.toml`; with that file removed the digest
# is the pin before it (d8f37d280..., checked on a copy of the library without it).
# TYPED-PINS (2026-10-15) adds `contactor-1p-marked.toml` and `psu-24v-marked.toml`; with those two
# files removed the digest is the pin before them (810ebd7ff..., checked on the library without).
# WIRE-ROWS P6 (model-0260) adds `source_row` to the demo `vfd-4kw.toml` outputs; with that file
# set back the digest is the pin before it (8a8774887..., checked on a copy of the merged tree).
# GRID-HOME-A (decision 0230, designer ruling Q1 2026-10-16) writes the `layout.drawing_library`
# record into every built model, so the digest moves once; the pin before it ended 8463a3d4fdc1...
# CLEANUP-ROUND-2-A rider R sets `psu-24v-dcok.toml` `dc_ok` to `contact_make` (pin before it
# b5bc2973599f...). SETTINGS-A1 (0237, model-0312) writes `layout.paper` and two sheet formats:
# it moves again; the pin before it ended cc38391d2251... Ruling 91 (DEMO-LAMP-24 draws the lamp
# symbol: `lamp-24v.toml` symbol and port map) moves it again; the pin before it ended
# 68a5c7009a99... SYMBOL-RULES E sets the star-delta demo motor's `end` function to kind `generic`:
# it moves; the pin before the merge of the two ended 8fd14fdf0932...
# SETTINGS-OPEN SO-B writes the twelve house text records into every built model, and INK-HEIGHT
# (layout-0385) swaps `capital_ratio` for `em_heights` in the drawing library record: each moves
# it; the pin before them ended 2f72879e404b... SO-B2 makes `[revision_table] columns` hold
# `[words]` keys: it moves again; the pin before it ended a56b3546e1f7... R493 (c) moves it again
# on the merge with SO-B: the pin is recomputed on the merged tree. R498 and R503 W3 delete the
# `[conductors]` record and the phase angles, R509 drops `[rails] ac` and R513 the whole
# `[rails]` record; SO-E (model-0365) swaps `em_heights` for `ems` and `lines` in the same record
# (R511: no `dash`): it moves again; the pin before them ended 4312e1068d46... SO-C L1 adds the
# `[lists]` house record to every built model (R519): it moves again; the pin before it ended
# 89d0ce6b4983... SO-C B and C add the `[export]` and `[designation]` house records: it moves again;
# the pin before it ended d0cb99189b71... model-0378 deletes ColourCodes: it moves again; model-0370
# bumps SCHEMA_VERSION to 21, which the digest carries: it moves again; the pin before them ended ba1adcb7cbb8... (main, schema 20)
# ADOPT-PARTS-3 (model-0381, R783) stores rating and operating as elecdef values and the fuse in a
# `facet.block` row, "ac" becomes "AC" (R848, R783 Q1/Q3, accepted by class): it moves again; the pin before it ended 4100bf40afed...
# R860 adds the two reference heights to the `[title_block]` house record: it moves again; the pin before it ended 51e3fda1c185...
# parts-0024 adds a `[footprint]` to four demo parts (the part library is in the digest): it moves again; the pin before it ended 6bf1c857aaec...
# DETAIL-WIRE-LABEL renames the `wires` list column field `label` to `ends` in settings (digest carries them): it moves again;
# the pin before it ended f4e89ec83ec7...
# RAIL-FLAG (R921) drops the design's rail_bond call and DETAIL-WIRE-LABEL renames a settings field:
# merged, they move it once more; the pin before it ended 1507d9ac4899...
# the id seed rename (S2-TRACE-B-5, R1070) moves it again; the pin before it ended 37afb35c9889...
# PE-AS-RAIL (R1289) deletes the four demo pe-bar parts (the part library is in the digest): it moves again; the pin before it ended 1699b9d755e7...
# LAV-B (R1266) adds the two twin terminal demo parts (the part library is in the digest): it moves again; the pin before it ended 6ae6eaa66db4d
# API-FACTS (R1499 4) deletes d.detail.net, so the design drops its net call: it moves again; the pin before it ended 1d18c486efda...
# API-CLOSE (R1486) adds `marker_padding` to the `[profile]` house record and API-022 P2 deletes the hint kinds, and
# API-WIRE (R1496) deletes the wire label= the design carried (label="W1"): it moves again; the pin before them ended b45c195b49ad...
# STUB-PER-CONDUCTOR (layout-0533) bumps SCHEMA_VERSION 22 -> 23, which the digest holds: only that moves it; it ended e755c0bb2d24...
# MATES-LIB (R1740) stores the connector Gender by its elecdef name (MALE, not male): it moves again; the pin before it ended ede710deb701...
# DEMO-TB-2.5-X12 left the demo library (R1778); DEMO-CTRL-SUPPLY-2DO-1AI (N5c) joined it: the merge moves it; it ended dcb48ccd9eca...
# DEMO-GAS-DETECTOR, DEMO-TRAFO-400-230, DEMO-MCB-2P-C2 (DET-CND) and DEMO-BOARD-4J (MARK-DOOR-FIX) joined the demo library: it moves again.
# ONE-PAGE (R1830): the house [reference] record lost `location_sign` and `set_sep`, so the merge digest moves again; it ended c8b1536b4f9e...
# HIDE-PE (R1830) adds `hide_pe` to the `[export]` house record: merged with ONE-PAGE it moves once more; it ended 0fd1ae32af13...
# WAGO-CDP (R1824) bumps SCHEMA_VERSION 23 -> 24 (plc_request and part fields): it moves once more; it ended 08294f7055b2...
# ORDER-HINT (model-0442) adds Conductor.block, SCHEMA_VERSION 24 -> 25 (WAGO-CDP took 24): the digest moves again; it ended cf829c7b6778...
# PLC-DESCRIPTION (model-0443) adds PlcRequestFacet.description, SCHEMA_VERSION 25 -> 26: the digest moves again; it ended c6b2d9f0f569...
# CONNECTOR-FACET-ELECDEF (model-0446): ConnectorFacet holds an elecdef Connector, the demo parts say `poles`; it moves again, ended d300a4f316e6...
# RING-OUT (R2008) adds the ring_* keys to [words]: the digest moves again; it ended b1224a935cb6...
# RING-OUT-DOCS (R2023) adds `ring_out_skip` to the `[export]` house record: it moves again; it ends 6d0ef4c52c79...
# CONNECTOR-FACET-2: SCHEMA_VERSION 26 -> 27 moves it once more; the pin is recomputed on the merge with RING-OUT-DOCS: 35be4a84e32b...
# PORT-CONNECTOR (model-0448): SCHEMA_VERSION 27 -> 28 moves it once more (35be4a84e32b... before).
# BOX-SIDE (model-0449, R2070): SCHEMA_VERSION 28 -> 29 writes box_side always; it moves once more (7062cea82cfc... before).
# FUSE-TERMINAL (R2084 B1): the demo fused terminal parts drop `symbol` and `symbol_port`: it moves again (70e3b4c02ed6... before).
# MARKER-ONE-BOX (R2228) and ASPECT-REFDEF (model-0457): SCHEMA_VERSION 31 (7b8d6372f81f... before).
# BOX-SIDE-OMIT-NONE (model-0460): SCHEMA_VERSION 31 -> 32 writes source_row always (fbac77164... before).
# FRONT-PAGES-DIAGRAMS (model-0463): SCHEMA_VERSION 32 -> 33 adds FrontPages.diagrams (14b359884990... before).
# BY-OTHERS-DRAWN-WITH (model-0464): SCHEMA_VERSION 33 -> 34 adds Item.drawn_with (45c5b94bac22... before).
# DOC-SHORT-CODE (model-0466, R2448) adds `system_document_code` to [words]: it moves again (cc7411c1bbfc... before; R2489).
# GAUGE-UNKNOWN (R2540) adds `unknown` to [words]: it moves again (814aa4649166... before).
# DOCUMENT-ITEM-DROP (R2922): SCHEMA_VERSION 34 -> 35 moves it once more (c17af9ef5a07... before).
# HINT-DEAD (R2785): the same 34 -> 35 bump also drops GroupHint.
# BLOCK-STATES (model-0482, R3675) adds the `[ratings]` house record and bumps SCHEMA_VERSION 35 -> 36: it moves again (0a2d57fc3288... before).
# MATE-STUB-SIDE (R3727) rebinds the DEMO-HSG-4M/4F carrier pins to `in`: the demo library moves it again (5b9a77e9e0e2... before).
# RAIL-CLOSURE-2 (R3913): the demo connector parts bind every pin to `in`: the demo library moves it again (13dedc89141a... before).
# SYSTEM-UNIT-SETS (model-0485): SCHEMA_VERSION 36 -> 37 moves it again (13dedc89141a... before).
# SIGNAL-KIND (R3837): SCHEMA_VERSION 37 -> 38 moves it again (482cd41bc66c... before).
# VALUE-TEXT (R4199): SCHEMA_VERSION 38 -> 39 moves it again (26ea56b3b241... before).
# PE-PART-FACT remerge: the demo PE terminal part moves it once more (dccbb5a853ad... before).
# PIN-CAP p2a (corpus mcc) adds the demo part `motor-4kw-star-delta.toml` (the part library is in the digest): it moves again;
# with that one file removed at the tip the digest is the pin before it (ead722978d2c..., checked on the tip without it).
# ELEC-CHECK-PRUNE (R4374 Q2): the `[ratings]` house record is gone: it moves once more (ead722978d2c... before).
# ELEC-CHECK-PRUNE (R4378): SCHEMA_VERSION 39 -> 40, which the digest holds: only that moves it (adfd55b1dbff... before).
# ELEC-CHECK-PRUNE re-merge: the two ELEC-CHECK-PRUNE moves above on top of the PIN-CAP demo part (45f79f3d24fa... on main) give this pin.
# KI-049-FIELDS-DELETE: the demo parts drop three unread Operating fields (27103446a733... before).
# WM-P3a (R4581): SCHEMA_VERSION 40 -> 41 moves it (149c7a0939d0... before).
# WM-P3b fix2 (R4607): the `[wiring]` house record is one more record: it moves again (1ba7041b5df0... before).
# MULTIPOLE-P1 (R4696): DEMO-MCB-2P is one function with 2 poles, so the part library moves it (acd14e14463a... before).
# FOUNDATION-S0 P1 (R4762): the library `ConductorMark` replaces the Fransys enum: a PE pin carries the PE mark and a mark stores by name,
# which moves it again (01fd2fb2daf9... before the merge of both).
# API-IEV-WORDS (R4760): the settings keys jumper_group, head_jumper_group are now bridged_run, head_bridged_run (acd14e14463a... before).
# CONTACT-KIND-WORDS (R4760): the kind values and the demo function names make, brk move it (3b99e241ac6f... before);
# the pin is measured on the merge with MULTIPOLE-P1 and FOUNDATION-S0 (e3269d4094cf... on the rider alone).
# IEC-RENAMES-1 (R4819): SCHEMA_VERSION 41 -> 42 and the facet field `cross_section_mm2` move it (05411e7... before, the pin measured on main).
# TERMINAL-FEED-THROUGH (R5159, R5188): the terminal CSV column and its [words] key move it (ce512b749b00... before).
# HARNESS-DELETE (R4649, R5199): the mate records and the `[reference] width_sample` key go
# (4d497e17dc07... before, the pin measured on the merge with TERMINAL-FEED-THROUGH and PART-OWN-NUMBER (R5223, the `[lists]` key `suppliers`)).
# PARTS-POLE-NAME (R5343): `contactor-1p-marked.toml` writes `marking` 1 and 2 on its poles (d51e274055ce... before).
# DRAWN-WITH-DELETE (R5216): SCHEMA_VERSION 43 -> 44 and `Item.drawn_with` go (ac7364bf984c... before).
# CBR-1 (R5240): the `symbol = "connector-fixed"` lines leave the demo parts (the pin measured on the merge with main).
# LONG-CHAIN-COLUMN (R5679): `module-2p-com4.toml` states `side` on its IN and OUT pins (59b264d66292... before).
# POINT-OVERFILL-FIELD (R4912): the three demo parts drop their `[connection]` table (7916489b993a... before).
# IWC-34 (R5892): the `[words]` default `bom = "BOM"` becomes `parts_list = "Parts list"` (7916489b993a... before).
# GENERIC-PARTS-P1 (R5962): SCHEMA_VERSION 44 -> 45 (7916489b993a... before).
# ADOPT-DES-LABELS (R5450, R5868): `Item.tag` is a `Level` (SCHEMA_VERSION stays 45; 0e8a6ae72b8a... before).
# STYLE-GAPS-CABLE (R5876) adds `cable_end_row` and `cable_box_least` to the `[profile]` house record: it moves again (7916489b993a... before).
# STYLE-GAPS-OVERVIEW (R5876) adds `overview_row_gap`, `overview_track_pitch` to `[profile]`: it moves again (1924fb5b29c6... before).
# STYLE-GAPS-PAGE-PAD (R5876) adds `page_pad` to the `[profile]` house record: it moves again (ab829194bce8... before).
# CORE-LIST (R6196) adds the `[words]` default `core_list` and `[lists.cores] pdf_columns`: it moves again (0d8e3a66210f... before).
# SYMBOLS-FIRE-GAS-DOC (R6094): 3 demo parts more (9df67dcfc53f... before), the pin measured on the merged tree.
# DC-MINUS-NOT-GROUND (R6607): a supply `Rail` stores `mark`, SCHEMA_VERSION 45 -> 46 (8b1ba1f2a839... before).
# CBR-1 (R6193) drops the `symbol` of the demo connector parts: it moves again (4a032d42c83c... before), the pin measured on the merged tree.
# MATE-TWO-UNIT (R6580): the `mate` column and its two words move it (170ab2350f8b... before).
# R6626 adds a demo part (170ab2350f8b... before) and BOX-BY-ITS-PINS two more (351dd46f68ff... before); the pin measured on the merged tree.
# DEVICE-CAPTION (R6601): SCHEMA_VERSION 46 -> 47 and the `[export] device_caption` key move it (b93755f3cbbc... before), measured on the merge.
# BOX-BY-ITS-PINS merged with it (17a5b3788483... before), measured on the merge.
# OPERATED-BY-TWIN (R6787 item 8): SCHEMA_VERSION 47 -> 48, and `operated_by` is stored by name, "push" -> "PUSH" (612e8f6e74bd... before).
# BOARD-COPPER-ONLY (R6854): `Conductor.unit`, SCHEMA_VERSION 48 -> 49 (3fbf04f89fe5... before), measured on the merge.
# BREAK-WHERE-GROUP-STANDS (R6858): page hints record their unit, SCHEMA_VERSION 49 -> 50 (a797f5fb61d0... before), measured on the merge.
# SDP-R2B (R6942): SCHEMA_VERSION 50 -> 52, `Document.keep_units` and `keep_items` (78e75d1a9ee5... before), measured on the merge.
# VIEWS-REFS (R7086) drops the `[words]` `system_document_code` (cb90f07cabad... before).
# LAYOUT-SHEET (R6581): `layout.group_sheet` replaces the two page hints, SCHEMA_VERSION 52 -> 53 (cb90f07cabad... before), measured on the merge.
# CONNECTOR-VIEW-CHOICE (R6751): SCHEMA_VERSION 53 -> 54, measured on the merge.
# VIEWS-SIGNATURE (R7054): `ring_out_skip` leaves the `[export]` record, SCHEMA_VERSION 54 -> 55, measured on the merge.
# PARALLEL-ORDER-RECORD (R4297): SCHEMA_VERSION 55 -> 56 (777f22d1d42b... before), measured on the merge.
# DOC-KEEP-DELETE (R7332): SCHEMA_VERSION 56 -> 57, the two `Document` keep fields go (a2c4b6f9cee2... before).
# SVG-EXPORT (R7328): SCHEMA_VERSION 57 -> 58 and three `[export]` keys move it (0b58d29033cb... before).
# SCALING-UNIT-TYPED (R7324): SCHEMA_VERSION 58 -> 59, measured on the merge.
# MATE-TOUCHING (R7301): `[words]` `drawn_in_full_in` (fd48f398ee34... before).
# CORE-LIST-FORM (R7341): the `type` and `pin` columns and words move it (fd48f398ee34... before), measured on the merge.
# CONTACTOR-INTERLOCK-SYMBOL (R7325): SCHEMA_VERSION 59 -> 60 and the word `interlock` move it (869e3bc839ce... before).
# SIZES-DEAD (R7453): SCHEMA_VERSION 60 -> 62, the record loses four fields (d7a0f4f89a32... before).
# R7461 and R7463: the `.json` data suffix and the `[lists.nets]` columns are house records
# (2a4fbfc8699b... before), measured on the merge.
# FLAG-GROWS-TO-CLEAR-SIDE (R7458): SCHEMA_VERSION 62 -> 63.
# VIEWS-ONE-ROOM (R7455): `LinkMarker.span`, SCHEMA_VERSION 63 -> 64.
# CLAMPING-UNITS-READ (R7459): SCHEMA_VERSION 64 -> 65 and the demo part `DEMO-TB-2.5-QUATTRO` move it (0386a54ecd69... before).
# CABLE-SHOWN-AS (R7451): SCHEMA_VERSION 65 -> 66 and `Document.items` move it (961b08400e2a... before).
# MATE-TOUCHING merged with main: the word `drawn_in_full_in`, measured on the merge (3024c20c3e02... main).
# DXF-BLOCKS (R7469): SCHEMA_VERSION 66 -> 67, two `[export]` keys (11c8ed59ac82... before).
_DIGEST_BEFORE_THE_MOVE = "4a6e7d837f599f27587ea22659a74faf63adcbce141d18c2f6172cb2ba4d6567"


def test_each_moved_call_builds_the_model_it_built_on_d():
    d = fr.design("demo_parts", location="CAB")
    d.location("CAB", "Cabinet")
    strip = d.terminal_strip("X1", "DEMO-TB-2.5", 6)
    k1 = d.device("K1", "DEMO-CTR-3P-24")
    t = [strip[i] for i in range(1, 7)]
    fr.series(t[0], t[1], wire=fr.BUSBAR)
    fr.series(k1.main[1], t[0].outer, wire=(BK, 1.5))
    assert built(d).model.digest == _DIGEST_BEFORE_THE_MOVE


def _owner(name: str):
    d = fr.design("demo_parts")
    handles = {"fr": fr, "Design": d, "Layout": d.layout}
    handles["Fn"] = d.device("S1", "DEMO-PB-NC").sw
    handles["TerminalBlock"] = d.terminal_strip("X4", "DEMO-TB-2.5", 2)[1]
    return handles[name]


@pytest.mark.parametrize("owner", ["fr", "Design", "Layout", "TerminalBlock"])
def test_an_unknown_or_private_name_names_no_removal(owner):
    for name in ("no_such_name", "__wrapped__"):
        with pytest.raises(AttributeError) as raised:
            getattr(_owner(owner), name)
        assert f"has no attribute {name!r}" in str(raised.value)
