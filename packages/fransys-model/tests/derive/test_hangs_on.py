"""`derive.hangs_on`: a box hangs on the one function its wired far ends stand on, when that has strictly more ports."""

import fransys as fr
from _factory import built
from fransys.colours import BU

from fransys_model.derive import function_ports, hangs_on
from fransys_model.vocab.tables import functions, items, terminals


def test_a_box_hangs_only_on_one_function_with_more_ports_hidden_pins_counted() -> None:
    d = fr.design("demo_parts")
    with d.group("G", "Group"):
        k = d.device("K", "DEMO-CTRL-26")
        j1, j2, j3, j4 = (d.device(f"J{n}", "DEMO-PLUG-8") for n in (1, 2, 3, 4))
        for a, b in ((k.out.OUT01, j1.x1[1]), (j2.x1[1], j3.x1[1]), (k.out.OUT02, j4.x1[1]), (j1.x1[2], j4.x1[2])):
            fr.series(a, b, wire=(BU, 0.5))
    model = built(d).model
    of = {tag.text: f.id for f in functions(model).values() if (tag := items(model)[f.item].tag) is not None}
    # J1 has two hosts, J2 an equal one; J4 two. One pin asked: its far end alone decides, against its function's eight.
    assert [hangs_on(model, function_ports(model, of[t])) for t in ("J1", "J2", "J4")] == [None, None, None]
    for tag, host in (("J1", of["K"]), ("J2", None)):
        (first,) = (p for p in function_ports(model, of[tag]) if terminals(model)[p].name == "1")
        assert hangs_on(model, [first]) == host
