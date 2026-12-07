"""API-CLARITY C6.4: `fr.poles` groups one-pole contacts of one device (author-0046, layout-0227)."""

from types import SimpleNamespace

import fransys as fr
import pytest
from _field_shared import wire_ends

from fransys_model.layout import PoleGroup, layout_of
from fransys_model.vocab.tables import functions


def _three_phase(d):
    xa = d.terminal_strip("XA", "DEMO-TB-2.5")
    a = d.ac_supply("A", "230", xa[1], xa[2], xa[3])
    return a, d.device("QA", "DEMO-MCB-3P"), d.device("M1", "DEMO-MOTOR-4KW")


def test_a_changeover_group_with_no_selector_takes_the_line_at_its_commons() -> None:
    d = fr.design("demo_parts")
    a, qa, m1 = _three_phase(d)
    k1 = d.device("K1", "DEMO-RLY-4CO-24")
    fr.series(a, qa.element, fr.poles(k1.co_1, k1.co_2, k1.co_3).make, m1, wire=2.5)
    ends = wire_ends(d)
    for pole, line, motor in ((1, "2", "U"), (2, "4", "V"), (3, "6", "W")):
        assert frozenset((f"-QA:{line}", f"-K1:{pole}1")) in ends
        assert frozenset((f"-K1:{pole}4", f"-M1:{motor}")) in ends


def test_a_make_group_stands_in_a_series_as_its_members_do() -> None:
    def build(*, grouped: bool) -> set[frozenset[str]]:
        d = fr.design("demo_parts")
        dc = d.dc_supply("24VDC", d.device("G1", "DEMO-PSU-24"))
        k1, k2 = d.device("K1", "DEMO-CTR-3P-24"), d.device("K2", "DEMO-CTR-3P-24")
        fr.series(dc.plus, fr.poles(k1.aux) if grouped else k1.aux, k2.coil, dc.minus, wire=0.75)
        return wire_ends(d)

    assert build(grouped=True) == build(grouped=False)


def test_the_group_is_one_record_in_the_authors_pole_order() -> None:
    d = fr.design("demo_parts")
    k1 = d.device("K1", "DEMO-RLY-4CO-24")
    fr.poles(k1.co_3, k1.co_1, selector=True)
    model = fr.build(d).model
    (group,) = layout_of(model, PoleGroup).values()
    assert [functions(model)[f].key[-1] for f in group.functions] == ["co_3", "co_1"]
    assert group.selector is True


def _refusal(make) -> str:
    d = fr.design("demo_parts")
    k1 = d.device("K1", "DEMO-RLY-4CO-24")
    k2 = d.device("K2", "DEMO-CTR-3P-NC")
    with pytest.raises(fr.AuthorError) as raised:
        make(SimpleNamespace(d=d, k1=k1, k2=k2))
    return str(raised.value)


@pytest.mark.parametrize(
    ("make", "text"),
    [
        (lambda _x: fr.poles(), "fr.poles groups one function or more"),
        (lambda x: fr.poles(x.k1), "not Device"),
        (lambda x: fr.poles(x.k1.coil), "K1.coil is a coil function"),
        (lambda x: fr.poles(x.k1.co_1, x.k2.aux), "K2.aux is not a function of K1"),
        (lambda x: fr.poles(x.k2.aux, x.k2.aux_nc), "K2.aux_nc is a contact_break function, not"),
        (lambda x: fr.poles(x.k2.main), "K2.main has 3 poles"),
        (lambda x: fr.poles(x.k1.co_1, x.k1.co_1), "K1.co_1 is in a pole group already"),
        (
            lambda x: (fr.poles(x.k1.co_1), fr.poles(x.k1.co_2, x.k1.co_1)),
            "K1.co_1 is in a pole group already",
        ),
        (
            lambda x: fr.poles(x.k2.aux, selector=True),
            "selector=True turns changeover throws; K2.aux is a contact_make function",
        ),
        (lambda x: fr.poles(x.k2.aux).make, "a group of contact_make functions has no throws"),
        (
            lambda x: fr.series(x.k2.coil, fr.poles(x.k1.co_1), x.k2.coil),
            "a changeover group is two throws",
        ),
    ],
)
def test_a_group_that_cannot_stand_raises_naming_it(make, text: str) -> None:
    assert text in _refusal(make)
