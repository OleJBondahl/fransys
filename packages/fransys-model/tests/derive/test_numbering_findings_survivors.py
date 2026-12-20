"""Pins on the numbering findings, the assigned facets and the instance-tag check that mutation re-measure found loose.

Each test builds a tiny model with `Plant` and asserts the exact finding code, subjects, message and order.
"""

import dataclasses
from decimal import Decimal

from connector_builders import make_connector
from library_records import freeze
from plant import Plant

from fransys_model.derive.passes.numbering import assign, numbering_findings
from fransys_model.derive.passes.numbering_assigned import assigned_facets
from fransys_model.derive.passes.numbering_units import instance_tags_in, unit_tag_duplicates
from fransys_model.derive.unit_relative_key import unit_relative_key
from fransys_model.kernel import Draft, Finding, Id, Model, Origin, make_id
from fransys_model.refdef import Aspect, level_of
from fransys_model.vocab.aspects import AspectNode
from fransys_model.vocab.core import Item, Terminal, Unit
from fransys_model.vocab.enums import FunctionKind, PartCategory, TerminalBoundary
from fransys_model.vocab.facets.assigned_designation import AssignedDesignationFacet
from fransys_model.vocab.facets.cable import CableFacet, CableProductFacet, CoreFacet
from fransys_model.vocab.facets.reserved_designation import ReservedDesignationFacet
from fransys_model.vocab.facets.terminal import TerminalFacet
from fransys_model.vocab.finding_ref import ref
from fransys_model.vocab.tables import facets_of, items
from fransys_model.vocab.tables import units as units_table
from fransys_model.vocab.templates import FunctionTemplate, Part, TerminalTemplate

_DUP = "DESIGNATION_DUPLICATE"
_REF = "REFERENCE_DESIGNATION_DUPLICATE"
_PRODUCT = "PRODUCT_DESIGNATION_DUPLICATE"
_END = "HARNESS_END_AMBIGUOUS"
_PORT = "TERMINAL_DESIGNATION_DUPLICATE"
_SAME_PARENT = "another item with the same unit and parent has too"
_RETIRED = "a released revision of this unit's own version has already retired or moved"


def _findings(plant: Plant) -> tuple[Finding, ...]:
    """The findings of the whole numbering pass over `plant`'s model."""
    assigned, reserved = assign(plant.model())
    return numbering_findings(assigned, reserved)


def _of(findings: tuple[Finding, ...], code: str) -> list[Finding]:
    return [f for f in findings if f.code == code]


def _node(plant: Plant, key: str, aspect: Aspect, label: str) -> Id[AspectNode]:
    node = AspectNode(id=make_id(AspectNode, (key,)), key=(key,), aspect=aspect, parent=None, label=level_of(aspect, label), description="Invented")
    plant.add(node)
    return node.id


def _terminal(plant: Plant, key: str, strip: Id[Item], index: int) -> Id[Item]:
    item = plant.item(key, parent=strip)
    plant.add(TerminalFacet(id=make_id(TerminalFacet, (key, "t")), key=(key, "t"), subject=item, group="", index=index))
    return item


def _cable(plant: Plant, key: str, tag: str, a: Id[Terminal], b: Id[Terminal]) -> Id[Item]:
    """A cable item `tag` with one core between the ports `a` and `b`."""
    part = Part(
        id=make_id(Part, (key, "part")),
        key=(key, "part"),
        mpn=f"MPN-{key}",
        manufacturer="Example Co",
        description="Invented",
        category=PartCategory.CABLE,
        class_code="W",
    )
    product = CableProductFacet(
        id=make_id(CableProductFacet, (key, "product")),
        key=(key, "product"),
        subject=part.id,
        core_colours=(),
        cross_section_mm2=Decimal("0.5"),
        shielded=False,
    )
    cable = plant.item(key, designation=tag, part=part.id)
    plant.add(part, product, CableFacet(id=make_id(CableFacet, (key, "cable")), key=(key, "cable"), subject=cable, length_mm=None))
    core = plant.core(a, b, key=f"{key}-core", carrier=cable)
    plant.add(CoreFacet(id=make_id(CoreFacet, (key, "core")), key=(key, "core"), subject=core, index=1))
    return cable


# --- _duplicates, _collision, _sibling_groups, numbering_findings ---------------------------------------


def test_two_equal_tags_in_one_group_are_two_findings_with_the_sibling_reason() -> None:
    """Catches `_duplicates`/`_collision` changed in count, subject, reason text or `counts[text] > 1`."""
    plant = Plant()
    a = plant.item("a", designation="K1")
    b = plant.item("b", designation="K1")
    plant.item("c", designation="K2")
    model = plant.model()
    found = _of(_findings(plant), _DUP)
    assert [f.subjects for f in found] == sorted([(a,), (b,)])
    assert {f.message for f in found} == {
        f"item {ref(items(model)[a])} has the designation 'K1', which {_SAME_PARENT}",
        f"item {ref(items(model)[b])} has the designation 'K1', which {_SAME_PARENT}",
    }
    assert all(f.code == _DUP for f in found)


def test_distinct_tags_and_untagged_items_are_no_duplicate() -> None:
    """Catches a `_duplicates` that counts a `None` text or flags a lone text."""
    plant = Plant()
    plant.item("a", designation="K1")
    plant.item("b")
    plant.item("c")
    assert _of(_findings(plant), _DUP) == []


def test_an_assigned_text_never_collides_with_a_tag() -> None:
    """Catches an assigned text that reuses a sibling tag: it takes the first free number."""
    plant = Plant()
    part = plant.part("K")
    plant.item("a", designation="K1")
    plant.item("b", part=part)
    assigned, reserved = assign(plant.model())
    assert _of(numbering_findings(assigned, reserved), _DUP) == []


def test_a_reserved_text_alone_collides_with_the_released_reason() -> None:
    """Catches `_collision` ignoring `reserved`, or a changed reserved reason."""
    plant = Plant()
    a = plant.item("a", designation="K1")
    plant.item("b", designation="K2")
    model = plant.model()
    (found,) = _of(numbering_findings(model, {(None, None): frozenset({"K1"})}), _DUP)
    assert found.subjects == (a,)
    assert found.message == f"item {ref(items(model)[a])} has the designation 'K1', which {_RETIRED}"


def test_a_sibling_text_outranks_a_reserved_one_in_the_reason() -> None:
    """Catches `_collision` testing `reserved` before the sibling count."""
    plant = Plant()
    plant.item("a", designation="K1")
    plant.item("b", designation="K1")
    model = plant.model()
    found = _of(numbering_findings(model, {(None, None): frozenset({"K1"})}), _DUP)
    assert len(found) == 2
    assert all(f.message.endswith(_SAME_PARENT) for f in found)


def test_the_same_tag_in_two_units_is_no_duplicate() -> None:
    """Catches `_sibling_groups` keyed without `item.unit`."""
    plant = Plant()
    one, two = plant.unit("u1"), plant.unit("u2")
    plant.item("a", designation="K1", unit=one)
    plant.item("b", designation="K1", unit=two)
    assert _of(_findings(plant), _DUP) == []


def test_the_same_tag_under_two_boards_is_no_duplicate_but_under_one_it_is() -> None:
    """Catches `_sibling_groups` ignoring the designating ancestor."""
    plant = Plant()
    board = plant.board_part()
    one = plant.item("b1", designation="A1", part=board)
    two = plant.item("b2", designation="A2", part=board)
    plant.item("a", designation="K1", parent=one)
    plant.item("b", designation="K1", parent=two)
    c = plant.item("c", designation="K9", parent=one)
    d = plant.item("d", designation="K9", parent=one)
    found = _of(_findings(plant), _DUP)
    assert sorted(f.subjects for f in found) == sorted([(c,), (d,)])


def test_a_group_is_scoped_by_the_innermost_designating_ancestor() -> None:
    """Catches `_sibling_groups` taking `ancestors[0]` (outermost) for the scope."""
    plant = Plant()
    board = plant.board_part()
    outer = plant.item("outer", designation="A1", part=board)
    inner = plant.item("inner", designation="A2", part=board, parent=outer)
    plant.item("a", designation="K1", parent=outer)
    plant.item("b", designation="K1", parent=inner)
    assert _of(_findings(plant), _DUP) == []


def test_a_tagged_terminal_is_outside_every_sibling_group() -> None:
    """Catches `_sibling_groups` keeping terminals: a terminal never collides with a device."""
    plant = Plant()
    strip = plant.item("x1", designation="X1")
    term = _terminal(plant, "t1", strip, 1)
    plant.item("k", designation="K1")
    items_ = {r.id: r for r in plant.records if isinstance(r, Item)}
    plant.records[plant.records.index(items_[term])] = dataclasses.replace(items_[term], tag=level_of(Aspect.PRODUCT, "K1"))
    assert _of(_findings(plant), _DUP) == []


def test_the_findings_are_sorted_by_code_subjects_and_message() -> None:
    """Catches `numbering_findings` returning its groups unsorted or dropping `findings_sorted`."""
    plant = Plant()
    place = plant.location("c1", "C1")
    for key in ("z", "y", "x"):
        plant.place(plant.item(key, designation="K1"), place)
    found = _findings(plant)
    assert [f.code for f in found] == [_DUP, _DUP, _DUP, _PRODUCT, _REF]
    assert list(found) == sorted(found, key=lambda f: (f.code, f.subjects, f.message))


# --- _reserved_texts through assign ---------------------------------------------------------------------


def _reserved_plant(scope: tuple[str, ...] | None, *, other_release: bool = False) -> tuple[Plant, Id[Unit]]:
    plant = Plant()
    unit = plant.unit("u1")
    release = plant.release("other", 1) if other_release else plant.release()
    key = ("reserved", "r1")
    plant.add(
        ReservedDesignationFacet(
            id=make_id(ReservedDesignationFacet, key), key=key, subject=release, scope=scope, code="R", level=level_of(Aspect.PRODUCT, "R1")
        )
    )
    plant.item("r", part=plant.part("R"), unit=unit)
    return plant, unit


def test_a_reserved_text_of_the_units_release_is_taken_and_returned() -> None:
    """Catches `_reserved_texts` matching no facet, or `assign` not returning it per group."""
    plant, unit = _reserved_plant(None)
    assigned, reserved = assign(plant.model())
    assert reserved == {(unit, None): frozenset({"R1"})}
    (facet,) = facets_of(assigned, AssignedDesignationFacet).values()
    assert facet.level.text == "R2"


def test_a_reserved_text_of_another_release_is_not_taken() -> None:
    """Catches `_reserved_texts` comparing `facet.subject == release_id` loosely (`!=` or dropped)."""
    plant, unit = _reserved_plant(None, other_release=True)
    _, reserved = assign(plant.model())
    assert reserved == {(unit, None): frozenset()}


def test_a_reserved_text_of_another_scope_is_not_taken() -> None:
    """Catches `_reserved_texts` dropping the `facet.scope == group_scope` test."""
    plant, unit = _reserved_plant(("elsewhere",))
    _, reserved = assign(plant.model())
    assert reserved == {(unit, None): frozenset()}


def test_a_group_under_a_board_reserves_by_the_boards_relative_key() -> None:
    """Catches `_reserved_texts` using the scope id or `None` instead of `unit_relative_key(scope)`."""
    plant = Plant()
    unit = plant.unit("u1")
    board = plant.item("board", designation="A1", part=plant.board_part(), unit=unit)
    plant.item("r", part=plant.part("R"), unit=unit, parent=board)
    release = plant.release()
    model = plant.model()
    key = ("reserved", "r1")
    plant.add(
        ReservedDesignationFacet(
            id=make_id(ReservedDesignationFacet, key),
            key=key,
            subject=release,
            scope=unit_relative_key(model, board),
            code="R",
            level=level_of(Aspect.PRODUCT, "R7"),
        )
    )
    _, reserved = assign(plant.model())
    assert reserved[(unit, board)] == frozenset({"R7"})
    assert reserved[(unit, None)] == frozenset()


def test_a_group_with_no_unit_reserves_nothing() -> None:
    """Catches `_reserved_texts` reading a release for `unit=None`: an empty frozenset, whatever the facets."""
    plant, _ = _reserved_plant(None)
    plant.item("top", part=plant.part("R"))
    _, reserved = assign(plant.model())
    value = reserved[(None, None)]
    assert value == frozenset()
    assert isinstance(value, frozenset)


# --- assigned_facets, _taken_texts, _assigned_facet -----------------------------------------------------


def _siblings(model: Model) -> list[Item]:
    return list(items(model).values())


def test_an_assigned_facet_carries_its_key_subject_and_text() -> None:
    """Catches `_assigned_facet` with a changed key suffix, subject, id or text."""
    plant = Plant()
    part = plant.part("K")
    item = plant.item("a", part=part)
    model = plant.model()
    (facet,) = assigned_facets(model, _siblings(model), frozenset())
    key = (*items(model)[item].key, "assigned_designation")
    assert facet == AssignedDesignationFacet(id=make_id(AssignedDesignationFacet, key), key=key, subject=item, level=level_of(Aspect.PRODUCT, "K1"))


def test_the_first_free_number_skips_own_texts_and_reserved_ones() -> None:
    """Catches `_taken_texts` forgetting the siblings' own texts or `reserved`."""
    plant = Plant()
    part = plant.part("K")
    plant.item("a", designation="K1", part=part)
    plant.item("b", part=part)
    plant.item("c", part=part)
    model = plant.model()
    texts = sorted(f.level.text for f in assigned_facets(model, _siblings(model), frozenset({"K3"})))
    assert texts == ["K2", "K4"]


def test_assigned_facets_of_no_siblings_is_empty() -> None:
    """Catches `_taken_texts` testing `siblings or ...`: an empty group must not read `siblings[0]`."""
    model = Plant().model()
    assert assigned_facets(model, [], frozenset()) == []


def test_a_top_level_item_counts_the_instance_tags_of_its_unit_as_taken() -> None:
    """Catches `_taken_texts` dropping the `instance_tags_in` union or replacing `taken` by it."""
    plant = Plant()
    part = plant.part("U")
    host = plant.unit("host")
    plant.unit("inst", parent=host, tag="U1")
    plant.item("own", designation="U2", unit=host)
    plant.item("a", part=part, unit=host)
    model = plant.model()
    (facet,) = assigned_facets(model, _siblings(model), frozenset())
    assert facet.level.text == "U3"


def test_an_item_inside_a_board_ignores_the_instance_tags_of_the_unit() -> None:
    """Catches `_taken_texts` testing `designating_ancestors` the wrong way round."""
    plant = Plant()
    host = plant.unit("host")
    plant.unit("inst", parent=host, tag="K1")
    board = plant.item("board", designation="A1", part=plant.board_part(), unit=host)
    inside = plant.item("k", part=plant.part("K"), unit=host, parent=board)
    model = plant.model()
    (facet,) = assigned_facets(model, [items(model)[inside]], frozenset())
    assert facet.level.text == "K1"


def test_an_item_with_a_tag_no_part_or_an_accessory_is_not_numbered() -> None:
    """Catches `assigned_facets` numbering an item that has an own text, or one with no class code."""
    plant = Plant()
    part = plant.part("K")
    plant.item("tagged", designation="K5", part=part)
    plant.item("partless")
    plant.item("numbered", part=part)
    model = plant.model()
    assert [f.level.text for f in assigned_facets(model, _siblings(model), frozenset())] == ["K1"]


def test_instance_tags_in_lists_the_tags_directly_inside_a_parent_only() -> None:
    """Catches `instance_tags_in` mixing parents, keeping untagged units, or ignoring the `None` parent."""
    plant = Plant()
    top = plant.unit("top", tag="T1")
    plant.unit("bare")
    plant.unit("inner", parent=top, tag="N1")
    model = plant.model()
    assert instance_tags_in(model, None) == {"T1"}
    assert instance_tags_in(model, top) == {"N1"}


# --- unit_tag_duplicates ---------------------------------------------------------------------------------


def test_two_instances_under_one_parent_with_one_tag_are_two_findings() -> None:
    """Catches `unit_tag_duplicates` changing the code argument, subjects, message or count."""
    plant = Plant()
    a = plant.unit("a", tag="U1")
    b = plant.unit("b", tag="U1")
    plant.unit("c", tag="U2")
    plant.unit("d")
    model = plant.model()
    found = unit_tag_duplicates(model, "DESIGNATION_DUPLICATE")
    assert sorted(f.subjects for f in found) == sorted([(a,), (b,)])
    expected = {f"unit instance {ref(units_table(model)[u])} has the tag 'U1', which another instance under the same parent has too" for u in (a, b)}
    assert {f.message for f in found} == expected
    assert {f.code for f in found} == {"DESIGNATION_DUPLICATE"}


def test_one_tag_under_two_parents_is_no_unit_tag_duplicate() -> None:
    """Catches `unit_tag_duplicates` grouping by tag alone, without `unit.parent`."""
    plant = Plant()
    one, two = plant.unit("p1", tag="P1"), plant.unit("p2", tag="P2")
    plant.unit("a", parent=one, tag="U1")
    plant.unit("b", parent=two, tag="U1")
    assert unit_tag_duplicates(plant.model(), "DESIGNATION_DUPLICATE") == []
    assert _of(_findings(plant), _DUP) == []


def test_the_unit_tag_duplicates_join_the_numbering_findings() -> None:
    """Catches `numbering_findings` leaving `unit_tag_duplicates` out."""
    plant = Plant()
    plant.unit("a", tag="U1")
    plant.unit("b", tag="U1")
    assert [f.code for f in _findings(plant)] == [_DUP, _DUP]


# --- _with_facets ----------------------------------------------------------------------------------------


def test_each_assigned_facet_takes_the_origin_of_its_item() -> None:
    """Catches `_with_facets` giving every facet the first one's origin, or dropping the new origins."""
    plant = Plant()
    part = plant.part("K")
    plant.item("a", part=part)
    plant.item("b", part=part)
    draft = Draft()
    for line, record in enumerate(plant.insertion_order(), start=1):
        draft.add(record, origin=Origin(file="own.py", line=line, note="n"))
    model = freeze(draft)
    assigned, _ = assign(model)
    facets = list(facets_of(assigned, AssignedDesignationFacet).values())
    assert len(facets) == 2
    for facet in facets:
        assert assigned.origins[facet.id] == model.origins[facet.subject]
    assert len({assigned.origins[f.id] for f in facets}) == 2
    assert assigned.origins[next(iter(items(model)))] == model.origins[next(iter(items(model)))]


def test_a_model_with_nothing_to_number_comes_back_itself() -> None:
    """Catches `_with_facets` evolving an unchanged model."""
    plant = Plant()
    plant.item("a", designation="K1")
    model = plant.model()
    assigned, _ = assign(model)
    assert assigned is model


# --- _reference_duplicates, _renders_a_segment, _terminal_prints ------------------------------------------


def test_two_items_with_one_function_placement_and_one_tag_share_a_reference() -> None:
    """Catches `_reference_duplicates` changing its code, subjects, message or the `len(group) > 1` test."""
    plant = Plant()
    node = _node(plant, "g1", Aspect.FUNCTION, "G1")
    a = plant.item("a", designation="K1")
    b = plant.item("b", designation="K1")
    c = plant.item("c", designation="K2")
    for item in (a, b, c):
        plant.place(item, node)
    (found,) = _of(_findings(plant), _REF)
    assert sorted(found.subjects) == sorted([a, b])
    assert found.message == "reference designation '=G1-K1' is shared by 2 items"


def test_an_item_with_no_placement_or_only_a_product_placement_renders_no_segment() -> None:
    """Catches `_renders_a_segment` always true: no `=` or `+` segment means no comparison."""
    plant = Plant()
    node = _node(plant, "p1", Aspect.PRODUCT, "P1")
    a = plant.item("a", designation="K1")
    plant.item("b", designation="K1")
    plant.place(a, node)
    assert _of(_findings(plant), _REF) == []


def test_an_item_with_no_own_text_is_left_out_of_the_reference_check() -> None:
    """Catches `_reference_duplicates` comparing an item with no own designation."""
    plant = Plant()
    node = _node(plant, "g1", Aspect.FUNCTION, "G1")
    for key in ("a", "b"):
        plant.place(plant.item(key), node)
    assert _of(_findings(plant), _REF) == []


def test_two_strips_with_one_tag_make_one_finding_for_the_strips_and_one_for_the_terminals() -> None:
    """Catches `_reference_duplicates` dropping terminals, or `_terminal_prints` answering the wrong item."""
    plant = Plant()
    node = _node(plant, "g1", Aspect.FUNCTION, "G1")
    strips = [plant.item(key, designation="X1") for key in ("s1", "s2")]
    terms = [_terminal(plant, f"t{n}", strip, 1) for n, strip in enumerate(strips)]
    for strip in strips:
        plant.place(strip, node)
    found = _of(_findings(plant), _REF)
    by_text = {f.message: sorted(f.subjects) for f in found}
    assert by_text == {
        "reference designation '=G1-X1' is shared by 2 items": sorted(strips),
        "reference designation '=G1-X1:1' is shared by 2 items": sorted(terms),
    }


def test_a_terminal_of_a_strip_that_cannot_print_is_left_out() -> None:
    """Catches `_terminal_prints` always true: a part-less, untagged strip must not raise or compare."""
    plant = Plant()
    node = _node(plant, "g1", Aspect.FUNCTION, "G1")
    strips = [plant.item(key) for key in ("s1", "s2")]
    for n, strip in enumerate(strips):
        _terminal(plant, f"t{n}", strip, 1)
        plant.place(strip, node)
    assert _of(_findings(plant), _REF) == []


def test_a_terminal_with_no_strip_asks_itself() -> None:
    """Catches `_terminal_prints` taking `terminal.parent` for a parentless terminal."""
    plant = Plant()
    node = _node(plant, "g1", Aspect.FUNCTION, "G1")
    a = plant.item("a", designation="X1")
    b = plant.item("b", designation="X1")
    for key, item in (("ta", a), ("tb", b)):
        plant.add(TerminalFacet(id=make_id(TerminalFacet, (key, "t")), key=(key, "t"), subject=item, group="", index=1))
        plant.place(item, node)
    (found,) = _of(_findings(plant), _REF)
    assert sorted(found.subjects) == sorted([a, b])
    assert found.message == "reference designation '=G1-1' is shared by 2 items"


def test_an_item_under_an_undesignated_board_is_left_out_not_raised_on() -> None:
    """Catches `_reference_duplicates` dropping `can_print_designation` (it would raise on a nameless board)."""
    plant = Plant()
    node = _node(plant, "g1", Aspect.FUNCTION, "G1")
    board = plant.item("board", part=plant.board_part())
    for key in ("a", "b"):
        plant.place(plant.item(key, designation="K1", parent=board), node)
    model = plant.model()
    assert _of(numbering_findings(model, assign(model)[1]), _REF) == []


# --- _product_duplicates, _renders_a_location, _connector_prints ------------------------------------------


def test_two_items_at_one_location_with_one_tag_share_a_product_designation() -> None:
    """Catches `_product_duplicates` changing code, subjects, message or the `by_text` branch."""
    plant = Plant()
    place = plant.location("c1", "C1")
    a = plant.item("a", designation="K1")
    b = plant.item("b", designation="K1")
    for item in (a, b):
        plant.place(item, place)
    (found,) = _of(_findings(plant), _PRODUCT)
    assert sorted(found.subjects) == sorted([a, b])
    assert found.message == "product designation '+C1-K1' is shared by 2 items"


def test_a_located_pair_in_two_units_is_still_a_duplicate_model_wide() -> None:
    """Catches `_renders_a_location` false for a placed item: it must compare model-wide, not by unit."""
    plant = Plant()
    place = plant.location("c1", "C1")
    one, two = plant.unit("u1"), plant.unit("u2")
    for key, unit in (("a", one), ("b", two)):
        plant.place(plant.item(key, designation="K1", unit=unit), place)
    (found,) = _of(_findings(plant), _PRODUCT)
    assert found.message == "product designation '+C1-K1' is shared by 2 items"


def test_two_locations_make_no_product_duplicate() -> None:
    """Catches `_product_duplicates` ignoring the location segment."""
    plant = Plant()
    one, two = plant.location("c1", "C1"), plant.location("c2", "C2")
    plant.place(plant.item("a", designation="K1"), one)
    plant.place(plant.item("b", designation="K1"), two)
    assert _of(_findings(plant), _PRODUCT) == []


def test_unplaced_items_collide_within_a_unit_only() -> None:
    """Catches `_product_duplicates` keying `by_unit_text` without `item.unit`, or the located test inverted."""
    plant = Plant()
    one, two = plant.unit("u1"), plant.unit("u2")
    a = plant.item("a", designation="K1", unit=one)
    b = plant.item("b", designation="K1", unit=one)
    plant.item("c", designation="K1", unit=two)
    (found,) = _of(_findings(plant), _PRODUCT)
    assert sorted(found.subjects) == sorted([a, b])
    assert found.message == "product designation '-K1' is shared by 2 items"


def test_a_function_placement_does_not_make_an_item_located() -> None:
    """Catches `_renders_a_location` dropping its `Aspect.LOCATION` test: a function placement is no gate."""
    plant = Plant()
    node = _node(plant, "g1", Aspect.FUNCTION, "G1")
    one, two = plant.unit("u1"), plant.unit("u2")
    for key, unit in (("a", one), ("b", two)):
        plant.place(plant.item(key, designation="K1", unit=unit), node)
    assert _of(_findings(plant), _PRODUCT) == []


def test_a_terminal_and_an_untagged_item_are_left_out_of_the_product_check() -> None:
    """Catches `_product_duplicates` comparing terminals, or items with no own text."""
    plant = Plant()
    strips = [plant.item(key, designation=tag) for key, tag in (("s1", "X1"), ("s2", "X2"))]
    for n, strip in enumerate(strips):
        _terminal(plant, f"t{n}", strip, 1)
    plant.item("u1")
    plant.item("u2")
    assert _of(_findings(plant), _PRODUCT) == []


def test_an_item_under_an_undesignated_board_is_left_out_of_the_product_check() -> None:
    """Catches `_product_duplicates` dropping `can_print_designation`."""
    plant = Plant()
    board = plant.item("board", part=plant.board_part())
    for key in ("a", "b"):
        plant.item(key, designation="K1", parent=board)
    model = plant.model()
    assert _of(numbering_findings(model, assign(model)[1]), _PRODUCT) == []


def _connector_pair(plant: Plant, labelled: tuple[str, ...], *, board: bool = False) -> Id[Item]:
    """A device `U1` (a board when `board`) with one connector function per name in `labelled`."""
    device = plant.item("dev", designation="U1", part=plant.board_part() if board else None)
    for name in labelled:
        make_connector(plant, ("dev", name), ("1",))
    return device


def test_a_connector_label_prints_behind_the_device_and_can_collide_with_an_item() -> None:
    """Catches `_connector_prints` returning nothing, dropping the product prefix, or the `if segment` filter."""
    plant = Plant()
    device = _connector_pair(plant, ("X1", "X2"), board=True)
    other = plant.item("other", designation="X1", parent=device)
    (found,) = _of(_findings(plant), _PRODUCT)
    assert sorted(found.subjects) == sorted([device, other])
    assert found.message == "product designation '-U1-X1' is shared by 2 items"


def test_a_lone_connector_prints_no_segment() -> None:
    """Catches `_connector_prints` keeping an empty segment: a single connector adds nothing to the text."""
    plant = Plant()
    device = _connector_pair(plant, ("X1",), board=True)
    plant.item("other", designation="U1X1", parent=device)
    assert _of(_findings(plant), _PRODUCT) == []


# --- _harness_end_ambiguities -----------------------------------------------------------------------------


def _two_ends(tag_a: str, tag_b: str) -> tuple[Plant, Id[Item], Id[Item], Id[Item]]:
    plant = Plant()
    a = plant.item("a", designation=tag_a)
    b = plant.item("b", designation=tag_b)
    pa, pb = plant.pin("a", "f", "p"), plant.pin("b", "f", "p")
    del a, b
    return plant, make_id(Item, ("a",)), make_id(Item, ("b",)), _cable(plant, "w", "W1", pa, pb)


def test_a_cable_with_two_ends_that_print_alike_is_ambiguous() -> None:
    """Catches `_harness_end_ambiguities` changing code, subjects (sorted cable and ends), message or `len(ends) > 1`."""
    plant, a, b, cable = _two_ends("A1", "A1")
    (found,) = _of(_findings(plant), _END)
    assert found.subjects == tuple(sorted((cable, a, b)))
    assert found.message == "two ends of -W1 print '-A1'; place the unit instances at locations or tag the strips apart"


def test_a_cable_with_two_distinct_ends_is_not_ambiguous() -> None:
    """Catches `_harness_end_ambiguities` flagging every cable."""
    plant, _, _, _ = _two_ends("A1", "A2")
    assert _of(_findings(plant), _END) == []


def test_the_same_ambiguity_read_twice_is_reported_once() -> None:
    """Catches `_harness_end_ambiguities` dropping its `reported` set: the unit reading repeats the absolute one."""
    plant = Plant()
    unit = plant.unit("u1")
    for key in ("a", "b"):
        plant.item(key, designation="A1", unit=unit)
    pa, pb = plant.pin("a", "f", "p"), plant.pin("b", "f", "p")
    plant.records[:] = [dataclasses.replace(r, unit=unit) if isinstance(r, Item) else r for r in plant.records]
    _cable(plant, "w", "W1", pa, pb)
    plant.records[:] = [dataclasses.replace(r, unit=unit) if isinstance(r, Item) else r for r in plant.records]
    found = _of(_findings(plant), _END)
    assert len(found) == 1
    assert found[0].message.startswith("two ends of ")


# --- _port_duplicates, _counted_under_header -------------------------------------------------------------


def test_two_ports_of_one_item_that_print_one_text_are_one_finding() -> None:
    """Catches `_port_duplicates` changing code, subjects, message, function list or the `len(group) > 1` test."""
    plant = Plant()
    item = plant.item("k", designation="K1")
    f1, f2 = plant.function(item, "f1"), plant.function(item, "f2")
    p1 = plant.port(f1, "a")
    p2 = plant.port(f2, "a")
    plant.port(f2, "c")
    model = plant.model()
    (found,) = _of(_findings(plant), _PORT)
    assert sorted(found.subjects) == sorted([p1, p2])
    assert found.message == (
        f"item {ref(items(model)[item])} prints '-K1:a' for the ports of functions f1, f2; the same text names "
        "two pins in every list and drawing, so the part's pin markings must tell them apart"
    )


def test_two_ports_of_one_function_name_it_once() -> None:
    """Catches `_port_duplicates` listing a function per port instead of per name."""
    plant = Plant()
    item = plant.item("k", designation="K1")
    f1 = plant.function(item, "f1")
    plant.port(f1, "z", marking="")
    plant.port(f1, "a", marking="z")
    (found,) = _of(_findings(plant), _PORT)
    assert "for the ports of functions f1;" in found.message


def test_the_same_text_on_two_items_is_no_port_duplicate() -> None:
    """Catches `_port_duplicates` grouping across items."""
    plant = Plant()
    for key in ("k1", "k2"):
        item = plant.item(key, designation=key.upper().replace("-", ""))
        plant.port(plant.function(item, "f"), "a")
    assert _of(_findings(plant), _PORT) == []


def test_a_terminal_item_is_left_out_of_the_port_check() -> None:
    """Catches `_port_duplicates` reading a terminal's two ports (one point) as a duplicate."""
    plant = Plant()
    strip = plant.item("x1", designation="X1")
    term = _terminal(plant, "t1", strip, 1)
    function = plant.function(term, "f")
    plant.port(function, "a")
    plant.port(function, "b")
    assert _of(_findings(plant), _PORT) == []


def test_an_item_that_cannot_print_is_left_out_of_the_port_check() -> None:
    """Catches `_port_duplicates` dropping `can_print_designation`."""
    plant = Plant()
    board = plant.item("board", part=plant.board_part())
    item = plant.item("k", designation="K1", parent=board)
    function = plant.function(item, "f")
    plant.port(function, "z", marking="")
    plant.port(function, "a", marking="z")
    model = plant.model()
    assert _of(numbering_findings(model, assign(model)[1]), _PORT) == []


def _header_item(plant: Plant, *, named: bool) -> tuple[Id[Item], Id[Terminal], Id[Terminal]]:
    """A device `U1` with a header function `J` (pin `1`) and a function `G` whose port `p` names pin `1` of it when `named`."""
    item = plant.item("dev", designation="U1")
    _header, ports = make_connector(plant, ("dev", "J"), ("1",))
    template = make_id(FunctionTemplate, ("dev", "G", "template"))
    plant.add(FunctionTemplate(id=template, key=("dev", "G", "template"), part=make_id(Part, ("cp-dev-J",)), name="G", kind=FunctionKind.GENERIC))
    pin_template = TerminalTemplate(
        id=make_id(TerminalTemplate, ("dev", "G", "p")),
        key=("dev", "G", "p"),
        function=template,
        name="p",
        boundary=TerminalBoundary.GENERIC,
        connector=make_id(FunctionTemplate, ("dev", "J", "template")) if named else None,
        connector_pin="1" if named else None,
    )
    plant.add(pin_template)
    function = plant.function(item, "G", template=template)
    return item, ports["1"], plant.port(function, "1", template=pin_template.id)


def test_a_port_that_names_a_header_pin_is_counted_under_the_header() -> None:
    """Catches `_counted_under_header` always false: the named pin and its header port are one pin, not a duplicate."""
    plant = Plant()
    _header_item(plant, named=True)
    assert _of(_findings(plant), _PORT) == []


def test_a_port_that_names_no_header_pin_is_a_port_duplicate() -> None:
    """Catches `_counted_under_header` always true: a plain port printing the header's text is a duplicate."""
    plant = Plant()
    item, header_port, other = _header_item(plant, named=False)
    model = plant.model()
    (found,) = _of(numbering_findings(model, assign(model)[1]), _PORT)
    assert sorted(found.subjects) == sorted([header_port, other])
    assert found.message.startswith(f"item {ref(items(model)[item])} prints ")
