"""Pins on numbering item/unit positions, seed rows and revision findings that mutation found without a test in this folder.

Two demo units are built once: a cabinet of items and instances, and a BOM cabinet of instances. Sources are written by hand.
"""

from pathlib import Path

import fransys as fr
import pytest
from _model_build_cover import unit_document
from fransys_author.design import Design

from fransys_model.derive import (
    PinPosition,
    moved_findings,
    pin_positions,
    revision_findings,
    seed_pins,
)
from fransys_model.derive import numbering_pins as np_
from fransys_model.derive.bom import _instance_designations
from fransys_model.derive.numbering_revision import NEW_IN_REVISION, new_in_revision_findings
from fransys_model.derive.numbering_seed import instances
from fransys_model.derive.rows_baseline import NumberingItem, NumberingPins, NumberingRetired
from fransys_model.derive.rows_numbering import AssignedSeed, UnitTagSeed
from fransys_model.vocab.tables import items

_DATE = "2026-10-16"


def _unit(scope, name, revision=1, **kw):
    u = scope.unit(name, revision=revision, interface="1", **kw)
    u.revision(revision, date=_DATE, text="r", created="OJB")
    return u


class _Cabinet:
    """The built cabinet: a board with a relay on it, loose relays, a strip, and two instances."""

    def __init__(self):
        parts = fr.parts("demo_parts")
        d = Design(parts)
        cab = _unit(d.scope("cab"), "cabinet")
        board = cab.item("DEMO-PCB-IO", name="bd")
        cab.item("DEMO-RLY-2CO-24", name="k", parent=board)
        cab.item("DEMO-RLY-2CO-24", name="rl")
        cab.item("DEMO-RLY-2CO-24", name="z", designation="Z7")
        strip = cab.strip("X1")
        strip.terminal("DEMO-TB-2.5")
        cab.item(None, name="loose", parent=strip)
        tagged = _unit(cab.scope("a"), "ua", tag="T9")
        tagged.item("DEMO-PCB-IO", name="p")
        plain = _unit(cab.scope("s"), "us")
        plain.item("DEMO-PCB-IO", name="p")
        inner = _unit(plain.scope("g"), "ug")
        inner.item("DEMO-PCB-IO", name="p")
        self.model = fr.build(parts, d.draft(), unit_document(cab)).model
        self.unit = cab.unit_id
        self.tagged = tagged.unit_id
        self.plain = plain.unit_id
        self.inner = inner.unit_id
        self.by_key = {item.key[1:]: item for item in items(self.model).values()}

    def item(self, name):
        return self.by_key[(name,)].id


@pytest.fixture(scope="module")
def cab():
    return _Cabinet()


def _pin(key, text="K1", scope=None, code="K", *, authored=False):
    return NumberingItem(key=key, scope=scope, code=code, text=text, authored=authored)


def _src(*rows, retired=()):
    return NumberingPins(items=tuple(rows), retired=tuple(retired))


# --- numbering_pins: item_position, unit_position, pins -------------------------------------------


def test_item_position_of_a_root_item_has_no_scope_and_its_class_code(cab):
    """Catches `scope` set when no ancestor designates, or `code` swapped for the key."""
    assert np_.item_position(cab.model, cab.item("rl")) == (("rl",), None, "K")


def test_item_position_scope_is_the_designating_ancestor_key(cab):
    """Catches `ancestors[-1]` becoming `[0]`/`[1]`, or the scope read as the item's own key."""
    assert np_.item_position(cab.model, cab.item("k")) == (("k",), ("bd",), "K")
    assert np_.item_position(cab.model, cab.item("bd")) == (("bd",), None, "U")


def test_item_position_of_a_partless_item_has_no_code(cab):
    """Catches a `code` default other than `None` for an item with no part."""
    assert np_.item_position(cab.model, cab.item("loose")) == (("loose",), None, None)


def test_item_position_key_is_unit_relative_inside_a_nested_unit(cab):
    """Catches `key` returned as the full authoring key rather than the unit-relative one."""
    inner = next(i for i in items(cab.model).values() if i.unit == cab.inner)
    assert inner.key == ("cab", "s", "g", "p")
    assert np_.item_position(cab.model, inner.id) == (("p",), None, "U")


def test_unit_position_strips_the_parent_prefix_and_ends_in_unit(cab):
    """Catches the parent-prefix slice `[len(parent.key) - 1 :]` shifting by one either way."""
    assert np_.unit_position(cab.model, cab.tagged) == (("a", "unit"), None, None)
    assert np_.unit_position(cab.model, cab.plain) == (("s", "unit"), None, None)
    assert np_.unit_position(cab.model, cab.inner) == (("g", "unit"), None, None)


def test_unit_position_of_a_top_unit_keeps_its_whole_key(cab):
    """Catches the `parent is None` branch slicing or returning `None` for a top-level unit."""
    assert np_.unit_position(cab.model, cab.unit) == (("cab", "unit"), None, None)


def test_pins_rows_are_the_printing_items_and_tagged_instances_sorted_by_key(cab):
    """Catches a changed filter, sort key, `authored` flag, scope, code or text in `pins`."""
    got = np_.pins(cab.model, cab.unit)
    assert got.retired == ()
    assert got.items == (
        NumberingItem(key=("X1",), scope=None, code="X", text="X1", authored=True),
        NumberingItem(key=("a", "unit"), scope=None, code=None, text="T9", authored=True),
        NumberingItem(key=("bd",), scope=None, code="U", text="U1", authored=False),
        NumberingItem(key=("k",), scope=("bd",), code="K", text="K1", authored=False),
        NumberingItem(key=("rl",), scope=None, code="K", text="K1", authored=False),
        NumberingItem(key=("z",), scope=None, code="K", text="Z7", authored=True),
    )


def test_pins_leave_out_partless_items_terminals_and_other_units_items(cab):
    """Catches `item.unit != unit`, the terminal skip or the `None`-text skip being dropped."""
    keys = {row.key for row in np_.pins(cab.model, cab.unit).items}
    assert ("loose",) not in keys
    assert ("p",) not in keys
    assert not any(key[0] == "X1" and len(key) > 1 for key in keys)


def test_pins_of_a_nested_unit_hold_its_own_items_and_its_own_instances(cab):
    """Catches `_unit_rows` taking a grandchild or a sibling instead of `child.parent == unit`."""
    assert np_.pins(cab.model, cab.plain).items == (NumberingItem(key=("p",), scope=None, code="U", text="U1", authored=False),)
    assert np_.pins(cab.model, cab.tagged).items == (NumberingItem(key=("p",), scope=None, code="U", text="U1", authored=False),)
    assert np_.pins(cab.model, cab.inner).items == (NumberingItem(key=("p",), scope=None, code="U", text="U1", authored=False),)


def test_pins_hold_only_tagged_instances_as_unit_rows(cab):
    """Catches `_unit_rows` keeping an untagged instance or marking a written tag unauthored."""
    unit_rows = [row for row in np_.pins(cab.model, cab.unit).items if row.key[-1] == "unit"]
    assert unit_rows == [NumberingItem(key=("a", "unit"), scope=None, code=None, text="T9", authored=True)]


# --- numbering_seed: instances, pin_positions -----------------------------------------------------


def test_instances_are_the_direct_child_units_by_relative_key(cab):
    """Catches `instances` returning grandchildren or keying by the full unit key."""
    assert instances(cab.model, cab.unit) == {("a", "unit"): cab.tagged, ("s", "unit"): cab.plain}
    assert instances(cab.model, cab.plain) == {("g", "unit"): cab.inner}
    assert instances(cab.model, cab.inner) == {}


def test_pin_positions_list_items_and_instances_sorted_without_terminals(cab):
    """Catches `_item_rows`/`pin_positions` dropping the sort, the instances, or the terminal skip."""
    assert pin_positions(cab.model, cab.unit) == (
        PinPosition(key=("X1",), scope=None, code="X"),
        PinPosition(key=("a", "unit"), scope=None, code=None),
        PinPosition(key=("bd",), scope=None, code="U"),
        PinPosition(key=("k",), scope=("bd",), code="K"),
        PinPosition(key=("loose",), scope=None, code=None),
        PinPosition(key=("rl",), scope=None, code="K"),
        PinPosition(key=("s", "unit"), scope=None, code=None),
        PinPosition(key=("z",), scope=None, code="K"),
    )


def test_pin_positions_of_a_nested_unit_only_cover_its_own_things(cab):
    """Catches `item.unit != unit` in `_item_rows` letting another unit's item through."""
    assert pin_positions(cab.model, cab.plain) == (
        PinPosition(key=("g", "unit"), scope=None, code=None),
        PinPosition(key=("p",), scope=None, code="U"),
    )


# --- numbering_seed: seed_pins --------------------------------------------------------------------


def test_an_unauthored_pin_seeds_an_untagged_item_with_its_text_and_full_key(cab):
    """Catches `_assigned` swapping `item.id`/`item.key`/`pin.text`, or seeding the wrong item."""
    rows = seed_pins(cab.model, cab.unit, _src(_pin(("rl",), "K7"), _pin(("k",), "K4", scope=("bd",))))
    assert rows.assigned == (
        AssignedSeed(item=cab.item("rl"), key=("cab", "rl"), text="K7"),
        AssignedSeed(item=cab.item("k"), key=("cab", "k"), text="K4"),
    )
    assert rows.tags == ()
    assert rows.reserved == ()


def test_a_partless_item_is_seeded_when_the_pin_code_is_none(cab):
    """Catches `_item_rows` skipping a part-less item, or `same_place` comparing code wrongly."""
    rows = seed_pins(cab.model, cab.unit, _src(_pin(("loose",), "Q1", code=None)))
    assert rows.assigned == (AssignedSeed(item=cab.item("loose"), key=("cab", "loose"), text="Q1"),)


def test_an_authored_pin_does_not_seed(cab):
    """Catches `not pin.authored` in `_pin_applies` being dropped."""
    rows = seed_pins(cab.model, cab.unit, _src(_pin(("rl",), "K7", authored=True)))
    assert rows.assigned == ()
    assert rows.reserved == ()


def test_a_written_tag_on_the_thing_stops_the_pin_but_does_not_reserve_it(cab):
    """Catches `not tagged` in `_pin_applies` being dropped, or `tagged` read from the wrong record."""
    source = _src(_pin(("z",), "K3"), _pin(("a", "unit"), "T3", code=None))
    rows = seed_pins(cab.model, cab.unit, source)
    assert rows.assigned == ()
    assert rows.tags == ()
    assert rows.reserved == ()


def test_an_untagged_instance_is_seeded_with_the_pin_text_and_its_key(cab):
    """Catches `_tags` swapping `instance`/`key`/`text`, or using `units_table` of the wrong id."""
    rows = seed_pins(cab.model, cab.unit, _src(_pin(("s", "unit"), "T2", code=None)))
    assert rows.tags == (UnitTagSeed(instance=cab.plain, key=("cab", "s", "unit"), text="T2"),)
    assert rows.assigned == ()
    assert rows.reserved == ()


def test_an_item_key_never_seeds_an_instance_and_an_instance_key_never_seeds_an_item(cab):
    """Catches `_assigned` and `_tags` looking pins up in each other's table."""
    rows = seed_pins(cab.model, cab.unit, _src(_pin(("rl",), "K7"), _pin(("s", "unit"), "T2", code=None)))
    assert [seed.text for seed in rows.assigned] == ["K7"]
    assert [seed.text for seed in rows.tags] == ["T2"]


def test_a_moved_thing_is_not_seeded_and_its_text_is_reserved(cab):
    """Catches scope/code changes still seeding, or a moved pin not reaching `reserved`."""
    source = _src(
        _pin(("rl",), "K5", code="Q"),
        _pin(("k",), "K6", scope=None),
        _pin(("s", "unit"), "T4", scope=("x",), code=None),
    )
    rows = seed_pins(cab.model, cab.unit, source)
    assert rows.assigned == ()
    assert rows.tags == ()
    assert rows.reserved == (
        NumberingRetired(scope=("x",), code=None, text="T4"),
        NumberingRetired(scope=None, code="K", text="K6"),
        NumberingRetired(scope=None, code="Q", text="K5"),
    )


def test_a_gone_thing_is_reserved_and_the_source_retired_texts_are_kept(cab):
    """Catches `reserved` ignoring `source.retired` or a pin with no thing at its key."""
    old = NumberingRetired(scope=None, code="K", text="K0")
    rows = seed_pins(cab.model, cab.unit, _src(_pin(("gone",), "K9"), _pin(("rl",), "K7"), retired=(old,)))
    assert [seed.text for seed in rows.assigned] == ["K7"]
    assert rows.reserved == (old, NumberingRetired(scope=None, code="K", text="K9"))


# --- numbering_revision ---------------------------------------------------------------------------


def _ref(thing):
    return f"⟨{thing.kind}:{thing.value}⟩"


def test_moved_findings_name_the_item_the_pin_path_and_both_texts(cab):
    """Catches the DESIGNATION_MOVED message, path wording, subject tuple or `where` join changing."""
    found = moved_findings(cab.model, cab.unit, _src(_pin(("rl",), "K9")), Path("rel"))
    (one,) = found
    subject = cab.item("rl")
    assert one.code == "DESIGNATION_MOVED"
    assert one.subjects == (subject,)
    assert one.message == f"{_ref(subject)} was pinned to 'K9' in {Path('rel') / 'baseline' / 'numbering.json'}, and now prints 'K1'"


def test_moved_findings_cover_an_instance_and_come_sorted_by_key(cab):
    """Catches `_subjects` missing the instances, or the moves being unsorted."""
    source = _src(_pin(("rl",), "K9"), _pin(("a", "unit"), "T1", code=None, authored=True))
    found = moved_findings(cab.model, cab.unit, source, Path("r"))
    assert [f.subjects for f in found] == [(cab.tagged,), (cab.item("rl"),)]
    assert found[0].message == f"{_ref(cab.tagged)} was pinned to 'T1' in {Path('r') / 'baseline' / 'numbering.json'}, and now prints 'T9'"


def test_a_pin_in_place_with_the_same_text_gives_no_moved_finding(cab):
    """Catches `moved_findings` reporting an unchanged or a gone/moved-place pin."""
    source = _src(_pin(("rl",), "K1"), _pin(("k",), "K2", scope=None), _pin(("gone",), "K3"))
    assert moved_findings(cab.model, cab.unit, source, Path("r")) == []


def test_new_in_revision_names_each_floating_item_not_in_the_source(cab):
    """Catches the code, subject, message or `not row.authored` filter of the NEW finding."""
    found = new_in_revision_findings(cab.model, cab.unit, _src(_pin(("k",), "K1", scope=("bd",))), Path("r"))
    assert NEW_IN_REVISION == "DESIGNATION_NEW_IN_REVISION"
    assert [(f.code, f.subjects, f.message) for f in found] == [
        (NEW_IN_REVISION, (cab.item("bd"),), f"{_ref(cab.item('bd'))} is new in this revision and takes 'U1'"),
        (NEW_IN_REVISION, (cab.item("rl"),), f"{_ref(cab.item('rl'))} is new in this revision and takes 'K1'"),
    ]


def test_authored_and_matched_things_give_no_new_finding(cab):
    """Catches authored rows (`z`, the tagged instance, `X1`) or matched pins being reported as new."""
    source = _src(_pin(("bd",), "U1", code="U"), _pin(("k",), "K1", scope=("bd",)), _pin(("rl",), "K1"))
    assert new_in_revision_findings(cab.model, cab.unit, source, Path("r")) == []


def test_a_pin_whose_scope_or_code_differs_does_not_count_as_known(cab):
    """Catches `known` matching on the key alone."""
    source = _src(_pin(("bd",), "U1", code="Q"), _pin(("k",), "K1", scope=None), _pin(("rl",), "K1"))
    found = new_in_revision_findings(cab.model, cab.unit, source, Path("r"))
    assert [f.subjects for f in found] == [(cab.item("bd"),), (cab.item("k"),)]


def test_revision_findings_list_the_moved_ones_before_the_new_ones(cab):
    """Catches the concatenation order or a dropped half of `revision_findings`."""
    source = _src(_pin(("rl",), "K9"), _pin(("bd",), "U1", code="U"))
    found = revision_findings(cab.model, cab.unit, source, Path("r"))
    assert [f.code for f in found] == ["DESIGNATION_MOVED", NEW_IN_REVISION]
    assert [f.subjects for f in found] == [(cab.item("rl"),), (cab.item("k"),)]


# --- bom: _instance_designations ------------------------------------------------------------------


class _Bom:
    """A cabinet of five instances: tagged, one root, located roots, unlocated roots."""

    def __init__(self):
        parts = fr.parts("demo_parts")
        d = Design(parts)
        cab = _unit(d.scope("cab"), "cabinet")
        loc1 = cab.location("C1", "one")
        loc2 = cab.location("C2", "two")
        loc10 = cab.location("C10", "ten")
        self.tagged = _unit(cab.scope("a"), "ua", tag="T9")
        self.tagged.item("DEMO-PCB-IO", name="p")
        self.sole = _unit(cab.scope("s"), "us")
        self.sole.item("DEMO-PCB-IO", name="p")
        self.located = _unit(cab.scope("m"), "um")
        self.located.item("DEMO-PCB-IO", name="p1", at=loc10)
        self.located.item("DEMO-PCB-IO", name="p2", at=loc2)
        self.located.item("DEMO-PCB-IO", name="p3", at=loc1)
        self.located.item("DEMO-PCB-IO", name="p4")
        self.bare = _unit(cab.scope("n"), "un")
        self.bare.item("DEMO-PCB-IO", name="q1")
        self.bare.item("DEMO-PCB-IO", name="q2")
        self.model = fr.build(parts, d.draft(), unit_document(cab)).model


@pytest.fixture(scope="module")
def bom():
    return _Bom()


def test_a_tagged_instance_is_named_by_its_tag(bom):
    """Catches the tagged branch printing the root's designation, or the sign/join of `instance_name`."""
    assert _instance_designations(bom.model, bom.tagged.unit_id) == ["-T9"]


def test_an_instance_with_one_root_prints_that_roots_designation(bom):
    """Catches `len(roots) == 1` changed, or the sole root printed with a location."""
    assert _instance_designations(bom.model, bom.sole.unit_id) == ["-U1"]


def test_an_instance_of_located_roots_prints_its_locations_naturally_sorted(bom):
    """Catches the location branch: unsorted, lexically sorted, or an unlocated root added."""
    assert _instance_designations(bom.model, bom.located.unit_id) == ["+C1", "+C2", "+C10"]


def test_an_instance_of_unlocated_roots_prints_its_roots_in_bom_order(bom):
    """Catches the last branch: roots unsorted or not printed as designations."""
    assert _instance_designations(bom.model, bom.bare.unit_id) == ["-U1", "-U2"]
