"""Field case: a layout ERROR on one drawing set must not mask the drawn-page checks of the sets that laid out.
The bug (KI-779, consumer 0.23.1): after KI-773 any layout ERROR skipped every drawn-page check, so a real CONNECTION_NOT_DRAWN went unreported.
Fixed (R1977, R1978, R1991): the checks run on every set with a complete drawing, the skipped set's ERROR says so; fr.write still refuses."""

import dataclasses
from typing import TYPE_CHECKING, Any

import fransys as fr
import pytest
from _expected_codes import expect_codes
from _model_build_cover import cabinet_document, unit_document
from fransys_el import restrict
from test_a_many_function_device_wired_once_is_never_a_reference_cell_crash import _crash_wide
from test_core_path_lays_out_a_unit_document import _box

if TYPE_CHECKING:
    from pathlib import Path


def _build(tmp_path: Path, *, crash: bool) -> fr.BuildResult:
    d = fr.design("demo_parts", "crash_parts")
    room = d.location("R", "Room")
    if crash:
        d.add(_crash_wide, "U1", location=None)
    room2 = d.location("R2", "Room 2")
    box = d.add(_box, "U2", location=room)
    lamp = d.device("H1", "DEMO-LAMP-24", location=room)
    fr.series(box.out.outer, lamp.lamp["1"], wire=("WH", 0.75))
    x9 = d.terminal_strip("X9", "DEMO-TB-2.5", 2, location=room)
    fr.series(x9[1].inner, lamp.lamp["2"], wire=("WH", 0.75))
    far = d.device("H2", "DEMO-LAMP-24", location=room2)
    fr.series(lamp.lamp["2"], far.lamp["1"], wire=("WH", 0.75))
    fr.series(x9[2].inner, far.lamp["2"], wire=("WH", 0.75))
    (tmp_path / "r.md").write_text("# Room\n", encoding="utf-8")
    cover = fr.document(fr.DocumentPreset.CABINET_SCHEMATIC, room, cover=tmp_path / "r.md")
    return fr.build(d, cover, cabinet_document(room2), unit_document("demo-core-box"), *([unit_document("crash-wide")] if crash else []))


def _force_drop(monkeypatch: pytest.MonkeyPatch, symbol: str = "H1") -> None:
    real = restrict._net

    def drop(net: Any, symbols: Any, *rest: Any) -> Any:
        made = real(net, symbols, *rest)
        hit = bool(made) and (any(n.cut for n in made) or symbol != "H1") and any(s.startswith(symbol) for s in symbols)
        return () if hit else made

    monkeypatch.setattr(restrict, "_net", drop)


def test_a_forced_drop_on_a_good_set_is_reported_beside_a_layout_error(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _force_drop(monkeypatch)
    result = _build(tmp_path, crash=True)
    expect_codes(
        result, "DRAWING_SET_REFUSED", "WIDER_THAN_PAGE", "PAGE_OVERFLOW", "CONNECTION_NOT_DRAWN", "DRAWN_READ_INCOMPLETE", "CONNECTION_NOT_ACCOUNTED"
    )
    assert sum(f.code == "CONNECTION_NOT_ACCOUNTED" for f in result.findings) == 2
    skipped = [f for f in fr.check(result) if f.code in {"WIDER_THAN_PAGE", "PAGE_OVERFLOW"}]
    assert {f.code for f in skipped} == {"WIDER_THAN_PAGE", "PAGE_OVERFLOW"}
    assert all("drawing set 'crash-wide' is not drawn, its drawn-page checks did not run" in f.message for f in skipped)
    assert "CONNECTION_NOT_DRAWN" in {f.code for f in fr.check(result)}
    with pytest.raises(fr.BuildFailedError):
        fr.write(result, tmp_path / "out")


def test_the_same_forced_drop_without_the_layout_error_gives_connection_not_drawn(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    assert "CONNECTION_NOT_DRAWN" not in {f.code for f in _build(tmp_path, crash=False).findings}
    _force_drop(monkeypatch)
    expect_codes(result := _build(tmp_path, crash=False), "CONNECTION_NOT_DRAWN", "CONNECTION_NOT_ACCOUNTED")
    assert sum(f.code == "CONNECTION_NOT_ACCOUNTED" for f in result.findings) == 2


def test_a_set_whose_write_skipped_its_output_steps_is_not_checked(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """a set is checked when its drawing is complete; crash-wide's ERROR makes write skip its steps, so its dropped net gives no CND."""
    _force_drop(monkeypatch, "B1")
    result = _build(tmp_path, crash=True)
    expect_codes(
        result, "DRAWING_SET_REFUSED", "WIDER_THAN_PAGE", "PAGE_OVERFLOW", "DRAWN_READ_INCOMPLETE"
    )  # R3470: the skipped set is reported unread
    assert not any(f.code == "CONNECTION_NOT_DRAWN" and "B1" in f.message for f in fr.check(result))
    wide = [(d, r) for d in result.drawings.values() for r in d.rows if r.width > d.area.w]  # R1996: the skipped set's pages and rows are returned
    assert len(wide) == 1
    assert wide[0][1].devices
    assert all(s.key != "marker" for s in wide[0][0].symbols)
    with pytest.raises(fr.BuildFailedError):
        fr.write(result, tmp_path / "out")


def test_a_render_class_finding_on_a_good_set_is_reported_beside_a_layout_error(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """KI-780: the render checks run beside a layout ERROR (pipeline._laid_out); a seeded render-class finding must reach `check`."""
    import fransys_render

    failed = _build(tmp_path, crash=True)
    expect_codes(failed, "DRAWING_SET_REFUSED", "WIDER_THAN_PAGE", "PAGE_OVERFLOW", "DRAWN_READ_INCOMPLETE")
    assert failed.drawings
    seeded = dataclasses.replace(failed.findings[0], code="DOCUMENT_MIXED_SHEET_FORMATS")
    real = fransys_render.sheet_check
    monkeypatch.setattr(fransys_render, "sheet_check", lambda model, sheets: (*real(model, sheets), seeded))
    assert "DOCUMENT_MIXED_SHEET_FORMATS" in {f.code for f in fr.check(failed)}
