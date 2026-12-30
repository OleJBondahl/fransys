"""The place-measure-replace loop of `lay_out_drawn` (R6604, R6614): a set whose tags print another size is laid again."""

from typing import TYPE_CHECKING, Any, NamedTuple

import fransys as fr
import pytest
from _factory import built
from conventions_fixtures import house
from fransys.colours import BU
from fransys_el import build_fitted, drawn_where, lay_out_core, lay_out_drawn, measure_tags, symbol_kit

from electrical_symbols import LIBRARY
from fransys_layout.core import solve
from fransys_model.derive import device_coil, function_placements, function_role
from fransys_model.layout import DrawingSet, Page, layout_of

if TYPE_CHECKING:
    from fransys_model.kernel import Model


class _Relay(NamedTuple):
    K1: Any


@fr.unit("measure-relay", revision=1, interface_version=1, date="2026-01-01", text="first", by="AB")
def _relay(d: fr.Design) -> _Relay:
    k1 = d.device("K1", "DEMO-RLY-2CO-24")
    s1 = d.device("S1", "DEMO-PB-NO")
    fr.series(s1.sw.A, k1.coil.A1, wire=(BU, 0.75))
    fr.series(k1.coil.A2, s1.sw.B, wire=(BU, 0.75))
    fr.series(k1.co_1.make, k1.co_2.make, wire=(BU, 0.75))
    return _Relay(k1)


def _model() -> Model:
    d = fr.design("demo_parts")
    d.add(_relay, "U1")
    d.add(_relay, "U2")
    return built(d).model


def _run(model: Model) -> tuple[tuple[Any, ...], tuple[Any, ...]]:
    """The findings and drawings of one lay-out."""
    kit, conventions = symbol_kit(model, LIBRARY), house()
    kit, _, sets = build_fitted(model, kit, conventions, LIBRARY)
    _, findings, drawings, _ = lay_out_drawn(model, kit, sets, conventions, LIBRARY)
    return findings, tuple(drawings.values())


def _laid(model: Model, monkeypatch: pytest.MonkeyPatch) -> tuple[int, tuple[Any, ...], list[str]]:
    """The count of `solve` calls of one lay-out, its findings and its where-texts."""
    calls: list[int] = []
    monkeypatch.setattr(lay_out_core, "solve", lambda *args: calls.append(1) or solve(*args))
    findings, drawings = _run(model)
    return len(calls), findings, [t.text for d in drawings for t in d.texts if t.kind == "WHERE"]


def _places(model: Model, _document: object, contact: Any, page: Any) -> tuple[Any, ...]:
    """Every contact of the first set prints its coil's place, though it stands on the coil's own page: a tag that grows."""
    coil = device_coil(model, contact) if function_role(model, contact).plain_contact else None
    number = layout_of(model, DrawingSet)[layout_of(model, Page)[page].drawing_set].number
    return () if coil is None or number != 1 else function_placements(model)[coil][:1]


@pytest.mark.rule("TEXT")
@pytest.mark.parametrize("sets", [pytest.param(2, marks=pytest.mark.rule("TEXT-BOX-MEASURED"), id="TEXT-BOX-MEASURED")])
def test_a_tag_that_grows_into_free_room_keeps_its_one_solve(sets: int, monkeypatch: pytest.MonkeyPatch) -> None:
    model = _model()  # built before any patch: the factory refuses a build under one
    assert _laid(model, monkeypatch)[::2] == (sets, [])  # no coil place to print: every set is laid once
    with monkeypatch.context() as patch:
        patch.setattr(lay_out_core, "remeasured", lambda *_: None)  # no tag measured again: each stands as first laid
        patch.setattr(drawn_where, "coil_places", _places)
        as_laid = _run(model)[1]
    monkeypatch.setattr(drawn_where, "coil_places", _places)
    calls, findings, wheres = _laid(model, monkeypatch)
    assert (calls, bool(wheres)) == (sets, True)  # the contact tags grew into free room: no set is solved again
    assert not [f for f in findings if f.code in {"PLACEMENT_PROBLEM", "PRINTED_TEXT_WRONG"}]
    grown = _run(model)[1]
    assert [(d.symbols, d.wires) for d in grown] == [(d.symbols, d.wires) for d in as_laid]
    assert [d.texts for d in grown] != [d.texts for d in as_laid]  # the tags moved: the check is not empty


def test_a_tag_that_grows_onto_a_wire_has_its_set_solved_again(monkeypatch: pytest.MonkeyPatch) -> None:
    model = _model()
    monkeypatch.setattr(drawn_where, "coil_places", _places)
    real = measure_tags.first_places

    def wide(*args: Any) -> tuple[Any, ...]:
        return tuple(("W" * 200, there) for _, there in real(*args))  # wider than the page: it meets something anywhere

    monkeypatch.setattr(measure_tags, "first_places", wide)
    assert _laid(model, monkeypatch)[0] == 3  # both sets, then the set whose contact tags grew, alone
    monkeypatch.setattr(lay_out_core, "_PASSES", 1)
    (found, *_) = (f for f in _laid(model, monkeypatch)[1] if f.code == "PLACEMENT_PROBLEM")
    assert found.message.startswith("drawing set 1")
    assert "not settled" in found.message
