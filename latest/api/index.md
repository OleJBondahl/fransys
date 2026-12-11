# API reference

Every name `fransys` and `fransys.derive` export, listed with the guide page that covers it.

- [Find the call for a task (`fr`)](fransys-index/index.md): Fransys is a Python toolkit for authoring electrical cabinet and harness designs and producing their schematics, parts lists and manufacturing exports from one model.
- [Use the detail calls (`fr`)](fransys-detail/index.md): Each call here is for a case no core call writes.
- [Write a unit (`fr`)](fransys-units/index.md): A unit is a released, independently built part of a design, such as a board or a cabinet.
- [Use a part library (`fr`)](fransys-parts/index.md): A part library is a Python data package: TOML files describing parts, and no code.
- [Authoring a design (`fr`)](fransys-authoring/index.md): This page teaches how to write a design with `fr.design`: places, group blocks, devices, terminal strips, wires, cables, supplies and layout advice.
- [Wiring a design (`fr`)](fransys-series/index.md): This page teaches how to wire a design: `fr.series` along a current path, branches and changeovers, cables, wire colours and earth pins.
- [Handle methods and layout hints (`fr`)](fransys-keywords-handles/index.md): This page has one table for each handle method and each `d.layout.*` hint: each named keyword, its default, its effect and an example fragment.
- [Connection calls (`fr`)](fransys-keywords-connections/index.md): One table for each connection call: each keyword, its default, its effect and an example.
- [Building a design (`fr`)](fransys-build/index.md): `fr.build`, `fr.check` and `fr.write` are the three pipeline functions.
- [Settings (`fr`)](fransys-settings/index.md): This page holds the settings of one build: `fr.settings`, the consumer's TOML file, the paper per drawing type, and the `SettingsError` a wrong key raises.
- [Add documents to a build (`fr`)](fransys-documents/index.md): A `Document` record is what turns an authored design into a printable deliverable.
- [Release and verify a frozen baseline (`fr`)](fransys-release-baseline/index.md): A release writes a frozen baseline into a folder you commit.
- [Rows, columns and printed texts (`fr`)](fransys-reading-rows/index.md): This page covers `fr.derive`, the facade's read-only layer.
- [Records, lookups and ratings (`fr`)](fransys-reading-records/index.md): This page covers the records that describe a model's structure, the lookups that find them, and the ratings and currents that say what a circuit may carry.
- [Names and types (`fr`)](fransys-keywords/index.md): This page lists the public names of the facade's handles and signal types, then the keyword arguments of the record constructors.
- [`fr` functions](fransys-keywords-output/index.md): This page has one table for each `fr.*` function: each named keyword, its default, its effect and an example call fragment.
- [Find the call for a task (`fr.derive`)](derive-index/index.md): Fransys is a Python toolkit for authoring electrical cabinet and harness designs and producing their schematics, parts lists and manufacturing exports from one model.
- [Building a design (`fr.derive`)](derive-build/index.md): `fr.build`, `fr.check` and `fr.write` are the three pipeline functions.
- [Records, lookups and ratings (`fr.derive`)](derive-reading-records/index.md): This page covers the records that describe a model's structure, the lookups that find them, and the ratings and currents that say what a circuit may carry.
- [What is new in 0.23 (`fr.derive`)](derive-new-in-0.23/index.md): This page lists what each 0.23 release added, newest first.
- [Upgrade to 0.22 (`fr.derive`)](derive-moving-to-0.22/index.md): This page lists each call that 0.22 adds, changes or removes, with the old spelling and the new one.
- [Other `fr.derive` names, functions: aspect_nodes – list_csv_header](derive-other-functions-1/index.md): The `fr.derive` names that no guide page names on its own.
- [Other `fr.derive` names, functions: list_pdf_columns – units](derive-other-functions-2/index.md): The `fr.derive` names that no guide page names on its own.
- [Other `fr.derive` names, functions: wire_rows – wire_rows](derive-other-functions-3/index.md): The `fr.derive` names that no guide page names on its own.
- [Other `fr.derive` names, classes: Aspect – UnitRelease](derive-other-classes-1/index.md): The `fr.derive` names that no guide page names on its own.
- [Other `fr.derive` names, classes: WireRow – WireRow](derive-other-classes-2/index.md): The `fr.derive` names that no guide page names on its own.
- [Other `fr.derive` names, constants](derive-other-constants/index.md): The `fr.derive` names that no guide page names on its own.
