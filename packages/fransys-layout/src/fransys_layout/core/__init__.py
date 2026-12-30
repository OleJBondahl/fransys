"""The placement core: plain values in, plain values out. It imports nothing outside the stdlib and `fransys_model.kernel` (layout-0269, R3668)."""

from .annex_values import Annex, AnnexBox, CableCore, Spot
from .clearance import own_end, through
from .cut_ledger import stub_bundles
from .errors import CoreError
from .geometry import inside, marker_reach, overlaps, stub_views, tag_boxes
from .jsonform import from_plain, to_plain
from .order import order_blocks
from .outline import outline_hull
from .outputs import Anchored, CoreLayout, Marker, Placed, Placements, Wire
from .page_graph import PageGraph, page_graph
from .ref_kind import LONE_KINDS
from .route_labels import stood_again
from .row_extent import grid_out, grid_up
from .series_tree import leaves_of
from .series_values import Parallel, Series, SeriesPart
from .sides import SIDE_STEP
from .solve import overfull_boxes, solve
from .sym_values import Sym
from .topology import build_flow
from .values import (
    Anchor,
    Box,
    BoxSpec,
    Bundle,
    CutEnd,
    Facts,
    Finding,
    Hints,
    MarkerBoxes,
    Net,
    Options,
    Orientation,
    PagePlan,
    Pin,
    PinRef,
    PlacementProblem,
    Pose,
    Side,
    Size,
    Unit,
)
from .wire_marks import Lead, MarkPage, dot_runs, pin_leads, place_marks, wire_pieces

__all__ = (
    "LONE_KINDS",
    "SIDE_STEP",
    "Anchor",
    "Anchored",
    "Annex",
    "AnnexBox",
    "Box",
    "BoxSpec",
    "Bundle",
    "CableCore",
    "CoreError",
    "CoreLayout",
    "CutEnd",
    "Facts",
    "Finding",
    "Hints",
    "Lead",
    "MarkPage",
    "Marker",
    "MarkerBoxes",
    "Net",
    "Options",
    "Orientation",
    "PageGraph",
    "PagePlan",
    "Parallel",
    "Pin",
    "PinRef",
    "Placed",
    "PlacementProblem",
    "Placements",
    "Pose",
    "Series",
    "SeriesPart",
    "Side",
    "Size",
    "Spot",
    "Sym",
    "Unit",
    "Wire",
    "build_flow",
    "dot_runs",
    "from_plain",
    "grid_out",
    "grid_up",
    "inside",
    "leaves_of",
    "marker_reach",
    "order_blocks",
    "outline_hull",
    "overfull_boxes",
    "overlaps",
    "own_end",
    "page_graph",
    "pin_leads",
    "place_marks",
    "solve",
    "stood_again",
    "stub_bundles",
    "stub_views",
    "tag_boxes",
    "through",
    "to_plain",
    "wire_pieces",
)
