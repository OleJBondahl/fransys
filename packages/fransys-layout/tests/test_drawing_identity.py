"""A drawn record carries the identity its page SVG shows: class, `data-*` pairs and title (SVG-OBJECTS S1)."""

from typing import Any

from fransys_layout import drawing as d
from fransys_layout.core.values import Box

_PAIRS = (("designation", "-K1"),)
_GIVEN: dict[str, Any] = {"kind": "relay", "data": _PAIRS, "title": "-K1"}
_PTS = ((0, 0), (1, 0))


def test_a_drawn_record_carries_kind_data_title_and_defaults_are_empty() -> None:
    for kw, want in (({}, ("", (), "")), (_GIVEN, ("relay", _PAIRS, "-K1"))):
        for r in (d.DrawnSymbol("s", "k", 0, 0, "R0", **kw), d.DrawnWire("w", _PTS, "l", **kw), d.DrawnOutline("o", "k", _PTS, None, **kw)):
            assert (r.kind, r.data, r.title) == want
    text = (d.DrawnText("t", Box(0, 0, 1, 1), "TAG", "NW"), d.DrawnText("t", Box(0, 0, 1, 1), "TAG", "NW", data=_PAIRS))
    assert (text[0].data, text[1].data) == ((), _PAIRS)
