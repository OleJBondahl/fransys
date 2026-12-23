"""VALUE-TEXT: a part's value prints as the tag slot's second line (R4190, R4199); one home, `tag_lines`; a generic box adds more (R5250)."""

from dataclasses import replace
from typing import Any

import pytest
from derive_helpers import house_record
from plant import Plant

from fransys_model.derive import printed_tag
from fransys_model.derive.passes.numbering import assign
from fransys_model.elecdef import At, Current, Range, Rating, Role, Unit
from fransys_model.kernel import Origin, evolve, make_id
from fransys_model.layout import ExportForm
from fransys_model.vocab.enums import FunctionKind
from fransys_model.vocab.facets.rating import OperatingFacet, PartRatingFacet, RatingFacet
from fransys_model.vocab.operating import Operating
from fransys_model.vocab.templates import FunctionTemplate


def _resistor_tag(value: str) -> str:
    plant = Plant()
    part_id = plant.part("R")
    plant.records = [replace(r, value=value) if r.id == part_id else r for r in plant.records]
    item = plant.item("r", part=part_id)
    function = plant.function(item, "r", kind=FunctionKind.GENERIC)
    model, _ = assign(plant.model())
    return printed_tag(model, function)


@pytest.mark.rule("VALUE-TEXT")
def test_a_part_with_a_value_prints_it_as_the_tags_second_line() -> None:
    assert _resistor_tag("10k") == "-R1\n10k"


def test_a_part_without_a_value_prints_the_designation_alone() -> None:
    assert _resistor_tag("") == "-R1"


def _boxed_tag(mpn: str, description: str, value: str = "", *, kind: FunctionKind = FunctionKind.GENERIC) -> str:
    plant = Plant()
    part_id = plant.part("R")
    plant.records = [replace(r, mpn=mpn, description="Catalogue text", value=value) if r.id == part_id else r for r in plant.records]
    function = plant.function(plant.item("r", part=part_id, description=description), "r", kind=kind)
    model, _ = assign(plant.model())
    return printed_tag(model, function, boxed=True)


@pytest.mark.rule("VALUE-TEXT")
@pytest.mark.parametrize(
    ("mpn", "description", "value", "kind", "want"),
    [
        ("M4P", "Sensor", "", FunctionKind.GENERIC, "-R1\nSensor"),
        ("", "Sensor", "", FunctionKind.GENERIC, "-R1\nSensor"),
        ("M4P", "", "", FunctionKind.GENERIC, "-R1"),
        ("M4P", "", "", FunctionKind.CONNECTOR, "-R1\nM4P"),
        ("M4P", "Plug", "", FunctionKind.CONNECTOR, "-R1\nPlug\nM4P"),
        ("M4P", "Sensor", "10k", FunctionKind.GENERIC, "-R1\nSensor\n10k"),
    ],
)
def test_a_generic_box_prints_designation_authored_description_connector_mpn_and_value_each_left_out_when_empty(
    mpn: str, description: str, value: str, kind: FunctionKind, want: str
) -> None:
    """The part's catalogue text never prints in a head (R5321); the MPN only when every function is a connector (CB4)."""
    assert _boxed_tag(mpn, description, value, kind=kind) == want


def _named_tag(name: str) -> str:
    plant = Plant()
    function = plant.function(plant.item("r", part=plant.part("R")), "r", kind=FunctionKind.GENERIC)
    boundary = plant.boundary(plant.unit("u"), function)
    plant.records = [replace(r, name=name) if r.id == boundary else r for r in plant.records]
    model, _ = assign(plant.model())
    return printed_tag(model, function, boxed=True)


@pytest.mark.rule("VALUE-TEXT")
@pytest.mark.parametrize(("name", "want"), [("OUT", "-R1\nInvented\nOUT"), ("R1", "-R1\nInvented")])
def test_a_generic_box_prints_the_interface_name_only_when_it_differs_from_the_designations_last_level(name: str, want: str) -> None:
    assert _named_tag(name) == want


_AMPS = (Range(Role.RATED, nom=Unit.A(10), at=At(Current.DC)),)
_VOLTS = (Range(Role.RATED, nom=Unit.V(24), at=At(Current.DC)),)
_FOUR = (Range(Role.RATED, nom=Unit.A(4)),)


def _caption(kind: FunctionKind, ranges: tuple[Range, ...], how: dict[str, Any]) -> str:
    """The tag of one function of `kind`, whose template (a coil's envelope) or fitted link states `ranges`."""
    plant = Plant()
    part = plant.part("F", description="Catalogue text")
    plant.records = [replace(r, value=how.get("value", "")) if r.id == part else r for r in plant.records]
    template = make_id(FunctionTemplate, ("t",))
    plant.add(FunctionTemplate(id=template, key=("t",), part=part, name="f", kind=kind))
    if kind is FunctionKind.COIL:
        plant.add(OperatingFacet(id=make_id(OperatingFacet, ("o",)), key=("o",), subject=template, operating=Operating(voltage=ranges)))
    elif ranges:
        rating = Rating(voltage=ranges) if kind is FunctionKind.LOAD else Rating(current=ranges)
        plant.add(RatingFacet(id=make_id(RatingFacet, ("r",)), key=("r",), subject=template, rating=rating))
    item = plant.item("i", part=part, description=how.get("description", "Pump"))
    function = plant.function(item, "f", template=template, kind=kind)
    for i, ranges_of_link in enumerate(how.get("links", ())):
        linked = plant.part("E", key=f"link{i}")
        key = (f"l{i}",)
        plant.add(PartRatingFacet(id=make_id(PartRatingFacet, key), key=key, subject=linked, rating=Rating(current=ranges_of_link)))
        plant.item(f"link{i}", part=linked, parent=item)
    if "also" in how:  # a second function of the item, a load
        second = make_id(FunctionTemplate, ("u",))
        plant.add(FunctionTemplate(id=second, key=("u",), part=part, name="g", kind=FunctionKind.LOAD))
        plant.add(RatingFacet(id=make_id(RatingFacet, ("s",)), key=("s",), subject=second, rating=Rating(voltage=how["also"])))
        plant.function(item, "g", template=second, kind=FunctionKind.LOAD)
    model, _ = assign(plant.model())
    form = replace(house_record(ExportForm), device_caption=how.get("option", True))
    model = evolve(model, put=(form,), remove=(form.id,), origin=Origin(file="test_tag_lines.py", line=1, note="the option"))
    return printed_tag(model, function, boxed=how.get("boxed", False))


@pytest.mark.rule("DEVICE-CAPTION")
@pytest.mark.parametrize(
    ("kind", "ranges", "how", "want"),
    [
        (FunctionKind.PROTECTION, _AMPS, {}, "-F1\nPump\n10 A"),
        (FunctionKind.COIL, _VOLTS, {}, "-F1\nPump\n24 V DC"),
        (FunctionKind.LOAD, _VOLTS, {}, "-F1\nPump\n24 V DC"),
        (FunctionKind.CONTACT_MAKE, _AMPS, {}, "-F1\nPump"),
        (FunctionKind.PROTECTION, _AMPS, {"value": "gG"}, "-F1\nPump\ngG"),
        (FunctionKind.PROTECTION, (), {"description": ""}, "-F1"),
        (FunctionKind.PROTECTION, (Range(Role.RATED, max=Unit.A(10)),), {}, "-F1\nPump"),
        (FunctionKind.PROTECTION, _AMPS, {"links": (_FOUR,)}, "-F1\nPump\n4 A"),
        (FunctionKind.PROTECTION, _AMPS, {"links": (_FOUR, (Range(Role.RATED, nom=Unit.A(6)),))}, "-F1\nPump"),
        (FunctionKind.PROTECTION, _AMPS + _FOUR, {}, "-F1\nPump"),
        (FunctionKind.PROTECTION, (*_AMPS, Range(Role.RATED, nom=Unit.A(10), at=At(Current.AC))), {}, "-F1\nPump\n10 A"),
        (FunctionKind.COIL, (*_VOLTS, Range(Role.RATED, nom=Unit.V(230), at=At(Current.AC))), {}, "-F1\nPump"),
        (FunctionKind.LOAD, _VOLTS, {"also": (Range(Role.RATED, nom=Unit.V(230)),), "boxed": True}, "-F1\nPump"),
        (FunctionKind.CONTACT_MAKE, (), {"also": _VOLTS, "boxed": True}, "-F1\nPump\n24 V DC"),
        (FunctionKind.PROTECTION, _AMPS, {"option": False}, "-F1"),
        (FunctionKind.PROTECTION, _AMPS, {"option": False, "boxed": True}, "-F1\nPump"),
        (FunctionKind.PROTECTION, _AMPS, {"boxed": True}, "-F1\nPump\n10 A"),
    ],
)
def test_a_device_caption_prints_the_authored_text_and_the_figure_by_the_option(
    kind: FunctionKind, ranges: tuple[Range, ...], how: dict[str, Any], want: str
) -> None:
    """DC1' to DC4' (R6601, R6655): never the part's text, a figure only when every stated one agrees, nothing with the option off."""
    assert _caption(kind, ranges, how) == want
