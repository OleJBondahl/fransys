"""First half: `@unit` and `d.add` build a child design that carries its unit release."""

from decimal import Decimal
from typing import NamedTuple

import fransys as fr
import fransys_author
import pytest
from fransys_author import AuthorError
from fransys_author import surface as surface_module
from fransys_author._scope_unit import UnitScope
from fransys_author.surface import Design, Device, design, unit
from series_parts import pair_library

from fransys_model.vocab import Boundary, Mate, Revision, RowSpec, Unit, UnitRelease, UnusedBoundary, WiringRow, WiringTable
from fransys_model.vocab import Item as ModelItem

_OLD = {"revision": 1, "date": "2026-01-01", "text": "first", "created": "AA"}


class _Pair(NamedTuple):
    X1: Device
    X2: Device


class _One(NamedTuple):
    X1: Device


class _Nothing(NamedTuple):
    pass


@unit("demo-io-board", revision=2, interface_version=1, date="2026-02-02", text="second", by="XX")
def io_board(d: Design) -> _Pair:
    x1 = d.device("X1", "DEMO-CONN-2P", interface=True)
    x2 = d.device("X2", "DEMO-CONN-2P", interface=True)
    return _Pair(x1, x2)


def _records(d, cls):
    return [r for r in d.draft().records() if isinstance(r, cls)]


def test_the_child_carries_the_unit_release_and_its_items() -> None:
    d = design(pair_library())
    d.add(io_board, "A1")
    (release,) = _records(d, UnitRelease)
    (model_unit,) = _records(d, Unit)
    assert (release.name, release.revision, release.interface) == ("demo-io-board", 2, "1")
    assert model_unit.release == release.id
    assert {i.unit for i in _records(d, ModelItem)} == {model_unit.id}


def test_the_root_design_writes_its_whole_wiring_table_once_and_a_unit_none() -> None:
    """Fails if the design's wiring table is not one model record of every row, or a unit writes a second (R5676)."""
    d = design(pair_library(), wiring={WiringRow.OTHER: ("BK", "1")})
    d.add(io_board, "A1")
    (table,) = _records(d, WiringTable)
    assert table.rows.keys() == {row.value for row in WiringRow}
    assert table.rows["OTHER"] == RowSpec(colour="BK", cross_section_mm2=Decimal(1))


def test_a_name_gives_the_boundary_device() -> None:
    io = design(pair_library()).add(io_board, "A1")
    assert io.X1._label == "X1"
    assert io.X1 is not io.X2


def test_history_entries_are_written_before_the_own_entry() -> None:
    @unit(
        "demo-io-board",
        revision=2,
        interface_version=1,
        date="d2",
        text="t2",
        by="XX",
        history=[_OLD],
    )
    def board(_d: Design) -> _Nothing:
        return _Nothing()

    d = design(pair_library())
    d.add(board, "A1")
    revisions = {r.revision: r for r in _records(d, Revision)}
    assert revisions[1].text == "first"
    assert (revisions[2].text, revisions[2].created) == ("t2", "XX")
    assert (revisions[1].checked, revisions[1].approved) == ("", "")


@pytest.mark.parametrize(("cd", "ef"), [("", ""), ("CD", "EF")])
def test_a_units_current_revision_can_be_signed_and_restated_in_history(cd: str, ef: str) -> None:
    now = {"revision": 2, "date": "d2", "text": "t2", "created": "XX"}
    now |= {"checked": cd, "approved": ef} if cd else {}

    @unit("demo-io-board", revision=2, interface_version=1, date="d2", text="t2", by="XX", history=[now], checked=cd, approved=ef)
    def board(_d: Design) -> _Nothing:
        return _Nothing()

    d = design(pair_library())
    d.add(board, "A1")
    (revision,) = _records(d, Revision)
    assert (revision.checked, revision.approved) == (cd, ef)


@pytest.mark.parametrize("made", ["list", "dict", "tuple"])
def test_a_return_that_is_no_named_tuple_raises_and_shows_the_form(made: str) -> None:
    @unit("demo-io-board", revision=1, interface_version=1, date="d", text="t", by="XX")
    def board(d):
        x1 = d.device("X1", "DEMO-CONN-2P")
        return {"list": [x1], "dict": {"X1": x1}, "tuple": (x1,)}[made]

    with pytest.raises(AuthorError, match=r"must return an instance of a typing.NamedTuple.*Io\("):
        design(pair_library()).add(board, "A1")


def test_a_second_add_of_one_name_raises() -> None:
    d = design(pair_library())
    d.add(io_board, "A1")
    with pytest.raises(AuthorError, match="already used"):
        d.add(io_board, "A1")


def test_unit_is_on_the_surface_and_off_the_package_root() -> None:
    assert "unit" in surface_module.__all__
    assert "AddedUnit" not in surface_module.__all__
    assert "unit" not in fransys_author.__all__


# --- The boundary marks and the parent's mate ---


def _cabinet(*, unused: bool = False):
    @unit("demo-io-board", revision=1, interface_version=1, date="d", text="t", by="XX")
    def board(d: Design) -> _One:
        x1 = d.device("X1", "DEMO-CONN-2P", interface=True)
        if unused:
            d.device("X2", "DEMO-CONN-2P", unused=True)
        return _One(x1)

    d = design(pair_library(), location="C1")
    io = d.add(board, "A1")
    p1 = d.device("P1", "DEMO-CONN-2P")  # outside the unit: the unit is not standalone
    fr.mate(p1, io.X1)
    return d


def test_interface_and_unused_write_the_boundary_records() -> None:
    d = _cabinet(unused=True)
    assert len(_records(d, Boundary)) == 1  # X2 is `unused=` alone and no field: no boundary
    assert len(_records(d, UnusedBoundary)) == 1
    assert len(_records(d, Mate)) == 1


def _one_device_unit(**marks):
    @unit("demo-io-board", revision=1, interface_version=1, date="d", text="t", by="XX")
    def board(d: Design) -> _One:
        return _One(d.device("X2", "DEMO-CONN-2P", **marks))

    d = design(pair_library(), location="C1")
    d.add(board, "A1")
    return d


def test_unused_alone_makes_a_boundary_and_silences_it() -> None:
    d = _one_device_unit(unused=True)
    assert len(_records(d, Boundary)) == 1
    assert len(_records(d, UnusedBoundary)) == 1


def test_unused_alone_on_a_device_the_unit_does_not_return_writes_no_boundary() -> None:
    @unit("demo-io-board", revision=1, interface_version=1, date="d", text="t", by="XX")
    def board(d: Design) -> _One:
        d.device("X2", "DEMO-CONN-2P", unused=True)
        return _One(d.device("X1", "DEMO-CONN-2P", interface=True))

    d = design(pair_library(), location="C1")
    d.add(board, "A1")
    assert len(_records(d, Boundary)) == 1  # X1 only
    assert len(_records(d, UnusedBoundary)) == 1  # X2 is open on purpose, no boundary


def test_interface_with_unused_writes_one_boundary_and_one_unused() -> None:
    d = _one_device_unit(interface=True, unused=True)
    assert len(_records(d, Boundary)) == 1
    assert len(_records(d, UnusedBoundary)) == 1


@pytest.mark.parametrize("tag", ["-U1", "+U1", "=U1"])
def test_a_unit_tag_with_a_prefix_raises(tag: str) -> None:
    with pytest.raises(AuthorError, match=r"^write U1; add\(\) adds the -$"):
        design(pair_library()).add(io_board, tag)


def test_a_plain_unit_name_still_adds() -> None:
    assert design(pair_library()).add(io_board, "A1").X1 is not None


def test_the_release_argument_is_interface_version_not_interface() -> None:
    with pytest.raises(TypeError, match=r"unexpected keyword argument .interface."):
        unit(
            "demo-io-board",
            revision=1,
            interface_version=1,
            interface=1,  # ty: ignore[unknown-argument] -- the refusal under test
            date="d",
            text="t",
            by="XX",
        )


@pytest.mark.parametrize("verb", ["series", "parallel", "poles", "mate", "earth", "pair"])
def test_a_removed_d_verb_refuses_and_names_the_fr_verb(verb: str) -> None:
    """AD2: the connection verbs left `d.`; each refuses with the `fr.` spelling in the message."""
    d = design(pair_library())
    with pytest.raises(AttributeError, match=rf"use fr\.{'series' if verb == 'poles' else verb}\("):
        getattr(d, verb)


_REMOVED_ORDER = "order"


def test_the_removed_layout_order_refuses_and_names_fr_layout_order() -> None:
    with pytest.raises(AttributeError, match=r"use fr\.layout\.order\("):
        getattr(design(pair_library()).layout, _REMOVED_ORDER)


def test_a_call_across_two_designs_refuses_and_names_both() -> None:
    a, b = design(pair_library()), design(pair_library())
    x, y = a.device("X1", "DEMO-CONN-2P"), b.device("X2", "DEMO-CONN-2P")
    with pytest.raises(AuthorError, match=r"fr\.mate joins handles of different designs: .*one design"):
        fr.mate(x, y)


def test_a_unit_interface_joins_its_container_and_a_sibling_unit() -> None:
    d = design(pair_library())
    io, other = d.add(io_board, "A1"), d.add(io_board, "A2")
    p1 = d.device("P1", "DEMO-CONN-2P")
    fr.mate(p1, io.X1)
    fr.mate(other.X2, io.X2)


_INNER: list[Device] = []


@unit("demo-io-board", revision=2, interface_version=1, date="2026-02-02", text="second", by="XX")
def _board_with_inner(d: Design) -> _One:
    _INNER.append(d.device("X9", "DEMO-CONN-2P"))
    return _One(d.device("X1", "DEMO-CONN-2P", interface=True))


@unit("demo-io-board", revision=2, interface_version=1, date="2026-02-02", text="second", by="XX")
def _board_nesting_one(d: Design) -> _One:
    return _One(d.add(_board_with_inner, "N1").X1)


def test_a_sibling_units_inner_handle_is_refused_with_the_interface_strip_fix() -> None:
    _INNER.clear()
    d = design(pair_library())
    io, other = d.add(io_board, "A1"), d.add(_board_with_inner, "A2")
    with pytest.raises(AuthorError, match=r"fr\.mate joins .*connect through A2's interface strip"):
        fr.mate(io.X1, _INNER[0])
    assert other.X1 is not None


def test_a_nested_units_inner_handle_is_refused_with_the_interface_strip_fix() -> None:
    _INNER.clear()
    d = design(pair_library())
    d.add(_board_nesting_one, "OUT")
    p1 = d.device("P1", "DEMO-CONN-2P")
    with pytest.raises(AuthorError, match=r"fr\.mate joins .*connect through OUT/N1's interface strip"):
        fr.mate(p1, _INNER[0])


@pytest.mark.parametrize("history", [5, iter([_OLD])])
def test_a_history_that_is_no_list_is_refused_by_name(history: object) -> None:
    with pytest.raises(AuthorError, match="history= takes a list"):
        unit("u", revision=2, interface_version=1, date="d2", text="t2", by="XX", history=history)  # ty: ignore[invalid-argument-type] -- planted


def test_history_entry_keywords_are_d_revisions_own(monkeypatch: pytest.MonkeyPatch) -> None:
    def revision(_self: object, revision: int, *, sheet: str = "") -> None: ...

    monkeypatch.setattr(UnitScope, "revision", revision)
    with pytest.raises(AuthorError, match="valid: revision, sheet"):
        unit("u", revision=2, interface_version=1, date="d2", text="t2", by="XX", history=[_OLD])
