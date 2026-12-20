"""Field case: a net a set cannot carry on with a stub is a conductor not drawn, never silent (R828, R1611).
The drop is forced, so the file's one build carries CONNECTION_NOT_DRAWN by its input (R1708); it was in test_core_path_lays_out_a_unit_document."""

from typing import TYPE_CHECKING

from _expected_codes import expect_codes
from test_a_layout_error_on_one_set_leaves_the_drawn_checks_running_on_the_others import _force_drop
from test_core_path_lays_out_a_unit_document import build_room
lazy import pytest

if TYPE_CHECKING:
    from pathlib import Path


def test_a_forced_drop_of_a_symbols_only_net_gives_connection_not_drawn(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """R828, R1611: a net a set cannot carry on with a stub is a conductor not drawn: CONNECTION_NOT_DRAWN, never silent."""
    assert "CONNECTION_NOT_DRAWN" not in {f.code for f in build_room(tmp_path, beyond=True).findings}
    _force_drop(monkeypatch)
    expect_codes(result := build_room(tmp_path, beyond=True), "CONNECTION_NOT_DRAWN")
    assert "CONNECTION_NOT_ACCOUNTED" not in {f.code for f in result.findings}
