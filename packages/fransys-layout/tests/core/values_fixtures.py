"""Hand-built contract values with every optional field set once, for the values tests."""

import dataclasses

from turn_fixtures import views_of

from fransys_layout.core import Annex, AnnexBox, Spot, values
from fransys_layout.core.flow_values import (
    Attach,
    BiasedEnd,
    Block,
    BlockList,
    Cell,
    Column,
    CrossLink,
    CutResult,
    End,
    Fan,
    FlowGraph,
    Lane,
    Reach,
    Stand,
)
from fransys_layout.core.outputs import (
    Anchored,
    Annotations,
    CoreLayout,
    Counts,
    Demand,
    Dot,
    Gap,
    Outline,
    PagePlacement,
    PageRoutes,
    PinXY,
    Placed,
    Placements,
    Refused,
    Routes,
    RowMeasure,
    Scene,
    SceneBox,
    SceneLabel,
    SceneMarker,
    ScenePin,
    SceneWire,
    Score,
    StripRun,
    Trunk,
    Wire,
)
from fransys_layout.core.outputs import Marker as OutMarker
from fransys_layout.core.series_values import Parallel, Series
from fransys_layout.core.sym_values import Sym
from fransys_layout.core.values import (
    Anchor,
    Box,
    BoxSpec,
    Bundle,
    CableCore,
    CutEnd,
    Facts,
    Finding,
    Hints,
    Net,
    OutlineRoom,
    PagePlan,
    PageSpec,
    PinRef,
    PlacementProblem,
    Pose,
    Ref,
    RefEnd,
    RefKind,
    RowPlan,
    Size,
    Unit,
)

BOX = Box(0, 0, 16, 32)
PIN = values.Pin("1", "N", 8, 0, 0, -1, 1, "1.mate", "f1")


def problem() -> PlacementProblem:
    pins = (PIN, values.Pin("2", "S", 8, 32, 1))
    row_footprint = Box(0, 0, 16, 16)
    box_sym = Sym(
        id="K1",
        group="G1",
        labels={"": Size(24, 8)},
        pins=pins,
        nodes=(("1",), ("2",)),
        views={
            o: dataclasses.replace(v, texts=(BOX,), bare=v)
            for o, v in views_of(BOX, BOX, BOX, pins, ("R0", "R180"), row_footprint=row_footprint).items()
        },
        box=BoxSpec(("1", "2"), 8, {"1": 8, "2": 8}),
        row_group="RG",
        far_rung=True,
        beside_upright=True,
        band=1,
        item="I1",
        repeats=True,
        rank=3,
        alone={"": Size(40, 8)},
        lined={"": Size(16, 16)},
        drop=frozendict({"S": 16}),
    )
    box_sym = dataclasses.replace(box_sym, narrow=dataclasses.replace(box_sym, box=BoxSpec(("1", "2"), 8, {"1": 8, "2": 8})))
    plain = dataclasses.replace(
        box_sym,
        id="K2",
        group=None,
        box=None,
        row_group=None,
        views=views_of(BOX, BOX, BOX, pins, ("R0", "R180")),
    )
    return PlacementProblem(
        area=Size(800, 600),
        unit="U1",
        symbols=(box_sym, plain),
        nets=(
            Net(
                "N1",
                (PinRef("K1", "1"), PinRef("K2", "1")),
                Bundle("B", 1, "line"),
                crosses_unit=True,
                cut=(CutEnd(PinRef("K1", "1")),),
                tagged=((PinRef("K1", "1"), PinRef("K2", "1")),),
                apart=((PinRef("K1", "1"), PinRef("K2", "1")),),
                legless=(PinRef("K1", "1"),),
            ),
            Net("N2", (PinRef("K1", "2"), PinRef("K2", "2"))),
        ),
        facts=Facts(
            keep_whole=(frozenset({"K1", "K2"}),),
            units=(Unit("U1", "U0", (PinRef("K1", "1"),)),),
            mates=((PinRef("K1", "1"), PinRef("K2", "1")),),
            mated_out=((PinRef("K1", "2"), PinRef("K9", "1")),),
            far_ends=((PinRef("K1", "2"), PinRef("K2", "2")),),
            groups=((PinRef("K1", "2"), PinRef("K2", "2")),),
            hangs=(("K1", "K2"),),
            series=(
                Series(("K1", Parallel(("K2", Series(("K3", "K4")))))),
                Series(("K5",), "tail"),
            ),
            connectors=frozenset({"K1"}),
            touching=((PinRef("K1", "1"), PinRef("K2", "1")),),
        ),
        anchors=(Anchor(PinRef("K1", "1"), (("E", Pose("R90", (8, 0), BOX, (8, 0))),)),),
        hints=Hints(
            group_order=("G1",),
            order_pairs=(("K1", "K2"),),
            item_pairs=((("K1",), ("K2",)),),
            sheets=(("G1",),),
            frames=(("u", frozenset({"K1"})),),
            apart=(frozenset({"K1", "K2"}),),
        ),
        cores=(CableCore("W1", PinRef("K1", "1"), PinRef("K2", "1"), "K1", "K2", frozendict({"": Size(8, 8), "U1": Size(8, 8)})),),
        annexes=(
            Annex(
                "K1",
                Size(16, 8),
                "tags",
                frozendict({"R0": (Spot("TL", "TL", 0, -8, "up", 8, turned=True, column=True),)}),
                Size(8, 16),
                Annex("K1", Size(40, 8), "tags", frozendict({"R0": ()}), Size(8, 40)),
                Annex("K1", Size(16, 16), "tags", frozendict({"R0": ()})),
            ),
        ),
        stranded=frozenset({PinRef("K1", "1")}),
        tight=1,
    )


def layout() -> CoreLayout:
    plan = PagePlan(1, (RowPlan(("C1",), ("b1",)),), groups=("G1",))
    ends = (RefEnd(1, "C1", PinRef("K1", "1"), 0, values.StandClass.LEG, (PinRef("K1", "2"),), (PinRef("K2", "1"),)), RefEnd(2, None, None))
    return CoreLayout(
        area=Size(800, 600),
        pages=(plan,),
        placement=Placements(
            (
                PagePlacement(
                    1,
                    (Placed("K1", 1, 8, 8, "R0", BOX, BOX, (PinXY("1", 16, 8),), BOX, (BOX,), BOX),),
                    (Gap("g1", 1, "C1", "C2", 0, 8, 2, 0, 64),),
                    (
                        Trunk(
                            "F1",
                            1,
                            24,
                            0,
                            64,
                            2,
                            0,
                            ((0, 64), (0, 64)),
                            ((True, True), (True, False)),
                            (8, 24),
                            (Reach(0, 0, PinRef("K1", "1"), 8, 0, arrowed=True),),
                            step=8,
                        ),
                    ),
                    ((0, 64),),
                    ((0, 64),),
                    {"C1": (0, 64)},
                    {"K1": (BOX,)},
                    (StripRun("RG", ("K1",), "RG run at K1"),),
                ),
            ),
            (Finding("PAGE_OVERFLOW", "too tall", 1, "K1", "u1", 0, ("K1", "K2")),),
            (Outline("u", 1, BOX, 0, Box(2, 2, 48, 8)),),
        ),
        routes=Routes(
            (
                PageRoutes(
                    1,
                    (Wire("N1", 1, ((0, 0), (8, 0)), "routed", lane=1),),
                    (Demand("g1", 2),),
                    Counts(0, 1, 2, 8),
                    (Dot("N1", 1, 8, 0),),
                    (AnnexBox("K1", 1, BOX, "TL", turned=True),),
                    (Demand("g1", 5, 16, "K1", box=Box(0, -16, 8, 8), side="S", drop=16),),
                    ((PinRef("K1", "1"), PinRef("K2", "1")),),
                ),
            ),
            (Refused("N2", (PinRef("K1", "1"), PinRef("K2", "1"))),),
            (Finding("NO_CELL", "N2"),),
        ),
        annotations=Annotations(
            (AnnexBox("K1", 1, BOX, "TL", turned=True),),
            (
                OutMarker(
                    "N1",
                    RefKind.TAG,
                    1,
                    4,
                    4,
                    PinRef("K1", "1"),
                    "R90",
                    (PinRef("K1", "2"),),
                    (PinRef("K2", "1"),),
                    values.StandClass.TRUNK_END,
                    8,
                    (("N1", (2, 4)), ("N2", (2, 12))),
                    2,
                    ref=1,
                ),
            ),
            (Anchored("K1", "1", 1, 24, 8, "R90", BOX, (24, 8), ((16, 8), (24, 8))),),
            (Outline("u", 1, BOX, 0, Box(2, 2, 48, 8), mating=0),),
        ),
        references=(Ref("N1", RefKind.ARROW, ends, 1),),
        score=Score((("P1", 0),), (("R1", 1),), 1, 2, 3, 1, (0.5,), 4.5),
        findings=(Finding("FILL_UNDER_MIN", "turned", 1, "K1"),),
        wired=frozenset({((1, PinRef("K1", "1")), "N1")}),
        rows=(RowMeasure(1, 0, ("K1",), 64, 48, values.RowTerm.STUB, 64),),
        narrow=frozenset({"K1"}),
        carriers=((PinRef("K1", "1"), PinRef("K2", "1"), values.Carrier.ARROW),),
    )


def flow_values() -> tuple[object, ...]:
    """The stage 1 to 4 values that no problem or layout holds, each with optionals set."""
    cell = Cell("K1", "R90", "1", "2", hold=8)
    end = End("fan", "N1", PinRef("K1", "1"), "F1", 0)
    column = Column("C1", (Lane((cell,), 8),), (end,), (end,), 32, 16, (("n1",),))
    attach = Attach("C1", 0, 0, PinRef("K1", "1"), 1, net="N1")
    fan = Fan("F1", ("N1",), (attach,), (attach,), "K1", 1, "E", attach)
    block = Block(
        "b1",
        "box",
        ("C1",),
        "K1",
        "F1",
        "G1",
        32,
        keep_whole=True,
        forced_break_before=True,
        seat="beside",
        pin_edges=(("1", "N"),),
        fixed_order=True,
        rise=8,
        row=1,
        run="b1",
    )
    finding = Finding("FILL_UNDER_MIN", "thin", 1, "p1")
    return (
        FlowGraph(
            (column,),
            (fan,),
            (CrossLink("N1", (attach,), tagged=True, part=1),),
            (BiasedEnd("K1", "1", 0),),
            ("K1",),
            (finding,),
            frozenset({frozenset({"K1", "K2"})}),
            (Stand("K1", "on-pins", "K2", over=True, wires=(("1", "1"),), touch=True),),
        ),
        BlockList((block,), (finding,)),
        PageSpec(
            (PagePlan(1, (RowPlan(("C1",), ("b1",)),), groups=("G1",)),),
            (Ref("N1", RefKind.TAG, (RefEnd(1, "C1", None),), 0),),
            (finding,),
            drawn=frozenset({(PinRef("K1", "1"), PinRef("K2", "1"))}),
            carried=frozenset({PinRef("K1", "1")}),
            leads=frozenset({PinRef("K1", "1")}),
            unjoined=(("N1", (PinRef("K1", "1"), PinRef("K2", "1"))),),
        ),
        CutResult(PageSpec((), (), drawn=frozenset()), FlowGraph((), (), (), (), ()), BlockList(()), frozenset({"f:1"}), where={"K1": 1}),
    )


def scene_value() -> Scene:
    """A scene with every optional field of the scene values set once."""
    pin = ScenePin("1", 16, 8, "N", "N1", 0, biased=True, box=True, head=True)
    box = SceneBox("K1", 1, BOX, BOX, (pin,), attached=True, group="X1", orient="R180")
    return Scene(
        Size(800, 600),
        1,
        (box,),
        (SceneWire("N1", 1, ((0, 0), (8, 0)), "trunk"),),
        (SceneMarker("N1", RefKind.TAG, 1, 4, 4, "K1", "1", "S"),),
        frozenset({"N1"}),
        (0.5,),
        (SceneLabel("K1", 1, BOX, "TL"),),
        ((1, ((0, 16),)),),
    )


def all_values() -> tuple[object, ...]:
    return (problem(), layout(), *flow_values(), scene_value(), OutlineRoom(4, BOX, Size(64, 48), (("u", 90),)))
