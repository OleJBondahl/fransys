"""Values of the placer core, flow side: columns, fans, blocks and the stage 4 result.

Frozen plain data over `values`; outputs.py holds the placement, route, text and layout values,
and jsonform.py gives every value here a JSON form. Lengths are in G.
"""

from dataclasses import dataclass, field
from itertools import pairwise
from typing import Literal, NamedTuple
lazy from collections.abc import Iterable, Iterator, Mapping

lazy from .values import Box, Finding, Net, Orientation, PageSpec, PinRef

EndKind = Literal["biased", "boxpin", "boundary", "fan", "crosslink", "join", "open"]

BlockKind = Literal["box", "fan", "column"]

Seat = Literal["none", "beside"]


@dataclass(frozen=True, slots=True)
class Cell:
    """One symbol in a lane; top_pin is on the head side and bottom_pin on the foot side."""

    sym: str
    orient: Orientation
    top_pin: str | None
    bottom_pin: str | None
    hold: int = 0  # G of extra gap above the cell


@dataclass(frozen=True, slots=True)
class Lane:
    """Cells from head to foot; offset is the lane's x against lane 0 of its column."""

    cells: tuple[Cell, ...]
    offset: int


@dataclass(frozen=True, slots=True)
class End:
    """A lane's end: biased, boxpin, boundary, fan, crosslink, join or open.

    lane is the index into the column's lanes a boxpin end belongs to.
    """

    kind: EndKind
    net: str | None = None
    pin: PinRef | None = None
    fan: str | None = None
    lane: int | None = None

    @property
    def is_join(self) -> bool:
        """The one place that asks whether an end is a folded member's join."""
        return self.kind == "join"

    @property
    def under_trunk(self) -> bool:
        """The one place that asks whether a box-pin end is a fan's first leg: it hangs under the trunk and the fan draws it."""
        return self.lane is not None and self.fan is not None  # only a box-pin end carries a lane


class BoxEnd(NamedTuple):
    """A box-pin end of a column: its lane, the box pin, whether it is a foot (else a head) and its net."""

    lane: int
    pin: PinRef
    foot: bool
    net: str
    trunk: bool = False  # the end is a fan's first leg, which hangs under the trunk


@dataclass(frozen=True, slots=True)
class Column:
    """width and height are a cache of the cells' extent; width spans the full footprints."""

    id: str
    lanes: tuple[Lane, ...]
    heads: tuple[End, ...]
    feet: tuple[End, ...]
    height: int
    width: int
    hops: tuple[tuple[str, ...], ...] = ()

    @property
    def box_pins(self) -> tuple[BoxEnd, ...]:
        """The one place that asks which box pins the column's ends meet: heads first, then feet."""
        return tuple(
            BoxEnd(e.lane, e.pin, foot, e.net or "", e.under_trunk)
            for foot, ends in ((False, self.heads), (True, self.feet))
            for e in ends
            if e.kind == "boxpin" and e.pin is not None and e.lane is not None
        )

    @property
    def is_chain(self) -> bool:
        """The one place that asks whether a column is a chain of boxes."""
        return bool(self.hops)


def facing(a: Cell, b: Cell) -> tuple[PinRef, PinRef] | None:
    """The pins two consecutive cells of a lane turn to each other, None when one has none."""
    return (PinRef(a.sym, a.bottom_pin), PinRef(b.sym, b.top_pin)) if a.bottom_pin and b.top_pin else None


def one_net(pins: tuple[PinRef, PinRef], net_of: Mapping[PinRef, str]) -> bool:
    """True when both pins stand on one net, so a wire or a cell joins them."""
    return pins[0] in net_of and net_of[pins[0]] == net_of.get(pins[1])


def lane_pair(a: Cell, b: Cell, net_of: Mapping[PinRef, str]) -> tuple[PinRef, PinRef] | str:
    """The one lane-pair rule: the facing pins of two consecutive cells when one net joins them, else why no wire does."""
    if not (pins := facing(a, b)):
        return "no pin facing the other"
    if pins[0] not in net_of or pins[1] not in net_of:
        return "a facing pin on no net"
    return pins if one_net(pins, net_of) else "different nets"


def tagged_pairs(nets: Iterable[Net]) -> set[tuple[str, frozenset[PinRef]]]:
    return {(n.id, frozenset(t)) for n in nets for t in n.tagged}


def hop_wires(
    col: Column, net_of: Mapping[PinRef, str], net_pins: Mapping[str, tuple[PinRef, ...]]
) -> Iterator[tuple[int, Cell, Cell, str, PinRef | None, PinRef | None]]:
    """Each other net of a chain hop: (pair index, upper cell, lower cell, net, its pin on each); a pin is None when unplaced.

    The lane's own wire draws the anchor net. Placement counts these wires and route draws them.
    """
    cells = col.lanes[0].cells if col.is_chain else ()
    for i, ((a, b), nets) in enumerate(zip(pairwise(cells), col.hops, strict=False)):
        anchored = net_of.get(PinRef(a.sym, a.bottom_pin or ""))
        for net in (n for n in nets if n != anchored):
            pins = net_pins.get(net, ())
            yield i, a, b, net, next((r for r in pins if r.sym == a.sym), None), next((r for r in pins if r.sym == b.sym), None)


@dataclass(frozen=True, slots=True)
class Reach:
    """The end of a lane when the tap at `pin` is its outermost live tap (`Trunk.reach`, R3982).

    `side` is 0 for the left end and 1 for the right, `lane` the lane index (0 for a plain fan), `at` the tap's x and `end` the end's x.
    `arrowed`: the end is held where a cut end's marker stood, so it falls back to `at` once that cut end is withdrawn.
    """

    side: int
    lane: int
    pin: PinRef
    at: int
    end: int
    arrowed: bool = False


@dataclass(frozen=True, slots=True)
class Attach:
    """Where a trunk meets a lane: pin of cell `cell` in lane `lane`; column None is a box pin.

    `pole` is a lane index, a value the caller passes; `lane` is the column's own index.
    `net` is the net the attach joins, set once when the fan is drafted; always given.
    """

    column: str | None
    lane: int
    cell: int
    pin: PinRef
    pole: int = 0
    net: str = field(kw_only=True)

    @property
    def node(self) -> str:
        """The unit this end stands on: its column, else its box symbol."""
        return self.column or self.pin.sym


def is_bundle(lanes: int) -> bool:
    """True for two or more lanes: a bundle (layout-0552)."""
    return lanes > 1


type Rooms = dict[tuple[str, str], tuple[tuple[str | None, Attach, Box], ...]]  # `end_rooms`
type Lacks = tuple[tuple[str | None, int], ...]  # `room_lacks`


@dataclass(frozen=True, slots=True)
class Fan:
    """A trunk: drivers drop to it from above, legs hang from it; side says where it lies."""

    id: str
    nets: tuple[str, ...]
    drivers: tuple[Attach, ...]
    legs: tuple[Attach, ...]
    hub: str | None
    lanes: int
    side: str
    head: Attach | None = None

    @property
    def attached(self) -> tuple[Attach, ...]:
        """Every end of the trunk: drivers, then legs."""
        return (*self.drivers, *self.legs)

    @property
    def bundled(self) -> bool:
        """True for a fan of two or more lanes: a bundle (layout-0552)."""
        return is_bundle(self.lanes)


@dataclass(frozen=True, slots=True)
class CrossLink:
    """A net that crosses between column ends, given by its attachments."""

    net: str
    ends: tuple[Attach, ...]
    tagged: bool = False  # layout-0440: drawn as a tag pair, never routed
    part: int = 0  # the ink part of its net on one page: parts of a net are foreign wires to each other (layout-0635)

    @property
    def key(self) -> str:
        """The key the page's wire map holds this link under: the net, and a part after the first."""
        return f"{self.net}\x00{self.part}" if self.part else self.net


@dataclass(frozen=True, slots=True)
class BiasedEnd:
    """A pin that prefers an end of its chain, with its rank among the biased ends."""

    sym: str
    pin: str
    rank: int


@dataclass(frozen=True, slots=True)
class Stand:
    """Where one box that no column holds by hanging stands (BOX-BY-ITS-PINS): on its host's pins, or as a card."""

    box: str
    kind: Literal["on-pins", "card"]
    host: str | None = None
    over: bool = False  # the hung box stands above its host, its pins on S
    wires: tuple[tuple[str, str], ...] = ()  # (box pin, host pin), in the box's marking order
    touch: bool = False  # the box meets its host's mating edge: no wire, no gap (MATE-TOUCHING)


@dataclass(frozen=True, slots=True)
class FlowGraph:
    """The flow after stage 2: columns, fans, cross links, biased ends, drawn."""

    columns: tuple[Column, ...]
    fans: tuple[Fan, ...]
    cross_links: tuple[CrossLink, ...]
    biased: tuple[BiasedEnd, ...]
    drawn: tuple[str, ...]
    findings: tuple[Finding, ...] = ()
    joined: frozenset[frozenset[str]] = frozenset()  # symbol pairs of lane cells with no facing pin: a cross-link joins them (layout-0482)
    stands: tuple[Stand, ...] = ()  # one answer per box (`topology_stand.box_stands`)


@dataclass(frozen=True, slots=True)
class Block:
    """pin_edges maps a card's pin to the edge it uses; id is opaque, read kind and anchor.

    seat: "beside" a column-less card stage 3 seated, "none" every other block (layout-0288);
    stage 4 cuts no other column-less card.
    """

    id: str
    kind: BlockKind
    columns: tuple[str, ...]
    anchor: str | None
    fan: str | None
    group: str | None
    height_est: int
    keep_whole: bool
    forced_break_before: bool
    seat: Seat
    pin_edges: tuple[tuple[str, str], ...] = ()
    fixed_order: bool = False
    rise: int = 0
    row: int = 0  # the measured row the rise was read in
    run: str | None = None  # the run of touching pairs that shares its rows (MATE-TOUCHING)

    @property
    def holds_box(self) -> bool:
        """The one place that asks whether a block stands on a box symbol."""
        return self.anchor is not None


def block_id(kind: str, name: str) -> str:
    """The id of a block of `kind` named by its anchor or first column: the one place that makes it, never read back."""
    return f"{kind}:{name}"


@dataclass(frozen=True, slots=True)
class BlockList:
    """The blocks of the problem, with the findings raised while building them."""

    blocks: tuple[Block, ...]
    findings: tuple[Finding, ...] = ()


@dataclass(frozen=True, slots=True)
class CutResult:
    """The spec, plus the flow and blocks after tall-column cuts; later stages read these."""

    spec: PageSpec
    flow: FlowGraph
    blocks: BlockList
    where: Mapping[str, int] = field(kw_only=True, default=frozendict())  # the page of each column and symbol
    row_tags: frozenset[str] = frozenset()  # fan ids a row, page or height cut wraps: routing draws their wire, no trunk (layout-0529)
