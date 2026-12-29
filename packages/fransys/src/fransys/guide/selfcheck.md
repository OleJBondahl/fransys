# Check a design against the engineer's list

> Offline copy. Read the official docs for your version at https://fransys.bondahl.no/X.Y.Z/ (X.Y.Z is `fransys.__version__`), or https://fransys.bondahl.no/X.Y.Z/llms.txt. Use this copy only offline.

Read your design against this list before you build it, and again after. It is a reading list,
not a tool: a build that passes can still break an item, so each one is yours to check.

Needs: a design written with the method in [Design a circuit the way an engineer does](engineer.md).

## The list

1. Every load has a current path from a supply pole, through the load, to that supply's return.
2. Every potential has a source: a supply, a fed terminal or a contact. No chain of loads is
   fed by nothing.
3. No connection point takes more conductors than it is built for. Many loads on one potential
   go to a bridged run of a terminal strip, one free point each, or into one `fr.parallel`.
4. Members are parallel only where each shares both points, above and below. Members that share
   one point only are one `fr.series` each, from that point to their own end. Members that share
   no point are separate series.
5. Each part does its own role, at its rated voltage and current. A lamp is not a fuse holder,
   and a signal relay does not switch a motor.
6. PE: `fr.earth` joins real PE pins only. A cable's green-yellow core lands on PE. No other
   conductor uses a PE pin.
7. A terminal, a bridge or a rail exists only where one is built. Bridges stay in the terminal
   table.
8. No device is wired to itself, and no series starts and ends on one connection point.
9. Poles match: a three-phase load takes all three phases, and a coil takes both its ends.
10. One function block per circuit. A location is a place, never a circuit.
11. No refused feature is used: a mate, a harness inside a unit or a connected cable screen. A build
    refuses each with an ERROR (findings-validators.md).

## Related

- [Design a circuit the way an engineer does](engineer.md): the method this list checks.
- [Worked examples](examples.md): whole circuits to compare yours with.
- [Building a design](build.md): the findings a build reports.
