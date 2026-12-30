"""MEASURED, ROOM-BY-MODEL: the room kept for a text does not depend on which documents are declared (R7455)."""

from typing import TYPE_CHECKING

import fransys as fr
import pytest
from _drawn_pages import drawn_pages
from _expected_codes import expect_codes
from _field_designs import fc_design
from _model_build_cover import cabinet_document, system_document, unit_document
from fransys.colours import BN
from fransys_el import placement_syms
from test_a_terminal_placed_in_two_sets_names_where_its_other_placement_is import _unit

from fransys_model.layout import LinkMarker, layout_of

if TYPE_CHECKING:
    from collections.abc import Callable


def _drive(*, second: bool) -> fr.BuildResult:
    d = fc_design("Drive", location="CAB", number="D-1", customer="Demo Co", author="XX", date="2026-10-29")
    cab, fld = d.location("CAB", "Cabinet"), d.location("FLD", "Field")
    k, m = d.device("K1", "DEMO-CTR-3P-NC"), d.device("M1", "DEMO-MOTOR-4KW", location=fld)
    d.cable("W1", "DEMO-CBL-4G1.5").core(BN, k.main[2], m.motor.U)
    result = fr.build(d, unit_document(cab), *([unit_document(fld)] if second else []))
    if not second:
        expect_codes(result, "UNPRINTED_SET")
    return result


def _placed(build: Callable[..., fr.BuildResult], patch: pytest.MonkeyPatch, *, second: bool) -> tuple[object, object, object]:
    rooms: set[str] = set()  # the where-text room asked for; on a strip this small it moves nothing
    real = placement_syms.where_room
    patch.setattr(placement_syms, "where_room", lambda env, f: rooms.add(room := real(env, f)) or room)
    result = build(second=second)
    patch.undo()
    markers = layout_of(result.model, LinkMarker).values()
    # a wire mark is a text and follows the document's printed texts (R7455 addition 6), so it is left out
    symbols = {(page, s.id): (s.x, s.y) for page, d in drawn_pages(result.model).items() for s in d.symbols if s.kind != "wire-marking"}
    return symbols, sorted((s.page, s.port, s.x, s.y, s.width, s.height) for s in markers), rooms


def _strip(*, second: bool) -> fr.BuildResult:
    d = fr.design("demo_parts")
    d.project(title="Feed", number="D-2", customer="Demo Co", revision=1, author="XX")
    d.revision(1, date="2026-10-29", text="first", created="XX")
    unit, field = d.add(_unit, "U1"), d.location("EXT", "External")
    x0, cable = d.terminal_strip("X2", "DEMO-TB-2.5", 2, location=field), d.cable("W1", "DEMO-CBL-4G1.5", length_m=1)
    cable.core(1, x0[1], unit.feed[1])
    cable.core(2, x0[2], unit.feed[2])
    return fr.build(d, unit_document(unit), cabinet_document(field) if second else system_document())


@pytest.mark.rule("MEASURED")
@pytest.mark.parametrize(
    "build", [pytest.param(b, marks=pytest.mark.rule("ROOM-BY-MODEL"), id=i) for b, i in ((_drive, "ROOM-BY-MODEL"), (_strip, "ROOM-BY-MODEL-strip"))]
)
def test_a_second_document_moves_no_symbol_and_no_marker(build: Callable[..., fr.BuildResult], monkeypatch: pytest.MonkeyPatch) -> None:
    assert _placed(build, monkeypatch, second=True) == _placed(build, monkeypatch, second=False)
