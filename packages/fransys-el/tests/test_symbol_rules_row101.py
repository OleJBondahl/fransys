"""Row 101: the symbol choice order and the default step, read through the public symbol kit.

The part-level choice and the two-choices refusal are not reachable from the public author surface.
"""

import fransys as fr
import pytest
from _factory import built
from fransys_el import ProblemError, symbol_kit
from fransys_el.symbol_kit import _rest
from fransys_el.symbol_rules import Facts, default_row, symbol_for

from electrical_symbols import LIBRARY
from fransys_model.elecdef import Gender
from fransys_model.kernel import Origin, evolve, make_id
from fransys_model.layout import SymbolChoice
from fransys_model.vocab import functions


def test_part_file_choice_beats_kind_choice() -> None:
    d = fr.design("demo_parts")
    sw = d.device("Q1", "DEMO-SWITCH-2P")
    kit = symbol_kit(built(d).model, LIBRARY)
    assert kit[sw.sw.id].key == "make-contact"


@pytest.mark.rule("G02-SYMBOL-DATA")
@pytest.mark.parametrize(
    ("part", "name", "key"),
    [
        pytest.param("DEMO-PB-NC", "sw", "push-button-break", marks=pytest.mark.rule("SWITCH-OPERATOR-SYMBOLS"), id="SWITCH-OPERATOR-SYMBOLS"),
        ("DEMO-PB-NO", "sw", "push-button"),
        ("DEMO-ESTOP-STATION", "state", "make-contact"),
    ],
)
def test_rest_and_push_draw_push_button_break(part, name, key) -> None:
    d = fr.design("demo_parts")
    button = d.device("S1", part)
    assert symbol_kit(built(d).model, LIBRARY)[getattr(button, name).id].key == key


_CONTACTS = {None: "contact", "genderless": "contact", "male": "contact-male", "female": "contact-female"}


@pytest.mark.rule("G02-SYMBOL-DATA")
@pytest.mark.parametrize(
    "gender",
    [pytest.param(None, marks=pytest.mark.rule("CONNECTOR-GENDER-SYMBOLS"), id="CONNECTOR-GENDER-SYMBOLS"), *(g.name.lower() for g in Gender)],
)
def test_s4_every_connector_gender_has_a_live_row(gender) -> None:
    """S4: each connector gender, and none, has a live row; the rows give the three contacts."""
    assert {"male", "female"} <= {g.name.lower() for g in Gender}
    assert getattr(default_row(Facts("connector", None, None, gender, None)), "symbol", None) == _CONTACTS[gender]


def test_s2_two_choices_at_one_specificity_refuse() -> None:
    """S2: two choices for one function refuse, reached at `symbol_for`."""
    d = fr.design("demo_parts")
    k = d.device("K1", "DEMO-RLY-2CO-24")
    model = built(d).model
    function = functions(model)[k.coil.id]
    key = ("test", "s2")
    twice = [
        SymbolChoice(
            id=make_id(SymbolChoice, (*key, s)),
            key=(*key, s),
            function=function.id,
            template=None,
            part=None,
            kind=None,
            symbol=s,
        )
        for s in ("operating-device", "contact")
    ]
    both = evolve(model, put=twice, origin=Origin(file="test_s2", line=1, note="two function choices"))
    with pytest.raises(ProblemError, match="several symbol choices"):
        symbol_for(both, function, None, Facts("coil", None, None, None, None))


def test_rest_follows_the_first_pole_that_has_a_switched_link() -> None:
    """The kit's rest fact is the state of the first function pole whose ends are a switched link (VOCAB-CLOSE)."""
    d = fr.design("demo_parts")
    d.device("K1", "DEMO-RLY-4CO-24")
    model = built(d).model
    rests = [_rest(model, f) for f in functions(model).values()]
    assert sorted(map(str, rests)) == ["None", "rest", "rest", "rest", "rest"]


def test_a_common_with_two_make_throws_picks_the_two_make_contact_and_a_changeover_keeps_its_symbol() -> None:
    two_make = default_row(Facts("contact_changeover", None, None, None, None, throws="make+make"))
    changeover = default_row(Facts("contact_changeover", None, None, None, None))
    assert (two_make and two_make.symbol, changeover and changeover.symbol) == ("two-make-contact", "change-over-contact")


def _port_at(key: str, name: str):
    return next(p for p in LIBRARY.get(key).ports if p.id == name)


def _forms_common_top() -> None:
    for key in ("change-over-contact", "two-make-contact"):
        com = _port_at(key, "com")
        assert com.direction.name == "N"
        assert all(p.direction.name == "S" and p.position.y > com.position.y for p in LIBRARY.get(key).ports if p.id != "com")


def _changeover_common_top() -> None:
    assert {p.id for p in LIBRARY.get("change-over-contact").ports} == {"com", "no", "nc"}


def _common_two_make() -> None:
    no, no2 = _port_at("two-make-contact", "no").position, _port_at("two-make-contact", "no2").position
    assert no.y == no2.y
    assert no.x < no2.x
    test_a_common_with_two_make_throws_picks_the_two_make_contact_and_a_changeover_keeps_its_symbol()


@pytest.mark.rule("G02-SYMBOL-DATA")
@pytest.mark.parametrize(
    "case",
    [
        pytest.param(_forms_common_top, marks=pytest.mark.rule("M1"), id="M1"),
        pytest.param(_changeover_common_top, id="M1/changeover-common-top"),
        pytest.param(_common_two_make, id="M1/common-two-make"),
    ],
)
def test_symbol_law(case) -> None:
    """Class test of M1: a contact form stands with its common on top and its throws below."""
    case()
