"""The drawing check for a cable's name can fire: a build that places no name reports each page that lacks it (R6632.3)."""

import fransys as fr
from _expected_codes import expect_codes
from test_a_cable_drawn_as_wires_is_named_on_its_page import design
lazy import pytest

from fransys_layout.core import cable_names as module


def test_a_drawn_cable_with_no_name_is_printed_text_wrong(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(module, "cable_names", lambda _env, _wires, _links: module.Names((), {}, ()))
    built = fr.build(*design())
    expect_codes(built, "PRINTED_TEXT_WRONG")
    found = [f.message for f in built.findings if f.code == "PRINTED_TEXT_WRONG"]
    assert len(found) == 1
    assert "cable -W1 is drawn as wires with no name" in found[0]
