# Ratings and part records

> Offline copy. Read the official docs for your version at https://fransys.bondahl.no/X.Y.Z/ (X.Y.Z is `fransys.__version__`), or https://fransys.bondahl.no/X.Y.Z/llms.txt. Use this copy only offline.

This page covers the ratings and records a part file states, which say what a circuit may carry.

`fr.CONTROL`, `fr.SIGNAL` and `fr.GENERIC` are short names for the control, signal and generic net classes, the kinds of signal a net carries.

## Ratings and currents

- `fr.elecdef.Rating` says what a function or a part is rated for: `voltage`, `current` (each a tuple of `fr.elecdef.Range`, one per current kind in its `at`), `power_loss` and the other elecdef fields. A field is empty or `None` when the datasheet gives no value. A protective device's breaking figures are not in the `Rating`: they are the elecdef `Fuse` or `CircuitBreaker` of its `BlockFacet`. The model checks the types only; comparing a rating with the plant is a check's job.

## Part records

- `fr.elecdef.ActuatorKind` is what operates a part's contacts; a part file states `push`, `mushroom`, `turn` or `position` (`operated_by`).
- `fr.elecdef.Block` is the base of every block; it refuses a figure of the wrong kind at construction.
- `fr.elecdef.ConductorMark` is a phase, the neutral, a DC pole, the mid point or protective earth.
- `fr.elecdef.TerminationPoint` is one connection point: technology, conductor range, strip length and torque.
- `fr.elecdef.ContactForm` is the switching form of a contact.
- `fr.elecdef.Gender` is the gender of a connector.
- `fr.elecdef.Link` joins the two pins named by `markings`; `closed_at_rest` is for a switched link.
- `fr.elecdef.LinkKind` says how two pins of a part are joined.
- `fr.elecdef.OutputKind` is a digital output stage.
- `fr.elecdef.Side` says which side of a part a pin is on.
- `fr.elecdef.pair_poles` returns the poles of the pins no link joins, protective earth left out; an odd number pairs with the next.
