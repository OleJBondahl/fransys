# API reference

Every name `fransys` and `fransys.derive` export, listed with the guide page that covers it.

- [Find the call for a task (`fr`)](fransys-index/index.md): Fransys is a Python toolkit for authoring electrical cabinet and harness designs and producing their schematics, parts lists and manufacturing exports from one model.
- [Use the detail calls (`fr`)](fransys-detail/index.md): Each call here is for a case no core call writes.
- [Use a part library (`fr`)](fransys-parts/index.md): A part library is a Python data package: TOML files describing parts, and no code.
- [Add your own symbol (`fr`)](fransys-own-symbols/index.md): A symbol the library lacks is one TOML file in a folder of your project.
- [Authoring a design (`fr`)](fransys-authoring/index.md): This page teaches how to write a design with `fr.design`: places, group blocks, devices, terminal strips, wires, cables, supplies and layout advice.
- [Strips and bridges (`fr`)](fransys-strips/index.md): This page teaches how to add a terminal strip, take its terminals, bridge them into a run and flag a run as a power rail.
- [Wiring a design (`fr`)](fransys-series/index.md): This page teaches how to wire a design: `fr.series` along a current path, branches and changeovers and wire colours.
- [Handle methods and layout hints (`fr`)](fransys-keywords-handles/index.md): This page has one table for each handle method and each `d.layout.*` hint: each named keyword, its default, its effect and an example fragment.
- [Connection calls (`fr`)](fransys-keywords-connections/index.md): One table for each connection call: each keyword, its default, its effect and an example.
- [Write a unit (`fr`)](fransys-units/index.md): A unit is a released, independently built part of a design, such as a board or a cabinet.
- [Building a design (`fr`)](fransys-build/index.md): `fr.build`, `fr.check` and `fr.write` are the three pipeline functions.
- [Settings (`fr`)](fransys-settings/index.md): This page holds the settings of one build: `fr.settings`, the consumer's TOML file, the paper per drawing type, and the `SettingsError` a wrong key raises.
- [Release and verify a frozen baseline (`fr`)](fransys-release-baseline/index.md): A release writes a frozen baseline into a folder you commit.
- [Rows, columns and printed texts (`fr`)](fransys-reading-rows/index.md): This page covers `fr.derive`, the facade's read-only layer.
- [Records, lookups and ratings (`fr`)](fransys-reading-records/index.md): This page covers the records that describe a model's structure, the lookups that find them, and the ratings and currents that say what a circuit may carry.
- [Names and types (`fr`)](fransys-keywords/index.md): This page lists the public names of the facade's handles and signal types, then the keyword arguments of the record constructors.
- [`fr` functions](fransys-keywords-output/index.md): This page has one table for each `fr.*` function: each named keyword, its default, its effect and an example call fragment.
- [Other `fr` names](fransys-other/index.md): The `fr` names that no guide page names on its own.
- [Records, lookups and ratings (`fr.derive`)](derive-reading-records/index.md): This page covers the records that describe a model's structure, the lookups that find them, and the ratings and currents that say what a circuit may carry.
- [Other `fr.derive` names, functions](derive-other-functions/index.md): The `fr.derive` names that no guide page names on its own.
- [Other `fr.derive` names, classes](derive-other-classes/index.md): The `fr.derive` names that no guide page names on its own.
- [Other `fr.derive` names, constants](derive-other-constants/index.md): The `fr.derive` names that no guide page names on its own.
