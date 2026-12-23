"""`derive.series_parallel`: one series-parallel tree per region of the wiring (SERIES-PARALLEL)."""

from typing import TYPE_CHECKING, Any

import fransys as fr
import pytest
from _factory import built
from fransys.colours import BU

from fransys_model.derive.rows_series_parallel import ParallelRow, SeriesRow
from fransys_model.derive.series_parallel import series_parallel
from fransys_model.derive.series_parallel_reduce import SINK, SOURCE, reduce_region
from fransys_model.layout import Side
from fransys_model.vocab.tables import functions, items, terminals

if TYPE_CHECKING:
    from fransys_model.kernel import Id
    from fransys_model.vocab.core import Terminal

# Hand-written facings (not read from a symbol): the input end N, the output end S.
_SIDES = {
    "input": Side.N,
    "output": Side.S,
    "in_1": Side.N,
    "in_2": Side.N,
    "out": Side.S,
    "x1": Side.N,  # a connector box: every pin on one side
    "A": Side.N,
    "B": Side.S,
    "1": Side.N,
    "2": Side.S,
}


def _wire(_d: fr.Design, a: Any, b: Any) -> None:
    fr.series(a, b, wire=(BU, 0.5))


def _ends(model: fr.Model, tags: set[str]) -> dict[Id[Terminal], tuple[str, Side]]:
    """Each port of the items tagged `tags`: its tag as the symbol key, its side by name."""
    out = {}
    for port in terminals(model).values():
        function = functions(model)[port.function]
        tag = items(model)[function.item].key[-1].rsplit("/", 1)[-1]
        side = _SIDES.get(function.name) or _SIDES.get(port.name)
        if tag in tags and side is not None:  # U1's dc_ok contact is wired nowhere
            out[port.id] = (tag, side)
    return out


def _psus(d: fr.Design) -> tuple[Any, Any, Any]:
    """T1 and T2 into the redundancy module U1 (the I3 plant, its strips left out)."""
    psus = [d.device(tag, "DEMO-PSU-24") for tag in ("T1", "T2")]
    module = d.device("U1", "DEMO-RED-2IN")
    for psu, group, n in ((psus[0], module.in_1, "1"), (psus[1], module.in_2, "2")):
        _wire(d, getattr(psu.output, "+"), getattr(group, f"{n}+"))
        _wire(d, getattr(psu.output, "-"), getattr(group, f"{n}-"))
    return psus[0], psus[1], module


@pytest.fixture(scope="module")
def plants() -> dict[str, fr.Model]:
    """One model per plant: the I3 plant, a control circuit, a hub and a non-series-parallel region."""
    found = {}
    authors = (("i3", _i3), ("control", _control), ("hub", _hub), ("region", _region))
    for name, author in (*authors, ("pair", _pair), ("rails", _rails), ("two_rails", _two_rails), ("rail_open", _rail_open), ("box", _box)):
        d = fr.design("demo_parts")
        d.location("L0", "Workshop")
        with d.group("G", "Group"):
            author(d)
        result = built(d)
        found[name] = result.model
    return found


def _i3(d: fr.Design) -> None:
    _psus(d)


def _l0(d: fr.Design) -> Any:
    """The Workshop handle `d.device(location=)` takes."""
    return d.location("L0", "Workshop")


def _buttons(d: fr.Design, *tags: str) -> list[Any]:
    return [d.device(tag, "DEMO-PB-NO", location=_l0(d)).sw for tag in tags]


def _control(d: fr.Design) -> None:
    """S1, then S2 beside S3 and S4 in series, then the lamp H1."""
    s1, s2, s3, s4 = _buttons(d, "S1", "S2", "S3", "S4")
    h1 = d.device("H1", "DEMO-LAMP-24", location=_l0(d)).lamp
    for a, b in ((s1.B, s2.A), (s1.B, s3.A), (s3.B, s4.A)):
        _wire(d, a, b)
    for a, b in ((s2.B, h1[1]), (s4.B, h1[1])):
        _wire(d, a, b)
    dc = d.dc_supply("24VDC", d.device("G1", "DEMO-PSU-24", location=_l0(d)).output)
    _wire(d, dc.plus, s1.A)
    _wire(d, h1[2], dc.minus)


def _hub(d: fr.Design) -> None:
    """U1 wired by three functions is a hub; H1 and H2 hang below its output."""
    _, _, module = _psus(d)
    h1, h2 = (d.device(t, "DEMO-LAMP-24", location=_l0(d)).lamp for t in ("H1", "H2"))
    _wire(d, getattr(module.out, "+"), h1[1])
    _wire(d, h1[2], h2[1])
    _wire(d, h2[2], getattr(module.out, "-"))


def _pair(d: fr.Design) -> None:
    """S1 beside S2, both ends wired together and to nothing else."""
    s1, s2 = _buttons(d, "S1", "S2")
    _wire(d, s1.A, s2.A)
    _wire(d, s1.B, s2.B)


def _rails(d: fr.Design) -> None:
    """H1 from rail to rail, and S1 then H2 from rail to rail, on T1's 24 V supply."""
    psu = d.device("T1", "DEMO-PSU-24")
    d.dc_supply("S", plus=getattr(psu.output, "+"), minus=getattr(psu.output, "-"), voltage=24)
    (s1,) = _buttons(d, "S1")
    h1, h2 = (d.device(t, "DEMO-LAMP-24", location=_l0(d)).lamp for t in ("H1", "H2"))
    for a, b in ((getattr(psu.output, "+"), h1[1]), (h1[2], getattr(psu.output, "-"))):
        _wire(d, a, b)
    for a, b in ((getattr(psu.output, "+"), s1.A), (s1.B, h2[1]), (h2[2], getattr(psu.output, "-"))):
        _wire(d, a, b)


def _two_rails(d: fr.Design) -> None:
    """H1 from the 24 V rail and H2 from the 0 V rail, both ends meeting at one node; H3 across the rails makes both a rail."""
    psu = d.device("T1", "DEMO-PSU-24")
    d.dc_supply("S", plus=getattr(psu.output, "+"), minus=getattr(psu.output, "-"), voltage=24)
    h1, h2, h3 = (d.device(t, "DEMO-LAMP-24", location=_l0(d)).lamp for t in ("H1", "H2", "H3"))
    for a, b in (
        (getattr(psu.output, "+"), h1[1]),
        (getattr(psu.output, "-"), h2[1]),
        (h1[2], h2[2]),
        (getattr(psu.output, "+"), h3[1]),
        (h3[2], getattr(psu.output, "-")),
    ):
        _wire(d, a, b)


def _rail_open(d: fr.Design) -> None:
    """H1 from the 24 V rail and H2 from an unwired pin, both ends meeting at one node; H3 across the rails makes the 24 V a rail."""
    psu = d.device("T1", "DEMO-PSU-24")
    d.dc_supply("S", plus=getattr(psu.output, "+"), minus=getattr(psu.output, "-"), voltage=24)
    h1, h2, h3 = (d.device(t, "DEMO-LAMP-24", location=_l0(d)).lamp for t in ("H1", "H2", "H3"))
    for a, b in ((getattr(psu.output, "+"), h1[1]), (h1[2], h2[2]), (getattr(psu.output, "+"), h3[1]), (h3[2], getattr(psu.output, "-"))):
        _wire(d, a, b)


def _box(d: fr.Design) -> None:
    """Four lamps, each on its own pin of one connector, their other ends wired together; K1 and K2 span the pins inside."""
    x = d.device("X1", "DEMO-HSG-4F", location=_l0(d), contacts="DEMO-CRIMP-F")
    lamps = [d.device(f"H{n}", "DEMO-LAMP-24", location=_l0(d)).lamp for n in range(1, 5)]
    for n, lamp in enumerate(lamps, 1):
        _wire(d, x.x1[n], lamp[1])
    fr.series(*(lamp[2] for lamp in lamps), wire=(BU, 0.5))
    for t, a, b in (("K1", 1, 2), ("K2", 3, 4)):
        fr.series(x.x1[a], d.device(t, "DEMO-LAMP-24", location=_l0(d)).lamp, x.x1[b], wire=(BU, 0.5))


def _region(d: fr.Design) -> None:
    """A Wheatstone shape: S4 joins the middles of S2-S5 and S3-S6."""
    s = dict(zip("123456", _buttons(d, "S1", "S2", "S3", "S4", "S5", "S6"), strict=True))
    h1 = d.device("H1", "DEMO-LAMP-24", location=_l0(d)).lamp
    pairs = (("1", "2"), ("1", "3"), ("2", "4"), ("2", "5"), ("4", "3"), ("3", "6"))
    for a, b in pairs:
        _wire(d, s[a].B, s[b].A)
    for a in ("5", "6"):
        _wire(d, s[a].B, h1[1])
    _wire(d, s["1"].A, h1[2])


@pytest.mark.rule("SERIES-PARALLEL")
def test_two_supplies_into_a_redundancy_module_are_a_parallel_then_the_module(plants) -> None:
    """The worked example: catches T1 and T2 read as a chain through U1, or U1 as a hub."""
    found = series_parallel(plants["i3"], _ends(plants["i3"], {"T1", "T2", "U1"}))
    pair = ParallelRow(parts=("T1", "T2"))
    assert found.regions == (SeriesRow(parts=(pair, "U1")),)
    assert found.non_series_parallel == ()


@pytest.mark.rule("SERIES-PARALLEL")
def test_a_nested_control_circuit_keeps_its_inner_series_in_one_lane(plants) -> None:
    """Catches the inner series flattened into the parallel, or the parallel lost."""
    model = plants["control"]
    found = series_parallel(model, _ends(model, {"S1", "S2", "S3", "S4", "H1"}))
    inner = ParallelRow(parts=("S2", SeriesRow(parts=("S3", "S4"))))
    assert found.regions == (SeriesRow(parts=("S1", inner, "H1")),)


@pytest.mark.rule("SERIES-PARALLEL")
def test_a_hub_ends_the_region_and_the_series_below_it_stands_alone(plants) -> None:
    """Catches a hub kept as a part: U1 is wired by three functions, so it is in no series."""
    model = plants["hub"]
    found = series_parallel(model, _ends(model, {"T1", "T2", "U1", "H1", "H2"}))
    assert found.regions == (SeriesRow(parts=("H1", "H2")),)


@pytest.mark.rule("SERIES-PARALLEL")
def test_two_symbols_side_by_side_with_nothing_in_series_are_one_region(plants) -> None:
    """Catches a region of one parallel dropped because no node of it is inner."""
    found = series_parallel(plants["pair"], _ends(plants["pair"], {"S1", "S2"}))
    assert found.regions == (SeriesRow(parts=(ParallelRow(parts=("S1", "S2")),)),)


@pytest.mark.rule("SERIES-PARALLEL")
def test_a_rail_ends_a_region_and_joins_nothing(plants) -> None:
    """Catches a rail read as wiring: it would join every load on it into one region."""
    model = plants["rails"]
    found = series_parallel(model, _ends(model, {"T1", "S1", "H1", "H2"}))
    assert found.regions == (SeriesRow(parts=("S1", "H2")),)
    assert found.non_series_parallel == ()


@pytest.mark.rule("SERIES-PARALLEL")
def test_a_parallel_never_holds_legs_that_end_on_two_rails(plants) -> None:
    """Catches every rail end merged into one source: the 24 V lamp and the 0 V lamp would be a Parallel."""
    model = plants["two_rails"]
    found = series_parallel(model, _ends(model, {"T1", "H1", "H2", "H3"}))
    assert found.regions == ()
    assert found.non_series_parallel == (("H1", "H2"),)


@pytest.mark.rule("SERIES-PARALLEL")
def test_a_rail_leg_and_an_open_end_leg_are_a_non_series_parallel_region_for_the_open_end_is_no_second_member_at_the_rail_node(plants) -> None:
    """Catches the open end read as the rail's node: H2 hangs on no node of H1's, so the pair is not joined at the same two nodes (R3711)."""
    model = plants["rail_open"]
    found = series_parallel(model, _ends(model, {"H1", "H2", "H3"}))
    assert found.regions == ()
    assert found.non_series_parallel == (("H1", "H2"),)


@pytest.mark.rule("SERIES-PARALLEL")
def test_a_non_series_parallel_region_gives_no_series_and_names_its_symbols(plants) -> None:
    """Catches a region forced into a tree, or its symbols dropped."""
    model = plants["region"]
    tags = {"S1", "S2", "S3", "S4", "S5", "S6", "H1"}
    found = series_parallel(model, _ends(model, tags))
    assert found.regions == ()
    assert found.non_series_parallel == (("H1", "S1", "S2", "S3", "S4", "S5", "S6"),)


@pytest.mark.rule("SERIES-PARALLEL")
def test_a_lone_leaf_is_its_own_part_and_a_parallel_takes_natural_order() -> None:
    """Catches a leaf wrapped twice, or parallel parts kept in arrival order."""
    assert reduce_region([(SOURCE, SINK, "K1")]) == "K1"
    merged = reduce_region([(SOURCE, SINK, "S10"), (SOURCE, SINK, "S2")])
    assert merged == ParallelRow(parts=("S2", "S10"))


def test_a_fan_whose_legs_end_on_distinct_open_nets_is_cut_where_the_legs_part() -> None:
    from fransys_model.derive.series_parallel_cut import cut

    fan = [("X1", 0, 3), *((f"V{k}", 3, 10 + k) for k in range(1, 4))]
    assert cut(fan, set()) == [[fan[0]], *([leg] for leg in fan[1:])]
    one_net = [("X1", 0, 3), ("V1", 3, 10), ("V2", 3, 10)]
    assert cut(one_net, set()) == [one_net]
    assert cut([("V1", 3, 10), ("V2", 3, 11)], set()) == [[("V1", 3, 10)], [("V2", 3, 11)]]
    hubs = [("X1", 0, 3), *((f"V{k}", 3, 10 + k) for k in range(1, 4))]
    assert cut(hubs, {11, 12, 13}) == [[hubs[0]], *([leg] for leg in hubs[1:])]  # each foot is a net of a hub
    assert cut([("X1", 0, 3), ("V1", 3, None), ("V2", 3, None)], set()) == [[("X1", 0, 3), ("V1", 3, None), ("V2", 3, None)]]


@pytest.mark.rule("SERIES-PARALLEL")
def test_a_connector_box_joins_no_two_pins(plants) -> None:
    """Catches the box's pins read as one end: no leaf per pin of X1, and K1 and K2, each across two pins, fall out."""
    found = series_parallel(plants["box"], _ends(plants["box"], {"H1", "H2", "H3", "H4", "K1", "K2", "X1"}))
    assert sorted(_symbols(SeriesRow(parts=found.regions))) == ["H1", "H2", "H3", "H4", "K1", "K2", *["X1"] * 4]  # one end per pin


def _symbols(part: SeriesRow | ParallelRow | str) -> list[str]:
    """The symbol of every leaf in one series-parallel part; a box pin's leaf `X1:<port>` is its box's."""
    return [part.split(":")[0]] if isinstance(part, str) else [leaf for inner in part.parts for leaf in _symbols(inner)]
