"""Vocabulary: connectivity kinds (design/vocabulary.md 6 "Connectivity", 8)."""

from fransys_model.elecdef import ConductorMark
from fransys_model.kernel import AuthoringKey, Id, SchemaError, Value, record

from .aspects import AspectNode
from .core import Function, Item, Terminal, Unit
from .enums import ConductorKind, NetClass
from .templates import _holder, _order_ends


@record(kind="net")
class Node:
    """Declared intent: a set of ports that are one potential or one signal.

    Example: a 24V supply net names the PSU `+` port and every load's supply port.
    N-ary; `ports` is a set, stored sorted by id. `potential` names the rail this net
    is (`"L1"`, `"24V"`, `"0V"`, `"PE"`); `None` is an ordinary net. It is a fact about
    the plant, read by wire-colour rules and ladder discovery.

    Guarded by `validators.connectivity` (`NODE_UNREALISED`).
    """

    id: Id[Node]
    key: AuthoringKey
    name: str | None
    net_class: NetClass
    ports: tuple[Id[Terminal], ...]
    potential: str | None = None
    ext: frozendict[str, Value] = frozendict()

    def __post_init__(self) -> None:
        """Store `ports` in id order; a port listed twice is refused.

        Anything that is not a tuple of `Id`s is left as it is: `freeze()` reports it.
        """
        ports = self.ports
        if type(ports) is not tuple or not all(type(port) is Id for port in ports):
            return
        ordered = tuple(sorted(ports))
        if len(set(ordered)) != len(ordered):
            msg = "a net lists a port twice"
            raise SchemaError(msg, kind="net", record_id=_holder(self))
        object.__setattr__(self, "ports", ordered)


@record(kind="conductor")
class Conductor:
    """Realisation: an exactly-two-ended physical connection.

    Example: one core of the invented cable `W012` example is
    a `Conductor(kind=CORE, carrier=<the cable item>)` between a transmitter's port and
    a terminal's `EXTERNAL` port. `a`/`b` are stored in id order; direction is not a
    fact.

    Node membership lives only in `Node.ports`: a conductor carries
    no net of its own. Guarded by `validators.connectivity` and `validators.cables`.
    `unit` is the unit it was written in, as `Item.unit`; a core has none: its cable has the unit.
    """

    id: Id[Conductor]
    key: AuthoringKey
    a: Id[Terminal]
    b: Id[Terminal]
    kind: ConductorKind
    carrier: Id[Item] | None
    block: Id[AspectNode] | None = None
    unit: Id[Unit] | None = None
    ext: frozendict[str, Value] = frozendict()

    def __post_init__(self) -> None:
        """Store the ends in id order; the same port at both ends is refused."""
        _order_ends(self, "conductor", "a conductor joins two different ports")


@record(kind="mate")
class Mate:
    """Two CONNECTOR or TERMINAL functions plugged together; equal-named ports become conductive.

    Example: a harness housing's connector `Function` mates with a board-edge
    connector `Function` (design/examples.md 11); net closure runs through the mate
    into the board net. `a`/`b` are stored in id order; direction is not a fact. Read by
    `derive.facts.mates`.
    """

    id: Id[Mate]
    key: AuthoringKey
    a: Id[Function]
    b: Id[Function]
    ext: frozendict[str, Value] = frozendict()

    def __post_init__(self) -> None:
        """Store the ends in id order; the same function at both ends is refused."""
        _order_ends(self, "mate", "a mate joins two different functions")


@record(kind="interlock")
class Interlock:
    """Two devices that a mechanical interlock keeps from closing together; never a conductor (R7325).

    `a`/`b` are the devices' items, stored in id order; direction is not a fact.
    """

    id: Id[Interlock]
    key: AuthoringKey
    a: Id[Item]
    b: Id[Item]
    ext: frozendict[str, Value] = frozendict()

    def __post_init__(self) -> None:
        """Store the ends in id order; the same device at both ends is refused."""
        _order_ends(self, "interlock", "an interlock joins two different devices")


@record(kind="junction")
class Junction:
    """A place where one wire meets another: one terminal, and the device terminal it joins.

    Example: a branch at `-S1:NC` splits the wire to `-S2:NO` at a junction. It has no designation
    and no part (decision 0487-R). `item` holds its one terminal; `at` is the terminal it prints as.
    """

    id: Id[Junction]
    key: AuthoringKey
    item: Id[Item]
    at: Id[Terminal]
    ext: frozendict[str, Value] = frozendict()


@record(kind="rail_group")
class RailGroup:
    """One bridged group of terminals the engineer declared a power rail (model-0394).

    Example: the 24 V strip `X2`, terminals 1 to 4 bridged, flagged `rail=fr.L_PLUS`. A flagged
    terminal draws as the power symbol of its `mark` and prints `name`. `terminals` are
    stored in id order. Read by `derive.is_rail_terminal`.
    """

    id: Id[RailGroup]
    key: AuthoringKey
    terminals: tuple[Id[Item], ...]
    mark: ConductorMark
    name: str
    ext: frozendict[str, Value] = frozendict()

    def __post_init__(self) -> None:
        """Refuse an empty group."""
        if not self.terminals:
            msg = "a rail group holds at least one terminal"
            raise SchemaError(msg, kind="rail_group", record_id=_holder(self))
