"""Values of the placer core, input side: the problem, the options, stage 1 to 4 outputs.

Frozen plain data; outputs.py holds the placement, route, text and layout values, and
jsonform.py gives every value here a JSON form. Lengths are in G; x grows right, y down.
"""

from dataclasses import dataclass, field
from decimal import Decimal
from enum import StrEnum
from typing import Literal, NamedTuple
lazy from collections.abc import Mapping

lazy from .annex_values import Annex, CableCore
lazy from .series_values import Series
lazy from .sym_values import Sym

XY = tuple[int, int]

Side = Literal["N", "E", "S", "W"]
Orientation = Literal["R0", "R90", "R180", "R270", "MR0", "MR90", "MR180", "MR270"]


class Leg(NamedTuple):
    """A split leg: the way it goes (0: the wire turns at the dot), the grids it runs past an outer pin and the row of its box."""

    way: int
    past: int = 0
    rows: int = 1


class RefKind(StrEnum):
    """What a reference is; read through `ref_kind.kind_of`, the one reader (layout-0292)."""

    TAG = "tag"
    ARROW = "arrow"
    STUB = "stub"


class Carrier(StrEnum):
    """How a conductor end is carried at its near pin (CORE-ACCOUNT): by a wire, by a pair reference between its pieces, or by a stub."""

    WIRE = "wire"
    ARROW = "arrow"
    STUB = "stub"


class StandClass(StrEnum):
    """Where a reference end stands, decided with the end at the cut (CUT-LEDGER CL2): at its pin, at its fan's trunk end, or below its lane."""

    PIN = "pin"
    TRUNK_END = "trunk_end"
    LEG = "leg"


class RowTerm(StrEnum):
    """The term that set a placed row's height: its symbols, the markers hung at them, its trunks' room or its annexes (R1939).

    Members are in tie order: of equal reaches the earlier member wins (`row_measure.row_term`).
    """

    BODY = "body"
    MARKER_ROOM = "marker_room"
    STUB = "stub"
    ANNEX = "annex"


WireKind = Literal["straight", "drop", "riser", "trunk", "routed", "join", "lead"]
FindingCode = Literal[
    "CARD_OVERFULL",
    "NO_CELL",
    "LANE_WIRE_DROPPED",
    "NO_BLOCK",
    "BLOCK_NOT_PLACED",
    "ALIGN_DROPPED",
    "WIRE_AS_REFERENCE",
    "PAGE_OVERFLOW",
    "LABEL_NO_ROOM",
    "OUTLINE_NO_ROOM",
    "OUTLINE_SPLIT",
    "SHEET_OVERFLOWS",
    "ORDER_NOT_DRAWN",
    "FILL_UNDER_MIN",
    "WIDER_THAN_PAGE",
    "REFERENCE_UNPLACED",
    "CONNECTION_NOT_ACCOUNTED",
    "WIRE_MEETS_NODE",
    "TAG_ACROSS_BODY",
    "PLACEMENT_PROBLEM",
]


@dataclass(frozen=True, slots=True)
class Box:
    """A rectangle; relative to a symbol origin at R0 unless a field says absolute."""

    x: int
    y: int
    w: int
    h: int


def g_text(units: int) -> str:
    """`units` layout units (eight to a G) as the engineer's G, an exact decimal: 2468 is "308.5", 960 is "120"."""
    return f"{Decimal(units) / 8:f}"


@dataclass(frozen=True, slots=True)
class Size:
    """A width and height, in G."""

    w: int
    h: int


@dataclass(frozen=True, slots=True, order=True)
class PinRef:
    """A pin of one symbol, named by the symbol id and the pin id."""

    sym: str
    pin: str


@dataclass(frozen=True, slots=True)
class Pin:
    """Fact 1: side is the way a wire leaves; node indexes Sym.nodes; end_bias < 0 heads, > 0 feet.

    end_rank orders the biased ends among themselves, a smaller rank first.
    `mating` is the id of the pin of the same symbol at its mating face, where a mated pin's stub stands; None when it has none.
    `input_of` names the function a pin takes energy into, the same value on each of its pins; None for any other pin (R6971).
    """

    id: str
    side: Side
    dx: int
    dy: int
    node: int
    end_bias: int = 0
    end_rank: int = 0
    mating: str | None = None
    input_of: str | None = None


@dataclass(frozen=True, slots=True)
class BoxSpec:
    """Fact 16: movable pins in printed-marking order; `lead` is the body before the first pin, `tail` the room past each N and S pin."""

    order: tuple[str, ...]
    lead: int
    tail: Mapping[str, int]

    def past(self, pin: str, at: int) -> int:
        """The body's width up to its room past `pin`, which stands `at` past the first pin."""
        return self.lead + at + self.tail[pin]


@dataclass(frozen=True, slots=True)
class Bundle:
    """Nets with one id travel as one trunk; `pole` is the lane index the caller passes for it.

    `form` names what the trunk is (the caller's word); `Options.trunk_forms` lists those that always trunk.
    """

    id: str
    pole: int
    form: str = ""


@dataclass(frozen=True, slots=True)
class CutEnd:
    """A pin whose net continues outside the set."""

    pin: PinRef


@dataclass(frozen=True, slots=True)
class Net:
    """A net: its id, pins, bundle, unit-crossing facts, `cut` ends off the set, `tagged` links, `apart` pairs as tag pairs.

    `legless` holds the pins whose leg found no line (R3472).
    """

    id: str
    pins: tuple[PinRef, ...]
    bundle: Bundle | None = None
    crosses_unit: bool = False
    cut: tuple[CutEnd, ...] = ()
    tagged: tuple[tuple[PinRef, ...], ...] = ()
    apart: tuple[tuple[PinRef, ...], ...] = ()
    legless: tuple[PinRef, ...] = ()


@dataclass(frozen=True, slots=True)
class Unit:
    """A unit: its id, its parent unit, and the pins on its boundary."""

    id: str
    parent: str | None
    boundary: tuple[PinRef, ...]


@dataclass(frozen=True, slots=True)
class Facts:
    """Problem facts: groups kept whole, units, mated pins, series, page-free far ends, the model's required pin groups, connector boxes.

    `far_ends` has no default: a problem states its conductors (`far_ends=()` when it has none), so a missing fact is a TypeError naming the field.
    """

    keep_whole: tuple[frozenset[str], ...] = ()
    units: tuple[Unit, ...] = ()
    mates: tuple[tuple[PinRef, PinRef], ...] = ()
    series: tuple[Series, ...] = ()
    far_ends: tuple[tuple[PinRef, PinRef], ...] = field(kw_only=True)
    groups: tuple[tuple[PinRef, ...], ...] = ()
    hangs: tuple[tuple[str, str], ...] = ()  # (box id, host id): the box hangs on the host (`derive.hangs_on`)
    mated_out: tuple[tuple[PinRef, PinRef], ...] = ()  # mate pairs with one half on the page; only `mating_stands` reads them
    connectors: frozenset[str] = frozenset()  # connector boxes: each joins no two pins (R5572)
    touching: tuple[tuple[PinRef, PinRef], ...] = ()  # (box pin, host pin) of each mate with a unit below: they stand at one point


@dataclass(frozen=True, slots=True)
class Hints:
    """Authored hints; every name is a group or a symbol id, resolved by the builder."""

    group_order: tuple[str, ...] = ()
    order_pairs: tuple[tuple[str, str], ...] = ()
    item_pairs: tuple[tuple[tuple[str, ...], tuple[str, ...]], ...] = ()  # ORDER-DEVICES: symbol ids before, after
    sheets: tuple[tuple[str, ...], ...] = ()  # SHEET-HINT: the groups of each sheet, each on a run of pages of its own

    @property
    def sheet_call(self) -> dict[str | None, int]:
        """A group's sheet call; no entry for a group none names."""
        return {g: i for i, call in enumerate(self.sheets) for g in call}

    frames: tuple[tuple[str, frozenset[str]], ...] = ()  # R900 G9: (unit key, member symbol ids) of each unit frame
    apart: tuple[frozenset[str], ...] = ()  # WHERE-WIRED: a symbol and its repeats, no two on one page


@dataclass(frozen=True, slots=True)
class OutlineRoom:
    """What a unit frame needs of its symbol (R889, R900): the margin off the boxes it holds, the label slot box and the size it never draws below.

    `label` is relative to the frame's top-left corner; the symdef layer copies both fields from the library.
    """

    margin: int
    label: Box
    least: Size
    titles: tuple[tuple[str, int], ...] = ()  # (frame key, title width in G); a frame with no entry keeps the slot width

    def label_of(self, key: str) -> Box:
        """The label box of frame `key`: the slot, as wide as its title when it has one."""
        width = dict(self.titles).get(key) or self.label.w
        return Box(self.label.x, self.label.y, width, self.label.h)


@dataclass(frozen=True, slots=True)
class Pose:
    """How an anchored item sits at a pin; `origin`, `outline` and `port` are relative to it (SB4).

    `port` is where the lead from the pin ends.
    """

    turn: Orientation
    origin: tuple[int, int]
    outline: Box
    port: tuple[int, int]


@dataclass(frozen=True, slots=True)
class Anchor:
    """A one-port item anchored at the end of `pin`: its Pose for each side the pin may leave on."""

    pin: PinRef
    poses: tuple[tuple[Side, Pose], ...]


@dataclass(frozen=True, slots=True)
class PlacementProblem:
    """The placer's input: the area, the symbols, the nets, the facts and the hints.

    `unit` is the drawing set's unit, "" for the root set (R6173): a page finding names it.
    """

    area: Size
    symbols: tuple[Sym, ...]
    nets: tuple[Net, ...]
    facts: Facts
    hints: Hints = field(default_factory=Hints)
    anchors: tuple[Anchor, ...] = ()
    annexes: tuple[Annex, ...] = ()
    unit: str = ""
    cores: tuple[CableCore, ...] = ()
    stranded: frozenset[PinRef] = frozenset()  # box pins whose column off the card lost its wire: it starts a page
    tight: int = 0  # touching pairs each shared row leaves off, after a row too wide for the page or with no room for a frame


@dataclass(frozen=True, slots=True)
class MarkerBoxes:
    """One marker kind's boxes at each orientation: `footprint` places and routes it, `drawn` is what a wire keeps off."""

    footprint: Mapping[Orientation, Box]
    drawn: Mapping[Orientation, Box]


@dataclass(frozen=True, slots=True)
class Options:
    """Design 2.2 with E4: pins spread, justify on; flow is top to bottom (spec ruling)."""

    margin: Size = field(kw_only=True)
    wiring_grid: int = field(kw_only=True)
    wire_min: int = field(kw_only=True)
    box_gap: int = field(kw_only=True)
    column_gap_min: int = field(kw_only=True)
    parallel_pitch: int = field(kw_only=True)  # G between the axes of two parallel branches
    row_gap: int = field(kw_only=True)
    box_pins: str = field(kw_only=True)
    min_fill: float = field(kw_only=True)
    exact_order_limit: int = field(kw_only=True)
    exact_order_nodes: int = field(kw_only=True)
    label_gap: int = field(kw_only=True)  # the distance a designation keeps from a wire
    mark_gap: int = field(kw_only=True)  # the distance a wire marking keeps from its own wire
    # the card's head edge, then its foot edge: pin k of each stands over one x (BOX-SIDES)
    card_edges: tuple[Side, Side] = field(kw_only=True)
    w_tag: float = field(kw_only=True)
    w_arrow: float = field(kw_only=True)
    w_ref: float = field(kw_only=True)
    w_p: float = field(kw_only=True)
    w_f: float = field(kw_only=True)
    w_row: float = field(kw_only=True)
    w_violation: float = field(kw_only=True)
    # round(score.WEIGHTS["b"] / WEIGHTS["d"]): the router trades as the scorer does
    bend_penalty: int = field(kw_only=True)
    crossing_penalty: int = field(kw_only=True)  # round(score.WEIGHTS["x"] / WEIGHTS["d"])
    column_wire_lanes: int = field(kw_only=True)  # grids a column's height holds past its cells
    jog_lanes: int = field(kw_only=True)  # grids a jog at level 0 takes between its two pins
    spare_cells: int = field(kw_only=True)  # grid cells an occupancy keeps past its extent
    reroute_rounds: int = field(kw_only=True)
    share_penalty: int = field(kw_only=True)  # a negotiated round's price of a cell another net holds
    history_step: int = field(kw_only=True)  # added to a shared cell's history after each round
    ripup_worst: int = field(kw_only=True)  # links laid alone again after a negotiation, most crossings first
    label_moves: int = field(kw_only=True)  # standing labels a blocked label may move before the recut (R1479)
    label_recut_limit: int = field(kw_only=True)  # recuts one blocked label asks for before the loop stops asking (R2486)
    recut_limit: int = field(kw_only=True)  # attempts one `widen._recut` makes before the least-excess one stands (R4238)
    route_fallback_rounds: int = field(kw_only=True)  # routing and reference loop bound (R1246)
    solve_rounds: int = field(kw_only=True)  # layouts after the first that hold missed anchor outlines
    widen_rounds_limit: int = field(kw_only=True)  # widen passes before it raises CoreError (R1981)
    # owner 2026-10-18: a designation stands in a corner of its symbol, top left by default
    corner_order: tuple[str, ...] = field(kw_only=True)
    # layout-0305, SB4, R318, R350: each marker kind's keepout boxes in grid units from its origin, by (pin, kind text); the
    # symdef layer measured them. A key `(None, kind)` is the kind's box at any pin, `(pin, kind)` one fitted to that pin's text
    marker_boxes: Mapping[tuple[PinRef | None, str], MarkerBoxes] = field(default_factory=frozendict)
    # R1597: the width (G) of each line a stub prints for the conductor (near pin, far pin), an upper bound that needs no
    # placement, and the box (by orientation) of a stub with that widest width and that many lines; the ledger's lines pick the box
    stub_lines: Mapping[tuple[PinRef, PinRef], tuple[int, ...]] = field(default_factory=frozendict)
    stub_table: Mapping[tuple[int, int], Mapping[Orientation, Box]] = field(default_factory=frozendict)
    # a tag prints one line per target: `tag_lines` maps the number of other ends of its Ref to its printed lines, `tag_table` the lines to its boxes
    tag_lines: Mapping[int, int] = field(default_factory=frozendict)
    tag_table: Mapping[int, MarkerBoxes] = field(default_factory=frozendict)
    # PAGE-TITLE: symbols whose group adds no group to a page where they are alone in it; the caller names them
    untitled: frozenset[str] = frozenset()
    # R377: the views whose box lies above or below its pin; el
    # passes them from the marker symbol's facing, so the core names no view
    marker_vertical: frozenset[Orientation] = frozenset()
    # layout-0375: the turn that points a marker's box along each side of its pin; the symdef layer
    # passes `MARKER_FACING` once, and the core names no turn of its own
    marker_facing: Mapping[Side, Orientation] = field(kw_only=True)
    marker_moved: frozenset[str] = field(kw_only=True)  # the keep kinds a marker's room grant moves away; el names them, the core names none
    marker_mirrors: Mapping[Orientation, Orientation] = field(default_factory=frozendict)  # R7458: each turned flag's orientation to its mirror
    outline: OutlineRoom | None = None  # R889, R900: the unit frame's room; None draws no frame
    # layout-0440: a pin on one side of a body wired to a column hung on its other side is a tag pair, not a wire round the body
    tag_across_body: bool = field(kw_only=True)
    bundle_direction: bool = False  # layout-0363: a bundle takes one direction, else one per chain
    trunk_forms: frozenset[str] = frozenset()  # layout-0421: bundles of these forms are trunks, never chain links
    # layout-0309: a keep-whole fan wider alone than the page may wrap at a column;
    # False keeps it one row
    # layout-0334 (from layout-0031 and layout-0035): whole wiring lanes kept free above row 0
    # and below the last row, so a turn and its label stay inside the content box;
    # `margin.h` is no longer read
    top_headroom_lanes: int = field(kw_only=True)
    bottom_headroom_lanes: int = field(kw_only=True)
    # how far a pin's end_bias pulls its chain end toward the head (below 0) or the foot (above 0),
    # against the one-step pull of the pin's side
    end_bias_weight: int = field(kw_only=True)
    # the pull of a box-drawn function's anchor on a chain end; it beats every other term
    anchor_weight: int = field(kw_only=True)
    boxpin_weight: int = field(kw_only=True)  # the pull of a box pin's side on a chain end
    # the turn that flips a chain's cell; the base orientation is R0
    flip_turn: Orientation = field(kw_only=True)
    # the first driver column of a fan block stands first
    driver_first: bool = field(kw_only=True)
    # the sides a reference arrow's first and second end stand on, at the trunk's end on that side
    arrow_sides: tuple[Side, Side] = field(kw_only=True)

    @property
    def top_headroom(self) -> int:
        """The G above row 0 that stay free (layout-0031)."""
        return self.top_headroom_lanes * self.wiring_grid

    @property
    def page_headroom(self) -> int:
        """The G the top and bottom headroom take from a page's height (layout-0031, 0035)."""
        return (self.top_headroom_lanes + self.bottom_headroom_lanes) * self.wiring_grid


@dataclass(frozen=True, slots=True)
class RowPlan:
    """One row of a page plan: its columns and its blocks."""

    columns: tuple[str, ...]
    blocks: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class PagePlan:
    """One planned page: its rows and its groups."""

    page: int
    rows: tuple[RowPlan, ...]
    groups: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class RefEnd:
    """One end of a reference: its page, column, pin, row and stand class.

    `also` are the other pins whose conductors this one end stands for: a bundle's one stub (BUNDLE, R1319).
    `far` are the far pins of the undrawn conductors a stub end stands for, in `stub_far_order` order: one box, a line each (R1581).
    """

    page: int
    column: str | None
    pin: PinRef | None
    row: int | None = None
    stand: StandClass = StandClass.PIN
    also: tuple[PinRef, ...] = ()
    far: tuple[PinRef, ...] = ()


@dataclass(frozen=True, slots=True)
class Ref:
    """A cut net drawn as references at its ends.

    `id` is its place in the plan, allotted once by `ref_ids.allotted`: the markers of one Ref share it (R550, R5264).
    """

    net: str
    kind: RefKind
    ends: tuple[RefEnd, ...]
    id: int


@dataclass(frozen=True, slots=True)
class Finding:
    """A finding the placer raised: its code, its text, and optionally its page and subject.

    Where it stands is values, never text: `page` (core number),
    `unit` (the set's core id, None for the root set), `row` (the row index on the page)
    and `devices` (the symbols standing in that row, as `row_devices` orders them).
    The layer that prints it names each by its designation.
    """

    code: FindingCode
    text: str
    page: int | None = None
    subject: str | None = None
    unit: str | None = None
    row: int | None = None
    devices: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class PageSpec:
    """The page plan for all units, the reference plan, the findings, the drawn pairs."""

    pages: tuple[PagePlan, ...]
    reference_plan: tuple[Ref, ...]
    findings: tuple[Finding, ...] = ()
    drawn: frozenset[tuple[PinRef, PinRef]] = field(kw_only=True)
    carried: frozenset[PinRef] = field(kw_only=True, default=frozenset())
    leads: frozenset[PinRef] = field(kw_only=True, default=frozenset())
    unjoined: tuple[tuple[str, tuple[PinRef, PinRef]], ...] = field(
        kw_only=True, default=()
    )  # (net, (near, far)): pieces the loop must join; `route_loop._stand` stands each through the route fallback, no reserve and no re-cut (R1713)
