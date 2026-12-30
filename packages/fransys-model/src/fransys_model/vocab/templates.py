"""Vocabulary: type-level kinds declared on a `Part` (design/vocabulary.md 6, "Type level"; 7)."""

from typing import TYPE_CHECKING, Any

from fransys_model.elecdef import ActuatorKind, ConductorMark, LinkKind, Side, TerminalRole
from fransys_model.kernel import AuthoringKey, Id, SchemaError, Value, record

from .enums import Energy, FunctionKind, PartCategory, ProtectionType, TerminalBoundary
from .wiring_rows import WiringRow

if TYPE_CHECKING:
    from .connectivity import Conductor, Interlock, Mate, Node, RailGroup


def _holder(found: Node | Conductor | Interlock | Mate | RailGroup | InternalLink | FunctionTemplate) -> Id[Any] | None:
    """The id of the record that refuses, for its error; `None` if it is not even an `Id`."""
    return found.id if type(found.id) is Id else None


def _order_ends(found: Conductor | Interlock | Mate | InternalLink, kind: str, refusal: str) -> None:
    """Store the ends `a` and `b` of `found` in id order; the same end twice is refused.

    Ends that are not `Id`s are left as they are: `freeze()` reports them.
    """
    first, second = found.a, found.b
    if type(first) is not Id or type(second) is not Id:
        return
    if first == second:
        raise SchemaError(refusal, kind=kind, record_id=_holder(found))
    if second < first:
        object.__setattr__(found, "a", second)
        object.__setattr__(found, "b", first)


@record(kind="part_library")
class PartLibrary:
    """A part library and its version: the provenance of the `Part`s it supplied (vocabulary.md).

    Example: `PartLibrary(name="invented-parts", version="1.4.0")` with key
    `("part_library", "invented-parts")`. The name and version live only here; a `Part`
    holds the id. Two libraries of one name with different versions are
    `PART_LIBRARY_VERSION_CONFLICT`.
    """

    id: Id[PartLibrary]
    key: AuthoringKey
    name: str
    version: str
    ext: frozendict[str, Value] = frozendict()


@record(kind="part")
class Part:
    """A catalog type: the only home of an MPN (vocabulary.md 6 and foundations.md 2.1).

    Example: the invented relay example (design/examples.md 11) is one `Part`
    (`class_code="K"`) shared by every `-K1`, `-K2`, ... `Item`, so the MPN is never typed twice.
    Guarded by `part_conformance`, which checks every referencing `Item` matches its templates.
    `library` names the part library that supplied it, `None` for a part authored in
    Python. `operated_by` says what operates its contacts as sold (parts-0020);
    `None` means not stated. `catalogue_description` is the maker's catalogue wording, apart from
    `description` (which is BOM text); `None` means the part has none and the Wago export uses
    `description` (WAGO-CDP, designer R1821).
    `mpn` and `manufacturer` are both `None` for a part with no MPN, keyed by its library and file stem.
    """

    id: Id[Part]
    key: AuthoringKey
    mpn: str | None
    manufacturer: str | None
    description: str
    category: PartCategory
    class_code: str
    library: Id[PartLibrary] | None = None
    operated_by: ActuatorKind | None = None
    catalogue_description: str | None = None
    value: str = ""
    ext: frozendict[str, Value] = frozendict()


@record(kind="function_template")
class FunctionTemplate:
    """A function every instance of a `Part` has (design/vocabulary.md 6, 7).

    Example: the relay `Part` declares `FunctionTemplate`s `coil`, `no_1`, `co_1`
    (design/examples.md 11); `instantiate` stamps one `Function` per template onto
    each `Item`.
    Guarded by `part_conformance`. `protection_type` is the device type of a protection function
    (decision model-0127; F3): `None` means not declared. `energy` says which way energy flows
    through a `supply` or `load` function (decision model-0131): `None` means the kind's default.
    `box_side` (`"top"` or `"bottom"`, decision model-0449) pins every pin of the function to one box side.
    """

    id: Id[FunctionTemplate]
    key: AuthoringKey
    part: Id[Part]
    name: str
    kind: FunctionKind
    protection_type: ProtectionType | None = None
    energy: Energy | None = None
    box_side: str | None = None
    ext: frozendict[str, Value] = frozendict()

    def __post_init__(self) -> None:
        """Refuse a `protection_type` on a function that is not `kind = protection`."""
        if self.protection_type is not None and self.kind is not FunctionKind.PROTECTION:
            msg = "only a protection function has a protection type"
            raise SchemaError(msg, kind="function_template", record_id=_holder(self))
        if self.energy is not None and not self.kind.carries_energy:
            msg = "only a supply or load function has an energy direction"
            raise SchemaError(msg, kind="function_template", record_id=_holder(self))


@record(kind="port_template")
class TerminalTemplate:
    """A pin of a `FunctionTemplate` (design/vocabulary.md 6, 7).

    Example: the relay's `coil` template declares `TerminalTemplate`s `A1` and `A2`
    (design/examples.md 11). Guarded by `part_conformance`. `marking` is the part's
    own pin marking (decision model-0053; F2): `None` means "print the port's name", `""` means "print
    nothing", any other string is printed as given. `side` (elecdef `Side.A`: line, `Side.B`: load) and `conductor_mark` are the
    pin's facts (decision model-0126; F9): which side of a switching device it is on, and its
    IEC 60445 conductor designation. `source_row` (model-0260) is the wiring row a pin sources,
    for a drive's output or a PSU's secondary; its `Terminal` carries a copy. `None` means not
    stated. `pin_role` is the pin's elecdef role (PE, COMMON, BREAK, MAKE ...), `None` if not stated.
    `clamping_units` (R7459) counts the clamping units on this side of one terminal; `None` is one.
    `joins` (decision parts-0017; HA4) is a header pin's function port, on the same part: the two
    are one pin with no conductor between, and net closure joins them. `connector` and `connector_pin`
    (model-0448) name the connector pin a port sits at; unlike `joins` they close no net.
    """

    id: Id[TerminalTemplate]
    key: AuthoringKey
    function: Id[FunctionTemplate]
    name: str
    boundary: TerminalBoundary
    marking: str | None = None
    pin_role: TerminalRole | None = None
    side: Side | None = None
    conductor_mark: ConductorMark | None = None
    clamping_units: int | None = None
    source_row: WiringRow | None = None
    joins: Id[TerminalTemplate] | None = None
    connector: Id[FunctionTemplate] | None = None
    connector_pin: str | None = None
    ext: frozendict[str, Value] = frozendict()


@record(kind="internal_link")
class InternalLink:
    """Connectivity inside a part, between two `TerminalTemplate`s (vocabulary.md and connectivity.md).

    Example: the relay's `co_1` template links `11`-`14` and `12`-`14` as `SWITCHED`
    (examples.md 11); a fuse part links its two end ports as `CONDUCTIVE`, joining net
    closure. Read by `derive.closure`.
    """

    id: Id[InternalLink]
    key: AuthoringKey
    a: Id[TerminalTemplate]
    b: Id[TerminalTemplate]
    kind: LinkKind
    closed_at_rest: bool | None = None
    ext: frozendict[str, Value] = frozendict()

    def __post_init__(self) -> None:
        """Store the ends in id order; refuse one end twice or a `rest` on a link not switched."""
        _order_ends(self, "internal_link", "an internal link joins two different port templates")
        if self.closed_at_rest is not None and self.kind is not LinkKind.SWITCHED:
            msg = "only a switched internal link has a rest state"
            raise SchemaError(msg, kind="internal_link", record_id=_holder(self))
