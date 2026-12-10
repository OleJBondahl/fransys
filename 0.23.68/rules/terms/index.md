# Terms

Each term below is defined in our own words. A word in a definition that links here is defined here too.

| Term | Definition | Compatible with |
|---|---|---|
| Document | A document is the set of pages built from a [preset](#preset) for one subject, written to one PDF. |  |
| Preset | A preset is a named default set of [page kind](#page-kind)s for a [document](#document), such as the cabinet schematic. |  |
| Page kind | A page kind is one type of page from a closed list that a [document](#document) can hold, such as the cover, the schematic or the bill of materials. |  |
| Schematic | A schematic is a [page kind](#page-kind) that draws the devices of one [unit](#unit) as symbols and their wires as lines, so each connection can be followed. |  |
| Unit | A unit is a group of devices, units and wires that is built and drawn as one piece, such as a cabinet or a board. |  |
| Finding | A finding is one reported problem in what the engineer wrote or in a drawing check, returned with its severity and never raised. |  |
| Export | An export is a file that the write call puts in the output folder for an engineer to open or send, such as a PDF or a CSV list. |  |
| Terminal strip | A terminal strip is a row of terminals under one designation, mounted side by side, where each terminal takes the conductors of its connection points. |  |
| Rail | A rail is a [terminal strip](#terminal-strip) that the engineer flags as carrying one potential, such as 24 V, and that draws as that potential's [power symbol](#power-symbol). | IEV 151-12-30 (busbar) |
| Power symbol | A power symbol is a drawn mark for one potential, such as 24 V or earth, that stands for a real terminal or screw reached by a wire. |  |
| Bridge | A bridge is a link between two adjacent terminals of a [terminal strip](#terminal-strip) that joins their potentials and is shown in the terminal table only. |  |
| Ground | Ground is the zero-volt reference potential of a supply, and it is not earth, which is the protective conductor PE. |  |
| Junction dot | A junction dot is a dot on a drawing where two wires join, and it stands for a real connection between different wires. |  |
| Reference | A reference is a pair of matching marks on two places of a drawing that stand for one wire, used where routing finds no path. |  |
| Spare | A spare is a declared unused function or terminal of a device that draws no symbol and is named in one information finding. |  |
| Part file | A part file is one TOML file that states one part with its functions and connection points, kept in a [part library](#part-library). |  |
| Part library | A part library is a folder of [part file](#part-file)s and a library file, shipped as a Python package that holds data and no code. |  |
| Circuit breaker | A circuit breaker: current, trip curve and breaking capacities, pole pins, auxiliaries. |  |
| Contactor | A contactor: a coil, MAKE main contacts numbered MAIN 1..n, then auxiliaries AUX 1..n. |  |
| Relay | A relay: a coil and contacts numbered 1..n on every read (the timer scheme for a timer). |  |
| Fuse | A fuse: system, class, current, voltage, breaking capacity, i2t and its two pins. |  |
| Motor overload relay | A motor overload relay: main pins per pole, then auxiliaries numbered OVERLOAD. |  |
| Power supply | A power supply: input, output figures and OK contact; the pins are read on every access. |  |
| Terminal block | A terminal block: its levels, the connection on each side and its mounting. |  |
