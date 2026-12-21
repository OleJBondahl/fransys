# Upgrade to 0.25

> Offline copy. Read the official docs for your version at https://fransys.bondahl.no/X.Y.Z/ (X.Y.Z is `fransys.__version__`), or https://fransys.bondahl.no/X.Y.Z/llms.txt. Use this copy only offline.

This page lists what 0.25.0 changed that needs a change on your side. Read the BREAKING lines first: they need a change in your calls.

## Breaking in 0.25.0

- BREAKING: `fr.derive` exports the 39 names a consumer uses; 71 of the 110 it exported (for example `terminals` `nodes` `core_list_rows` `ConductorEnd`) leave it. The guide drops the pages' calls of them; read them from `fransys_model.derive`
- BREAKING: these 71 names leave `fr.derive`:

`AspectNode` `BoardNetlist` `BomLine` `Boundary` `CableListRow` `CableRow` `ChannelScaling` `Conductor` `ConductorKind` `ConnectorPin` `ContentsRow` `CoreListRow` `DesignationRow` `Function` `HarnessCore` `HarnessEnd` `HarnessPin` `Item` `NetClass` `NetlistNode` `NetlistPart` `Node` `OpenCoreRow` `PhysicalNet` `Placement` `PlcTable` `PowerKind` `RatingFrom` `SupplySystem` `Terminal` `TerminalBoundary` `TerminalRow` `TopLevelScope` `UnitRelease` `WireRow` `boundaries` `cable_list_rows` `core_list_rows` `cores_text` `csv_dialect` `export_bytes` `export_form_of` `export_path` `external` `function_designation` `is_cable` `is_plc_module` `is_rail_terminal` `item_description` `item_label` `item_of_port` `list_columns` `list_csv_header` `list_pdf_columns` `list_pdf_heading` `natural_key` `no_conductor_at` `nodes` `plc_tables` `port_is_unused` `port_potential_rank` `port_power_kind` `port_power_text` `reference_designation` `reference_targets` `revision_text` `subtree` `terminal_items` `terminals` `unit_location` `unit_releases`

Import them from `fransys_model.derive`, as the note says.

## New in 0.25.0

- Tests, examples, the placement corpus and the invented kicad, harness-board and connector-list fixtures take the IEC 81346-2 class letters (power supply unit `TC`, I/O module `KE`, control valve `QN`, a board `A`, a connector `X`); no listing a consumer reads changes and no listing golden moved, so `listing_version` stays 20.
- BREAKING: `fr.derive` exports the 39 names a consumer uses; 71 of the 110 it exported (for example `terminals`, `nodes`, `core_list_rows`, `ConductorEnd`) leave it. The guide drops the pages' calls of them; read them from `fransys_model.derive`.
