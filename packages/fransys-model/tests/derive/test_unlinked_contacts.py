"""A contact function with no pole link pairs its pins by elecdef `pair_poles`: an odd number takes the next, any other pin stands alone.

The pairing skips earth pins and does not filter by name: a pin never vanishes (model-0128, G3).
"""

import pytest
from plant import Plant

from fransys_model.derive import changeover_throws
from fransys_model.derive.contact_entries import contact_entries
from fransys_model.elecdef import TerminalRole
from fransys_model.kernel import Id, Model, make_id
from fransys_model.vocab import FunctionKind, PartCategory
from fransys_model.vocab.enums import TerminalBoundary
from fransys_model.vocab.tables import functions
from fransys_model.vocab.templates import FunctionTemplate, Part, TerminalTemplate
lazy from fransys_model.vocab.core import Function


def _built(pins: dict[str, TerminalBoundary | TerminalRole], markings: dict[str, str] | None = None) -> tuple[Model, Id[Function]]:
    """A model with one `contact_make` function with `pins` and no link, and that function."""
    plant = Plant()
    part = Part(
        id=make_id(Part, ("blk",)),
        key=("blk",),
        mpn="EXAMPLE-BLK",
        manufacturer="Example Co",
        description="Invented",
        category=PartCategory.ELECTROMECHANICAL,
        class_code="K",
    )
    template = FunctionTemplate(
        id=make_id(FunctionTemplate, ("blk", "fn")),
        key=("blk", "fn"),
        part=part.id,
        name="fn",
        kind=FunctionKind.CONTACT_MAKE,
    )
    plant.add(part, template)
    item = plant.item("k", part=part.id, designation="K1")
    function = plant.function(item, "fn", template=template.id, kind=FunctionKind.CONTACT_MAKE)
    for name, role in pins.items():
        pin = TerminalTemplate(
            id=make_id(TerminalTemplate, ("blk", "fn", name)),
            key=("blk", "fn", name),
            function=template.id,
            name=name,
            boundary=role if isinstance(role, TerminalBoundary) else TerminalBoundary.GENERIC,
            pin_role=role if isinstance(role, TerminalRole) else None,
        )
        plant.add(pin)
        plant.port(function, name, template=pin.id, marking=(markings or {}).get(name))
    return plant.model(), function


def _entries(pins: dict[str, TerminalBoundary | TerminalRole], markings: dict[str, str] | None = None) -> list[str]:
    """The NO entries' marks of one `contact_make` function with `pins` and no link."""
    model, function = _built(pins, markings)
    no, nc = contact_entries(model, functions(model)[function])
    assert nc == []
    return [mark for _, _, mark in no]


@pytest.mark.parametrize(
    ("pins", "marks"),
    [
        ({"1": TerminalBoundary.GENERIC, "2": TerminalBoundary.GENERIC, "3": TerminalBoundary.GENERIC}, ["1-2", "3"]),
        ({"A": TerminalBoundary.GENERIC, "B": TerminalBoundary.GENERIC, "C": TerminalBoundary.GENERIC}, ["A", "B", "C"]),
        ({"1": TerminalBoundary.GENERIC, "2": TerminalBoundary.GENERIC, "PE": TerminalRole.PE}, ["1-2"]),
    ],
    ids=["odd digit pin", "named pins stand alone", "earth pin left out"],
)
def test_unlinked_pins_pair_and_the_odd_pin_is_listed_last(pins, marks) -> None:
    """Catches a pin vanishing, unmated named pins pairing by position, and an earth pin joining a pole."""
    assert _entries(pins) == marks


def test_a_function_that_is_not_a_changeover_has_no_throws() -> None:
    """Catches `changeover_throws` answering a non-changeover with a pole (the caller's kind guard relied on it)."""
    model, function = _built({"1": TerminalBoundary.GENERIC, "2": TerminalBoundary.GENERIC})
    assert changeover_throws(model, function) == ()


@pytest.mark.parametrize(
    ("pins", "markings", "marks"),
    [
        (("L1",), {"L1": "1"}, ["1"]),
        (("A/B", "C"), {}, ["A/B", "C"]),
    ],
    ids=["the marking is printed, not the name", "a name with a slash and no marking prints in full"],
)
def test_a_pole_prints_its_terminal_marking(pins, markings, marks) -> None:
    """Catches a contact list that splits the name at "/" (or prints the name) where the part states a marking."""
    assert _entries(dict.fromkeys(pins, TerminalBoundary.GENERIC), markings) == marks
