"""A device a unit's strips feed is keyed `(feeding unit, place)` and prints on the place's document, else the unit's (R4078, R331 cl.2)."""

from typing import NamedTuple

import fransys as fr
import pytest
from _expected_codes import expect_codes
from _factory import built
from _model_build_cover import CABINET_PAGES, subject_name

from fransys_model.derive import check_unprinted_sets, function_scopes, printing_document
from fransys_model.derive.designation import unit_location
from fransys_model.derive.function_scopes import port_scopes
from fransys_model.vocab.tables import documents, functions, items, terminals

PRESET = CABINET_PAGES


class _Io(NamedTuple):
    out: fr.TerminalStrip


@fr.unit("demo-mini-mcc", revision=1, interface_version=1, date="2026-01-01", text="x", by="AB")
def _cabinet(c: fr.Design) -> _Io:
    return _Io(c.terminal_strip("X1", "DEMO-TB-2.5", 3, interface=True))


@fr.unit("demo-mini-feed", revision=1, interface_version=1, date="2026-01-01", text="x", by="AB")
def _feed(c: fr.Design) -> _Io:
    return _Io(c.terminal_strip("X1", "DEMO-TB-2.5", 1, interface=True))


def _result(tmp_path, *, documented: str = "unit", feeders: int = 1, by_others: bool = False):
    """Motor M1 at FIELD fed from U1's X1; with `feeders` 2 a 2-pole switch K1 fed by one pin from each unit.

    Documents of `documented`: unit (U1), place (U1 and the field), field (the field alone), bare (the plant alone), all, own.
    """
    d = fr.design("demo_parts", location="PLANT")
    plant = d.location("PLANT", "Plant room")
    field = d.location("FIELD", "Field")
    cover = tmp_path / "c.md"
    cover.write_text("# Plant\n", encoding="utf-8")
    if feeders == 1:
        (unit,) = units = [d.add(_cabinet, "U1")]
        motor = d.device("M1", "DEMO-MOTOR-4KW", location=field)
        for number, pin in enumerate(("U", "V", "W"), 1):
            fr.series(unit.out[number], getattr(motor.motor, pin), wire=2.5)
    else:
        units = [d.add(_feed, f"U{k}") for k in range(1, feeders + 1)]
        switch = d.device("M1", "DEMO-SWITCH-2P", location=field)
        for unit, pin in zip(units, ("1", "2"), strict=True):
            fr.series(unit.out[1], getattr(switch.x1, pin), wire=2.5)
    if by_others:
        d.device("M2", "DEMO-MOTOR-4KW", external=True, location=field)
    subjects = {
        "unit": [units[0]],
        "place": [units[0], field],
        "field": [field],
        "bare": [plant],
        "all": units,
        "all_field": [*units, field],
        "own": [units[0], plant],
    }[documented]
    return built(d, *(fr.document(subject_name(subject), subject, pages=PRESET, cover=cover) for subject in subjects))


def _build(tmp_path, **kwargs):
    return _result(tmp_path, **kwargs).model


def _scope(model, tag):
    item = next(i.id for i in items(model).values() if i.tag is not None and i.tag.text == tag)
    function = next(f.id for f in functions(model).values() if f.item == item)
    return function_scopes(model, function)[0]


def _fed_codes(model):
    return [f for f in check_unprinted_sets(model) if f.code == "FED_DEVICE_NOT_PRINTED"]


def test_an_own_fed_device_is_keyed_by_its_feeding_unit_and_prints_on_that_unit_document(tmp_path) -> None:
    model = _build(tmp_path, by_others=True)
    unit, place = _scope(model, "M1")
    assert unit is not None
    assert place is not None
    printer = printing_document(model, unit, place)
    assert printer is not None
    assert documents(model)[printer].unit is not None
    assert _scope(model, "M2")[0] is None
    assert _fed_codes(model) == []


def test_an_own_fed_device_takes_the_document_of_its_place_before_its_feeding_unit(tmp_path) -> None:
    model = _build(tmp_path, documented="place")
    unit, place = _scope(model, "M1")
    printer = printing_document(model, unit, place)
    assert printer is not None
    assert documents(model)[printer].location == place
    assert _fed_codes(model) == []


def _unprinted_set_names(model) -> list[str]:
    return [f.message for f in check_unprinted_sets(model) if f.code == "UNPRINTED_SET"]


def test_a_fed_device_whose_place_has_no_document_is_an_unprinted_set_not_a_fed_refusal(tmp_path) -> None:
    result = _result(tmp_path, documented="bare")
    expect_codes(result, "UNPRINTED_SET")
    assert _fed_codes(result.model) == []
    assert [m for m in _unprinted_set_names(result.model) if "-M1" in m]


def test_a_fed_device_whose_place_has_a_document_raises_no_refusal(tmp_path) -> None:
    result = _result(tmp_path, documented="field")
    expect_codes(result, "UNPRINTED_SET")
    assert _fed_codes(result.model) == []
    assert not [m for m in _unprinted_set_names(result.model) if "-M1" in m]


def test_a_device_fed_by_two_documented_units_refuses_naming_both(tmp_path) -> None:
    result = _result(tmp_path, feeders=2, documented="all")
    expect_codes(result, "FED_DEVICE_NOT_PRINTED")
    (found,) = _fed_codes(result.model)
    assert "M1" in found.message
    assert "U1" in found.message
    assert "U2" in found.message


def test_a_device_fed_by_two_documented_units_raises_no_refusal_when_its_own_place_has_a_document(tmp_path) -> None:
    assert _fed_codes(_build(tmp_path, feeders=2, documented="all_field")) == []


@pytest.mark.parametrize("documented", ["unit", "place"])
def test_a_documented_feeder_raises_no_refusal(tmp_path, documented: str) -> None:
    assert _fed_codes(_build(tmp_path, documented=documented)) == []


def test_a_unit_interior_set_at_the_unit_own_location_keeps_the_unit_document_beside_a_place_document(tmp_path) -> None:
    model = _build(tmp_path, documented="own")
    unit, place = _scope(model, "M1")
    own = unit_location(model, unit)
    assert own not in {None, place}
    printer = printing_document(model, unit, None)
    assert printer is not None
    assert documents(model)[printer].unit is not None


def test_a_fed_device_port_is_read_in_no_unit_while_its_set_is_owned_by_the_feeder(tmp_path) -> None:
    model = _build(tmp_path, by_others=True)
    unit, place = _scope(model, "M1")
    assert unit is not None
    assert place is not None
    m1 = next(i.id for i in items(model).values() if i.tag is not None and i.tag.text == "M1")
    function = next(f.id for f in functions(model).values() if f.item == m1)
    port = next(p.id for p in terminals(model).values() if p.function == function)
    assert port_scopes(model, port) == {None}


def test_an_unprinted_set_names_only_the_items_of_that_set_not_those_of_a_printed_set_at_its_place(tmp_path) -> None:
    d = fr.design("demo_parts", location="PLANT")
    field = d.location("FIELD", "Field")
    cover = tmp_path / "c.md"
    cover.write_text("# Plant\n", encoding="utf-8")
    units = [d.add(_cabinet, f"U{k}") for k in (1, 2)]
    for k, unit in enumerate(units, 1):
        motor = d.device(f"M{k}", "DEMO-MOTOR-4KW", location=field)
        for number, pin in enumerate(("U", "V", "W"), 1):
            fr.series(unit.out[number], getattr(motor.motor, pin), wire=2.5)
    result = built(d, fr.document(subject_name(units[1]), units[1], pages=PRESET, cover=cover))
    expect_codes(result, "UNPRINTED_SET")
    (found,) = [f.message for f in check_unprinted_sets(result.model) if "-M1" in f.message]
    assert "-M2" not in found


def test_two_documents_of_one_place_name_both_and_the_action(tmp_path) -> None:
    """The first document of a place prints its sets; the second prints none, so the build says so (R6262)."""
    d = fr.design("demo_parts", location="PLANT")
    field = d.location("FIELD", "Field")
    d.device("M1", "DEMO-MOTOR-4KW", location=field)
    covers = [tmp_path / f"{name}.md" for name in ("a", "b")]
    for cover in covers:
        cover.write_text("# Field\n", encoding="utf-8")
    result = built(d, *(fr.document(cover.stem, field, pages=PRESET, cover=cover) for cover in covers))
    (found,) = [f for f in check_unprinted_sets(result.model) if f.code == "DOCUMENT_SUBJECT_TWICE"]
    assert set(found.subjects) == set(documents(result.model))
    assert {"documents a, b have one subject", "documents b, a have one subject"} & {found.message[:31]}
    assert "keep one document per location or unit" in found.message
