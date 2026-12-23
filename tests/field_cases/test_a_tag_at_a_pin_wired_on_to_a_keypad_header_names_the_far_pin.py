"""Field case: a keypad board's two headers, an adapter connector and a digital input card too long for one page.
An adapter pin whose column spilled to the next page and is wired out of the set: its tag did not name the far end (KI-1687).
Fixed by R5535 (TAG-NAMES-FAR-END)."""

from typing import NamedTuple

import fransys as fr
import pytest
from _drawn_pages import drawn_pages, markers_in, ref_texts
from _model_build_cover import unit_document
from fransys.colours import BK


class _Keypad(NamedTuple):
    upper: fr.Device
    lower: fr.Device


class _Panel(NamedTuple):
    card: fr.Device


@fr.unit("keypad", revision=1, interface_version=1, date="2026-12-22", text="Keypad", by="XX")
def _keypad(u: fr.Design) -> _Keypad:
    return _Keypad(u.device("J3", "DEMO-CONN-4P", interface=True), u.device("J4", "DEMO-CONN-4P", interface=True))


def _panel(u: fr.Design, links: tuple[tuple[int, int], ...]) -> _Panel:
    """Keypad pin n, adapter pin n and one input of the card, in series; `links` join adapter pins pairwise."""
    u.layout.profile(hide_unused_pins=True)
    keypad = u.add(_keypad, "A2")
    card = u.device("K7", "DEMO-PLC-DI-16")
    adapter = u.device("A9", "DEMO-CTRL-8").X1.terminals
    far = [*keypad.upper.x1.terminals, *keypad.lower.x1.terminals]
    for channel, pin, header_pin in zip((3, 1, 4, 2, 6, 8, 5, 7), adapter, far, strict=True):
        fr.series(pin, getattr(card, f"di_{channel}"), wire=(BK, 0.5))
        fr.series(pin, header_pin, wire=(BK, 0.5))
    for a, b in links:
        fr.series(adapter[a], adapter[b], wire=(BK, 0.5))
    return _Panel(card)


def _named_by_its_tag(links: tuple[tuple[int, int], ...], *pins: str) -> None:
    """Build the panel with `links`: each of `pins` stands on one marker line, in a tag, and no marker covers a text or wire."""

    @fr.unit("panel", revision=1, interface_version=1, date="2026-12-22", text="Panel", by="XX")
    def panel(u: fr.Design) -> _Panel:
        return _panel(u, links)

    d = fr.design("demo_parts")
    d.add(panel, "U2")
    built = fr.build(d, unit_document("panel"))
    assert not [f.code for f in built.findings if f.code in {"TEXT_HIDES_TEXT", "MARKER_STOOD_BLOCKED", "WIRE_OVER_MARKER"}]
    texts = [t for page in drawn_pages(built.model).values() for m in markers_in(page) for t in ref_texts(m)]
    for pin in pins:  # a tag is a text that opens with a reference `#`; a stub beside it would print the line again
        assert [t.startswith("#") for t in texts for line in t.split("\n") if line.endswith(f" -A2-{pin}")] == [True], pin


def _the_witnesses() -> None:
    _named_by_its_tag(((1, 5),), "J3:2", "J4:2")
    _named_by_its_tag(((0, 4), (2, 6)), "J3:1", "J4:1", "J3:3", "J4:3")


@pytest.mark.rule("G09-PAGE")
@pytest.mark.parametrize("case", [pytest.param(_the_witnesses, marks=pytest.mark.rule("TAG-NAMES-FAR-END"), id="TAG-NAMES-FAR-END")])
def test_tag_names_far_end(case) -> None:
    """Class test of TAG-NAMES-FAR-END (R5535): a tag at a pin wired out of the set names the far end; no stub, no overlap."""
    case()
