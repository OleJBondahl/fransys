"""Exact `bom_lines` rows on tiny invented plants: scope, unit lines, contact lines, ordering and supplier numbers."""

from dataclasses import replace
from typing import TYPE_CHECKING, Any, cast

import pytest
from derive_helpers import house_record, with_house
from plant import Plant

from fransys_model.derive import bom_lines, diagram_readings, overview_units
from fransys_model.derive.bom import TOP_LEVEL
from fransys_model.derive.passes.numbering import assign
from fransys_model.kernel import Origin, SchemaError, evolve, make_id
from fransys_model.layout import Lists
from fransys_model.vocab.core import Item, Unit, UnitRelease
from fransys_model.vocab.enums import FunctionKind
from fransys_model.vocab.facets import ContactFit, ContactsFacet, SupplyFacet
from fransys_model.vocab.facets.terminal import TerminalFacet

if TYPE_CHECKING:
    from fransys_model.kernel import Id, Model
    from fransys_model.vocab.templates import Part


def _model(plant: Plant) -> Model:
    """The plant frozen and numbered."""
    return assign(plant.model())[0]


def _external(plant: Plant, item: Id[Item]) -> None:
    """Mark `item` external in the plant's records."""
    plant.records[:] = [replace(r, external=True) if isinstance(r, Item) and r.id == item else r for r in plant.records]


def _release(plant: Plant, name: str, *, title: str, number: str) -> None:
    """Add a unit release carrying `title` and `number`, before `plant.unit` would add a bare one."""
    key = ("unit_release", name, "1", "1")
    plant.add(UnitRelease(id=make_id(UnitRelease, key), key=key, name=name, version=1, revision=1, interface="1", title=title, number=number))


def _supply(plant: Plant, part: Id[Part], key: str, supplier: str, number: str) -> None:
    """Add one supplier's part number for `part`."""
    plant.add(SupplyFacet(id=make_id(SupplyFacet, (key,)), key=(key,), subject=part, supplier=supplier, supplier_part_number=number, note=""))


def _with_bom_supplier(model: Model, supplier: str) -> Model:
    """`model` with `[lists.bom] supplier` set to `supplier`."""
    lists = house_record(Lists)
    chosen = replace(lists, suppliers=frozendict({"bom": supplier}))
    origin = Origin(file="t", line=0, note="t")
    return evolve(with_house(model), put=(chosen,), remove=(lists.id,), origin=origin)


def _rows(model: Model, scope=None, **kw) -> list[tuple[object, ...]]:
    """`(mpn, count, designations)` per line."""
    return [(ln.mpn, ln.count, ln.designations) for ln in bom_lines(model, scope, **kw)]


# ---- part lines ----------------------------------------------------------------------------------------------------------------------


def test_a_part_line_carries_every_field_of_its_part() -> None:
    """Catches a swapped or dropped field (manufacturer, description, revision, supplier) of a part line."""
    plant = Plant()
    part = plant.part("K", description="Demo relay")
    plant.item("a", part=part, designation="K1")
    (line,) = bom_lines(_model(plant))
    assert (line.part, line.mpn, line.manufacturer, line.description, line.count) == (part, "EXAMPLE-K", "Example Co", "Demo relay", 1)
    assert (line.designations, line.revision, line.supplier_part_number) == (("-K1",), "", "")


def test_the_count_is_the_installed_items_not_the_designations() -> None:
    """Catches `count` off by one, or taken from the designation list."""
    plant = Plant()
    holder = plant.item("h", part=plant.part("H"), designation="F11")
    for n in (1, 2, 3):
        plant.item(f"l{n}", part=plant.part("F"), parent=holder)
    assert _rows(_model(plant)) == [("EXAMPLE-F", 3, ("-F11",)), ("EXAMPLE-H", 1, ("-F11",))]


def test_an_uninstalled_item_is_not_counted_or_printed() -> None:
    """Catches `installed` inverted or dropped."""
    plant = Plant()
    part = plant.part("K")
    plant.item("a", part=part, designation="K1")
    plant.item("b", part=part, designation="K2", installed=False)
    assert _rows(_model(plant)) == [("EXAMPLE-K", 1, ("-K1",))]


def test_a_part_with_only_uninstalled_items_has_no_line() -> None:
    """Catches the empty-line guard of `_part_lines` dropped."""
    plant = Plant()
    plant.item("a", part=plant.part("K"), designation="K1", installed=False)
    assert bom_lines(_model(plant)) == ()


def test_an_external_item_is_not_counted() -> None:
    """Catches `not external` inverted or dropped in `_part_lines`."""
    plant = Plant()
    part = plant.part("K")
    plant.item("a", part=part, designation="K1")
    out = plant.item("b", part=part, designation="K2")
    _external(plant, out)
    assert _rows(_model(plant)) == [("EXAMPLE-K", 1, ("-K1",))]


def test_an_item_without_a_part_has_no_line() -> None:
    """Catches a part-less item reaching the lines."""
    plant = Plant()
    plant.item("a", designation="K1")
    assert bom_lines(_model(plant)) == ()


def test_designations_sort_by_digit_value_not_text_or_insertion() -> None:
    """Catches the `bom_sort_key` of `_part_lines` dropped or a text sort: K2 before K10."""
    plant = Plant()
    part = plant.part("K")
    for tag in ("K10", "K2", "K1"):
        plant.item(tag, part=part, designation=tag)
    assert _rows(_model(plant)) == [("EXAMPLE-K", 3, ("-K1", "-K2", "-K10"))]


def test_lines_sort_by_first_designation() -> None:
    """Catches the final line sort dropped; the lines run by first designation (OL-7), here also in MPN order."""
    plant = Plant()
    plant.item("z", part=plant.part("Z", mpn="B-1"), designation="K2")
    plant.item("a", part=plant.part("A", mpn="A-1"), designation="K1")
    first, second = plant.part("P", key="p-1", mpn="C-1"), plant.part("Q", key="p-2", mpn="C-1")
    plant.item("p", part=first, designation="K3")
    plant.item("q", part=second, designation="K4")
    lines = bom_lines(_model(plant))
    assert [ln.mpn for ln in lines] == ["A-1", "B-1", "C-1", "C-1"]
    assert [ln.part for ln in lines[2:]] == [first, second]  # by first designation, K3 then K4


def test_a_strip_prints_once_for_all_its_terminals_and_leads_the_others() -> None:
    """Catches the strip branch of `_part_designations`: dedup dropped, order of strips and others swapped."""
    plant = Plant()
    part = plant.part("Z")
    plant.item("loose", part=part, designation="K1")
    for number, size in ((2, 2), (1, 2)):
        strip = plant.item(f"strip{number}", part=plant.part(f"X{number}"), designation=f"X{number}")
        for index in range(1, size + 1):
            terminal = plant.item(f"t{number}-{index}", part=part, parent=strip)
            key = ("t", f"{number}-{index}")
            plant.add(TerminalFacet(id=make_id(TerminalFacet, key), key=key, subject=terminal, group="", index=index))
    assert [r for r in _rows(_model(plant)) if r[0] == "EXAMPLE-Z"] == [("EXAMPLE-Z", 5, ("-X1", "-X2", "-K1"))]


def test_a_holder_and_its_accessories_print_one_text() -> None:
    """Catches the accessory dedup (`key in printed`) of `_holder_designations`."""
    plant = Plant()
    link = plant.part("F")
    for tag in ("F11", "F21"):
        holder = plant.item(f"h{tag}", part=plant.part("H"), designation=tag)
        for n in (1, 2):
            plant.item(f"l{tag}{n}", part=link, parent=holder)
    assert _rows(_model(plant)) == [("EXAMPLE-F", 4, ("-F11", "-F21")), ("EXAMPLE-H", 2, ("-F11", "-F21"))]


def test_a_holder_of_the_same_part_as_its_accessory_prints_once() -> None:
    """Catches the `via_accessory` skip of `_holder_designations`: accessory first, then its holder of one part."""
    plant = Plant()
    part = plant.part("F")
    holder = plant.item("zz-holder", part=part, designation="F11")
    plant.item("aa-link", part=part, parent=holder)
    assert _rows(_model(plant)) == [("EXAMPLE-F", 2, ("-F11",))]


# ---- scope ---------------------------------------------------------------------------------------------------------------------------


def _scoped_plant() -> tuple[Plant, Id[Item], Id[Item], Id[Item]]:
    """A board `A1` holding relay `K1`, and a loose relay `K2`."""
    plant = Plant()
    board = plant.item("board", part=plant.board_part(), designation="A1")
    inside = plant.item("inside", part=plant.part("K"), parent=board, designation="K1")
    outside = plant.item("outside", part=plant.part("K"), designation="K2")
    return plant, board, inside, outside


def test_an_item_scope_covers_the_item_and_its_descendants_only() -> None:
    """Catches the item scope losing the root, its descendants, or leaking siblings."""
    plant, board, inside, _ = _scoped_plant()
    model = _model(plant)
    assert [ln.count for ln in bom_lines(model, inside)] == [1]
    assert sum(ln.count for ln in bom_lines(model, board)) == 2
    assert _rows(model, inside) == [("EXAMPLE-K", 1, ("-A1-K1",))]


def test_an_unknown_item_scope_is_refused() -> None:
    """Catches `require` dropped in `_scope_items`."""
    plant, *_ = _scoped_plant()
    with pytest.raises(SchemaError):
        bom_lines(_model(plant), make_id(Item, ("nope",)))


def test_a_scope_of_another_kind_is_refused() -> None:
    """Catches the kind check of `_scope_items` dropped: a part id is neither item nor node nor unit."""
    plant, *_ = _scoped_plant()
    with pytest.raises(SchemaError):
        bom_lines(_model(plant), cast("Any", plant.part("K")))


def test_a_location_scope_covers_the_items_at_it() -> None:
    """Catches the aspect-node scope branch."""
    plant = Plant()
    part = plant.part("K")
    here, there = plant.item("a", part=part, designation="K1"), plant.item("b", part=part, designation="K2")
    node = plant.location("c1", "Cab")
    plant.place(here, node)
    plant.place(there, plant.location("c2", "Other"))
    assert _rows(_model(plant), node) == [("EXAMPLE-K", 1, ("-K1",))]


def test_without_removes_items_from_the_whole_model_and_from_a_scope() -> None:
    """Catches `without` ignored, or `covered is None` swapped in `_in_scope`."""
    plant, board, inside, outside = _scoped_plant()
    model = _model(plant)
    assert {ln.mpn: ln.count for ln in bom_lines(model)}["EXAMPLE-K"] == 2
    assert {ln.mpn: ln.count for ln in bom_lines(model, without=[outside])}["EXAMPLE-K"] == 1
    assert {ln.mpn: ln.count for ln in bom_lines(model, board, without=[inside])}.get("EXAMPLE-K") is None
    assert {ln.mpn: ln.count for ln in bom_lines(model, board, without=[outside])}["EXAMPLE-K"] == 1


def test_without_nothing_leaves_the_scope_as_it_is() -> None:
    """Catches the `not without` shortcut turned into an always-subtract."""
    plant, board, *_ = _scoped_plant()
    model = _model(plant)
    assert bom_lines(model, board, without=()) == bom_lines(model, board)
    assert sum(ln.count for ln in bom_lines(model, without=())) == 3


# ---- unit lines ----------------------------------------------------------------------------------------------------------------------


def _units() -> Plant:
    """Two top-level instances of release `io` (tags U2, U10) with a root each, and one of `psu` 1.2 inside a unit."""
    plant = Plant()
    _release(plant, "io", title="Demo io board", number="DEMO-IO")
    for key, tag in (("u10", "U10"), ("u2", "U2")):
        unit = plant.unit(key, name="io", tag=tag)
        plant.item(f"{key}-root", part=plant.part("A"), unit=unit, designation="A1")
    return plant


def test_unit_instances_of_one_release_make_one_line_with_sorted_designations() -> None:
    """Catches the group key, `count`, the designation sort and `mpn`/`description` from number/title in `_unit_lines`."""
    (line,) = [ln for ln in bom_lines(_model(_units()), TOP_LEVEL) if ln.part is None]
    assert (line.mpn, line.manufacturer, line.description, line.count) == ("DEMO-IO", "", "Demo io board", 2)
    assert (line.designations, line.revision, line.supplier_part_number) == (("-U2", "-U10"), "1.1", "")


def test_a_unit_without_a_number_prints_its_name_as_mpn() -> None:
    """Catches `first.number or name` changed to number alone."""
    plant = Plant()
    plant.unit("u", name="io", tag="U1")
    (line,) = bom_lines(_model(plant), TOP_LEVEL)
    assert (line.mpn, line.description) == ("io", "")


def test_releases_of_one_name_make_a_line_each_in_release_order() -> None:
    """Catches the group key losing version or revision, and `release_order` compared as text: 1.9 before 1.10."""
    plant = Plant()
    plant.unit("a", name="io", version=1, revision=10, tag="U2")
    plant.unit("b", name="io", version=1, revision=9, tag="U1")
    plant.unit("c", name="io", version=2, revision=1, tag="U3")
    lines = bom_lines(_model(plant), TOP_LEVEL)
    assert [(ln.revision, ln.count, ln.designations) for ln in lines] == [("1.9", 1, ("-U1",)), ("1.10", 1, ("-U2",)), ("2.1", 1, ("-U3",))]


def test_a_unit_line_sorts_among_part_lines_by_designation_and_mpn() -> None:
    """Catches `_bom_line_key` dropping `mpn`, the order element or the `(0, 0)` of a part line."""
    plant = Plant()
    plant.unit("u", name="MID", tag="K3")
    plant.item("a", part=plant.part("A", mpn="AAA"), designation="K1")
    plant.item("z", part=plant.part("Z", mpn="ZZZ"), designation="K4")
    plant.item("m", part=plant.part("M", mpn="MID"), designation="K2")
    lines = bom_lines(_model(plant), TOP_LEVEL)
    assert [(ln.mpn, ln.part is None) for ln in lines] == [("AAA", False), ("MID", False), ("MID", True), ("ZZZ", False)]


def test_a_unit_instance_is_named_by_its_tag_even_with_roots() -> None:
    """Catches the tag branch of `_instance_designations` skipped."""
    (line,) = [ln for ln in bom_lines(_model(_units()), TOP_LEVEL) if ln.part is None]
    assert "-A1" not in line.designations


def test_an_untagged_instance_with_one_root_prints_the_roots_designation() -> None:
    """Catches the `len(roots) == 1` branch of `_instance_designations`."""
    plant = Plant()
    unit = plant.unit("u", name="io")
    plant.item("r", part=plant.part("A"), unit=unit, designation="A7")
    plant.item("k", part=plant.part("K"), unit=unit, parent=make_id(Item, ("r",)), designation="K1")
    (line,) = [ln for ln in bom_lines(_model(plant), TOP_LEVEL) if ln.part is None]
    assert line.designations == ("-A7",)


def test_an_untagged_instance_with_several_roots_prints_each_root_in_bom_order() -> None:
    """Catches the final roots branch: bom sort dropped, one text per root."""
    plant = Plant()
    unit = plant.unit("u", name="io")
    for tag in ("K10", "K2"):
        plant.item(tag, part=plant.part("K"), unit=unit, designation=tag)
    (line,) = [ln for ln in bom_lines(_model(plant), TOP_LEVEL) if ln.part is None]
    assert (line.count, line.designations) == (1, ("-K2", "-K10"))


def test_a_located_instance_prints_its_locations_once_instead_of_its_roots() -> None:
    """Catches the location branch of `_instance_designations`: set dedup, sort, and roots without a location adding nothing."""
    plant = Plant()
    unit = plant.unit("u", name="io")
    here = plant.location("c1", "Cab")
    for key in ("a", "b"):
        item = plant.item(key, part=plant.part("K"), unit=unit, designation=f"K{key}")
        plant.place(item, here)
    plant.item("c", part=plant.part("K"), unit=unit, designation="Kc")
    (line,) = [ln for ln in bom_lines(_model(plant), TOP_LEVEL) if ln.part is None]
    assert line.designations == ("+Cab",)


def test_an_instance_with_no_designation_still_counts() -> None:
    """Catches `count` taken from the designation list in `_unit_lines`."""
    plant = Plant()
    plant.unit("u", name="io")
    (line,) = bom_lines(_model(plant), TOP_LEVEL)
    assert (line.count, line.designations) == (1, ())


# ---- unit and top-level scopes -------------------------------------------------------------------------------------------------------


def _board_unit(*, nested: bool = True) -> tuple[Plant, Id[Unit]]:
    """A unit whose sole root `A1` holds two relays, with a nested unit `U1` of release `psu` and a loose top-level relay."""
    plant = Plant()
    unit = plant.unit("outer", name="outer", tag="U9")
    root = plant.item("root", part=plant.board_part(), unit=unit, designation="A1")
    for tag in ("K2", "K1"):
        plant.item(tag, part=plant.part("K"), unit=unit, parent=root, designation=tag)
    if nested:
        inner = plant.unit("inner", name="psu", parent=unit, tag="U1")
        plant.item("inner-root", part=plant.part("P"), unit=inner, designation="P1")
    plant.item("loose", part=plant.part("L"), designation="L1")
    return plant, unit


def test_a_unit_scope_lists_its_own_items_and_one_line_per_nested_unit() -> None:
    """Catches `_unit_scope` using the wrong index (own items vs nested unit's, children vs top level)."""
    plant, unit = _board_unit()
    rows = [(ln.mpn, ln.part is None, ln.count, ln.designations) for ln in bom_lines(_model(plant), unit)]
    assert rows == [("EXAMPLE-BOARD", False, 1, ("-A1",)), ("EXAMPLE-K", False, 2, ("-K1", "-K2")), ("psu", True, 1, ("-U1",))]


def test_a_units_sole_root_prints_no_designation_in_its_own_bom_only() -> None:
    """Catches `is_own_unit_root` ignored, or the `unit` not passed on to `_holder_designations`: the line stays, the cell is empty."""
    plant, unit = _board_unit(nested=False)
    model = _model(plant)
    assert {ln.mpn: ln.designations for ln in bom_lines(model, unit)}["EXAMPLE-BOARD"] == ()
    assert {ln.mpn: ln.designations for ln in bom_lines(model)}["EXAMPLE-BOARD"] == ("-U9",)


def test_a_unit_that_holds_a_nested_unit_has_no_tagless_item_in_its_bom() -> None:
    """Catches a lone cable beside nested units printed with an empty tag, as the unit's whole board (R7348)."""
    plant = Plant()
    unit = plant.unit("outer", name="outer", tag="U9")
    for tag in ("U1", "U2"):
        plant.unit(tag, name="psu", parent=unit, tag=tag)
    plant.item("cable", part=plant.part("C"), unit=unit, designation="W1")
    model = _model(plant)
    assert {ln.mpn: ln.designations for ln in bom_lines(model, unit)}["EXAMPLE-C"] == ("-W1",)


def test_a_unit_scope_omits_items_outside_the_unit_and_of_nested_units() -> None:
    """Catches `covered` taken from the wrong unit: the loose relay and the nested root are not the outer unit's."""
    plant, unit = _board_unit()
    mpns = {ln.mpn for ln in bom_lines(_model(plant), unit)}
    assert "EXAMPLE-L" not in mpns
    assert "EXAMPLE-P" not in mpns


def test_the_top_level_scope_lists_loose_items_and_top_level_units_only() -> None:
    """Catches the `TopLevelScope` branch of `_scope_of`: `unit=None` items and units without a parent."""
    plant, _ = _board_unit()
    rows = [(ln.mpn, ln.part is None, ln.count, ln.designations) for ln in bom_lines(_model(plant), TOP_LEVEL)]
    assert rows == [("EXAMPLE-L", False, 1, ("-L1",)), ("outer", True, 1, ("-U9",))]


def test_the_default_scope_has_no_unit_lines_and_counts_every_item() -> None:
    """Catches the unit lines leaking into the whole-model scope."""
    plant, _ = _board_unit()
    lines = bom_lines(_model(plant))
    assert all(ln.part is not None for ln in lines)
    assert sum(ln.count for ln in lines) == 5


def test_an_unknown_unit_scope_is_refused() -> None:
    """Catches `require` dropped in the unit branch of `_scope_of`."""
    plant, _ = _board_unit()
    with pytest.raises(SchemaError):
        bom_lines(_model(plant), make_id(Unit, ("nope",)))


def test_without_does_not_narrow_a_unit_scope() -> None:
    """Catches `without` applied in the unit branch of `_scope_of`, which the docstring excludes."""
    plant, unit = _board_unit()
    model = _model(plant)
    assert bom_lines(model, unit, without=[make_id(Item, ("K1",))]) == bom_lines(model, unit)


def test_without_narrows_a_top_level_scope_by_item_and_by_unit() -> None:
    """Catches `without` ignored for `TOP_LEVEL` (the early return) or applied to items only."""
    plant, _ = _board_unit()
    model = _model(plant)
    full = bom_lines(model, TOP_LEVEL)
    no_loose = bom_lines(model, TOP_LEVEL, without=[make_id(Item, ("loose",))])
    assert [ln.part for ln in full if ln not in no_loose] == [ln.part for ln in full if ln.designations == ("-L1",)] != []
    no_unit = bom_lines(model, TOP_LEVEL, without=[make_id(Unit, ("outer",))])
    assert [ln.part is None for ln in full].count(True) - [ln.part is None for ln in no_unit].count(True) == 1


def test_diagram_readings_is_the_overview_units() -> None:
    """Catches `diagram_readings` drifting from `overview_units` before a rule gives them different lists."""
    model = _model(_board_unit()[0])
    assert diagram_readings(model) == overview_units(model)
    assert diagram_readings(model)[0] is None


# ---- supplier part numbers -----------------------------------------------------------------------------------------------------------


def _supplied() -> Model:
    """Part `S` supplied by `Demo Supply` (DS-1) and `Other` (OT-9); part `B` unsupplied; one unit instance."""
    plant = Plant()
    has = plant.part("S")
    _supply(plant, has, "a", "Demo Supply", "DS-1")
    _supply(plant, has, "b", "Other", "OT-9")
    other = plant.part("O")
    _supply(plant, other, "c", "Other", "OT-5")
    plant.item("s", part=has, designation="K1")
    plant.item("b", part=plant.part("B"), designation="K2")
    plant.item("o", part=other, designation="K3")
    plant.unit("u", name="io", tag="U1")
    return _model(plant)


def _numbers(model: Model) -> dict[str, str]:
    """`supplier_part_number` per mpn, unit line included."""
    return {ln.mpn: ln.supplier_part_number for ln in bom_lines(model)}


@pytest.mark.parametrize(
    ("supplier", "expected"),
    [
        ("Demo Supply", {"EXAMPLE-S": "DS-1", "EXAMPLE-B": "", "EXAMPLE-O": ""}),
        ("Other", {"EXAMPLE-S": "OT-9", "EXAMPLE-B": "", "EXAMPLE-O": "OT-5"}),
        ("Nobody", {"EXAMPLE-S": "", "EXAMPLE-B": "", "EXAMPLE-O": ""}),
    ],
)
def test_a_line_carries_the_chosen_suppliers_number_of_its_own_part(supplier: str, expected: dict[str, str]) -> None:
    """Catches `subject == part` or `supplier ==` compare turned to `!=`, or the number taken from another part."""
    assert _numbers(_with_bom_supplier(_supplied(), supplier)) == expected


def test_no_supplier_chosen_gives_no_numbers() -> None:
    """Catches the `if supplier` guard: an unset supplier must not match a supply facet with an empty supplier name."""
    plant = Plant()
    part = plant.part("S")
    _supply(plant, part, "a", "", "EMPTY-1")
    plant.item("s", part=part, designation="K1")
    model = _model(plant)
    assert [ln.supplier_part_number for ln in bom_lines(model)] == [""]
    assert [ln.supplier_part_number for ln in bom_lines(_with_bom_supplier(model, ""))] == [""]


def test_a_unit_line_has_no_supplier_number() -> None:
    """Catches `_supplier_part_number(model, None)` matching a facet whose subject is another part."""
    model = _with_bom_supplier(_supplied(), "Other")
    assert [ln.supplier_part_number for ln in bom_lines(model, TOP_LEVEL) if ln.part is None] == [""]


# ---- contact lines -------------------------------------------------------------------------------------------------------------------


def _housing(plant: Plant, key: str, tag: str, pins: tuple[str, ...], fits: tuple[ContactFit, ...], **kw) -> Id[Item]:
    """A connector housing `tag` with a wire landing on each of `pins` and the contact `fits`."""
    item = plant.item(key, part=plant.part("HSG"), designation=tag, **kw)
    function = plant.function(item, "c", kind=FunctionKind.CONNECTOR)
    for pin in pins:
        port = plant.port(function, pin)
        plant.wire(port, plant.pin(f"far-{key}-{pin}", "f", "p"), key=f"w-{key}-{pin}")
    plant.add(ContactsFacet(id=make_id(ContactsFacet, (key,)), key=(key,), subject=item, fits=fits))
    return item


def _contacts(plant: Plant) -> Id[Part]:
    """The contact part `CR`, supplied by `Demo Supply`."""
    part = plant.part("CR", description="Demo crimp")
    _supply(plant, part, "cr", "Demo Supply", "DS-CR")
    return part


def test_a_contact_line_counts_used_pins_over_all_its_housings() -> None:
    """Catches `count` taken per housing, the `sum` dropped, or a field of the contact line mislabelled."""
    plant = Plant()
    crimp = _contacts(plant)
    fit = (ContactFit(pin=None, part=crimp),)
    _housing(plant, "p1", "P1", ("1", "2"), fit)
    _housing(plant, "p10", "P10", ("1",), fit)
    _housing(plant, "p2", "P2", ("1", "2", "3"), fit)
    model = _with_bom_supplier(_model(plant), "Demo Supply")
    (line,) = [ln for ln in bom_lines(model) if ln.part == crimp]
    assert (line.mpn, line.manufacturer, line.description, line.count) == ("EXAMPLE-CR", "Example Co", "Demo crimp", 6)
    assert (line.designations, line.revision, line.supplier_part_number) == (("-P1", "-P2", "-P10"), "", "DS-CR")


def test_a_pin_named_fit_beats_the_fit_for_every_pin_and_unwired_pins_count_nothing() -> None:
    """Catches the named/default contact choice and a count of ports instead of used pins."""
    plant = Plant()
    general, special = plant.part("CR", mpn="CR-A"), plant.part("CS", mpn="CR-B")
    _housing(plant, "p1", "P1", ("1", "2"), (ContactFit(pin=None, part=general), ContactFit(pin="2", part=special)))
    model = _model(plant)
    assert {ln.mpn: ln.count for ln in bom_lines(model)} == {"CR-A": 1, "CR-B": 1, "EXAMPLE-HSG": 1}


def test_an_uninstalled_external_or_out_of_scope_housing_gives_no_contacts() -> None:
    """Catches `installed`, `not external` and `covered` conditions of `_contact_lines` altered or dropped."""
    plant = Plant()
    crimp = plant.part("CR")
    fit = (ContactFit(pin=None, part=crimp),)
    _housing(plant, "p1", "P1", ("1",), fit)
    _housing(plant, "p2", "P2", ("1",), fit, installed=False)
    _external(plant, _housing(plant, "p3", "P3", ("1",), fit))
    _housing(plant, "p4", "P4", ("1", "2"), fit)
    model = _model(plant)
    assert [(ln.count, ln.designations) for ln in bom_lines(model) if ln.part == crimp] == [(3, ("-P1", "-P4"))]
    assert [(ln.count, ln.designations) for ln in bom_lines(model, make_id(Item, ("p1",))) if ln.part == crimp] == [(1, ("-P1",))]


def test_a_contact_part_without_a_covered_housing_has_no_line() -> None:
    """Catches the `if housings` guard of `_contact_lines`."""
    plant = Plant()
    crimp = plant.part("CR")
    _housing(plant, "p1", "P1", ("1",), (ContactFit(pin=None, part=crimp),))
    plant.item("other", part=plant.part("K"), designation="K1")
    model = _model(plant)
    assert [ln.part for ln in bom_lines(model, make_id(Item, ("other",)))] == [plant.part("K")]


def test_a_contact_line_follows_the_unit_scope_designation_rule() -> None:
    """Catches `own_unit` not passed to `_part_designations` from `_contact_lines`: a sole root housing prints nothing."""
    plant = Plant()
    crimp = plant.part("CR")
    unit = plant.unit("u", name="io", tag="U1")
    _housing(plant, "p1", "P1", ("1",), (ContactFit(pin=None, part=crimp),), unit=unit)
    model = _model(plant)
    assert [(ln.count, ln.designations) for ln in bom_lines(model, unit) if ln.part == crimp] == [(1, ())]
    assert [(ln.count, ln.designations) for ln in bom_lines(model) if ln.part == crimp] == [(1, ("-U1-P1",))]


def test_contact_lines_sort_with_part_lines_by_designation() -> None:
    """Catches the contact lines left out of the final sort."""
    plant = Plant()
    crimp = plant.part("CR", mpn="MMM")
    _housing(plant, "p1", "P1", ("1",), (ContactFit(pin=None, part=crimp),))
    plant.item("a", part=plant.part("A", mpn="AAA"), designation="K1")
    plant.item("z", part=plant.part("Z", mpn="ZZZ"), designation="K2")
    assert [ln.mpn for ln in bom_lines(_model(plant))] == ["AAA", "ZZZ", "EXAMPLE-HSG", "MMM"]
