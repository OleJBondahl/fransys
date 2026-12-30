"""Field case: `fr.layout.connector_view(fr.ConnectorView.PINS, x1)` draws each wired or mated pin of a connector as its own contact (R6751).

A box stays the default. The view moves schematic pages only: the lists and the findings are those of the box."""

from functools import partial
from typing import NamedTuple
lazy from pathlib import Path

import fransys as fr
import pytest
from _drawn_pages import designation_line, drawn_pages
from _model_build_cover import unit_document
from fransys.colours import BU
from fransys_author import AuthorError

from fransys_model.derive import port_designation, position_at
from fransys_model.derive.marker_text import marker_text
from fransys_model.layout import FrameCell, LinkMarker, Membership, Page, layout_of

PINS, BOX = fr.ConnectorView.PINS, fr.ConnectorView.BOX
_CONTACTS = ("contact", "contact-female", "contact-male")


def _built(body, *, hint=None, profile=None) -> fr.BuildResult:
    """A cabinet schematic of `body(d)`, which returns the connectors `hint` is given to."""
    d = fr.design("demo_parts", location="CAB")
    cab = d.location("CAB", "Cabinet")
    if profile is not None:
        d.layout.profile(connector_view=profile)
    connectors = body(d)
    if hint is not None:
        fr.layout.connector_view(hint, *connectors)
    return fr.build(d, unit_document(cab))


def _two_lamps(d):
    plug = d.device("X1", "DEMO-HSG-4F")
    strip = d.terminal_strip("X9", "DEMO-TB-2.5", 4)
    for pin, lamp, k in ((2, "H1", 1), (3, "H2", 3)):
        fr.series(strip[k].outer, plug.x1[pin], d.device(lamp, "DEMO-LAMP-24"), strip[k + 1].outer, wire=(BU, 0.5))
    return (plug,)


def _unwired(d):
    return (d.device("X1", "DEMO-HSG-4F"),)


def _two_connectors(d):
    io = d.device("A1", "DEMO-IO-2X")
    strip = d.terminal_strip("X9", "DEMO-TB-2.5", 4)
    for k in (1, 2):
        fr.series(strip[k].outer, io.x1[k], wire=(BU, 0.5))
        fr.series(strip[k + 2].outer, io.x2[k], wire=(BU, 0.5))
    return (io.x1,)


def _contacts(result: fr.BuildResult) -> list[str]:
    """The tag of every contact symbol on the pages, sorted."""
    return sorted(
        designation_line(t.text)
        for page in drawn_pages(result.model).values()
        for s in page.symbols
        if s.key in _CONTACTS
        for t in page.texts
        if t.owner == s.id and t.kind == "TAG"
    )


def _boxes(result: fr.BuildResult) -> int:
    return sum(s.key == "generic-box" for page in drawn_pages(result.model).values() for s in page.symbols)


def _files(result: fr.BuildResult, out: Path) -> dict[str, bytes]:
    fr.write(result, out)
    return {p.relative_to(out).as_posix(): p.read_bytes() for p in out.rglob("*") if p.is_file()}


def _codes(result: fr.BuildResult) -> list[str]:
    """The codes, but ALIGN_DROPPED and WIRE_UNMARKED: they name a row and a room of the drawing, which the two views lay out differently."""
    return sorted(f.code for f in result.findings if f.code not in ("ALIGN_DROPPED", "WIRE_UNMARKED"))


def test_each_wired_pin_is_one_contact_and_an_unused_pin_is_not_drawn() -> None:
    result = _built(_two_lamps, hint=PINS)
    assert _contacts(result) == ["-X1:2", "-X1:3"]
    assert _boxes(result) == 0


def test_the_box_is_the_default_and_the_hint_wins_over_the_profile(tmp_path) -> None:
    plain = _files(_built(_two_lamps), tmp_path / "plain")
    assert _files(_built(_two_lamps, hint=BOX), tmp_path / "hint") == plain
    assert _files(_built(_two_lamps, hint=BOX, profile=PINS), tmp_path / "both") == plain
    assert _contacts(_built(_two_lamps, profile=PINS)) == ["-X1:2", "-X1:3"]


def test_the_lists_are_the_same_in_both_views(tmp_path) -> None:
    box = _files(_built(_two_lamps), tmp_path / "box")
    pins = _files(_built(_two_lamps, hint=PINS), tmp_path / "pins")
    lists = [name for name in box if name.endswith(".csv")]
    assert "data/wires.csv" in lists
    assert {name: pins[name] for name in lists} == {name: box[name] for name in lists}


@pytest.mark.parametrize("body", [_two_lamps, _unwired], ids=["wired", "unwired"])
def test_both_views_give_the_same_findings(body) -> None:
    assert _codes(_built(body, hint=PINS)) == _codes(_built(body))


def test_an_unwired_connector_shown_as_pins_still_warns() -> None:
    result = _built(_unwired, hint=PINS)
    assert _codes(result) == ["FUNCTION_NOT_WIRED"]
    assert _contacts(result) == []


def test_two_connectors_of_one_device_take_two_views() -> None:
    result = _built(_two_connectors, hint=PINS)
    assert _contacts(result) == ["-A1-X1:1", "-A1-X1:2"]
    assert _boxes(result) == 1


class _Header(NamedTuple):
    J1: fr.Device


def _mated(view: fr.ConnectorView | None, plug_pins: str, header_pins: str) -> fr.BuildResult:
    """A plug in a container unit mated with a header of its nested board, both given `view`."""

    def shown(device: fr.Device) -> fr.Device:
        if view is not None:
            fr.layout.connector_view(view, device)
        return device

    name = f"demo-pins-{plug_pins}-{header_pins}-{'box' if view is None else 'pins'}"
    released = partial(fr.unit, revision=1, interface_version=1, date="2026-02-02", text="First", by="XX")

    def board(u: fr.Design) -> _Header:
        header = shown(u.device("J1", "DEMO-HSG-4M", interface=True))
        for pin in header_pins:
            fr.series(u.terminal_strip(f"X2{pin}", "DEMO-TB-2.5", 1)[1].outer, header.x1[int(pin)], wire=(BU, 0.5))
        return _Header(header)

    def box(u: fr.Design) -> _Header:
        plug = shown(u.device("X1", "DEMO-HSG-4F"))
        for pin in plug_pins:
            fr.series(u.terminal_strip(f"X1{pin}", "DEMO-TB-2.5", 1)[1].outer, plug.x1[int(pin)], wire=(BU, 0.5))
        fr.mate(plug, u.add(released(f"{name}-board")(board), "U1").J1)
        return _Header(plug)

    d = fr.design("demo_parts")
    return fr.build(d, unit_document(d.add(released(name)(box), "JB")))


@pytest.mark.parametrize(("plug", "header"), [("12", "34"), ("", "")], ids=["half wired", "unwired"])
def test_a_mated_pin_shown_as_a_contact_prints_its_partner(plug: str, header: str) -> None:
    def partners(result: fr.BuildResult) -> list[tuple[str, str]]:
        model, pages, found = result.model, layout_of(result.model, Page), []
        for m in layout_of(model, LinkMarker).values():
            name, place = marker_text(model, None, m).rsplit(maxsplit=1)
            rows = [r for r in layout_of(model, Membership).values() if r.port == m.pairs[0].far and r.page]
            assert place in {
                position_at(model, None, pages[m.page], pages[r.page], FrameCell(column=r.cell.column, row=r.cell.row)) for r in rows if r.page
            }
            found.append((port_designation(model, m.port), name))
        return sorted(found)

    box, pins = _mated(None, plug, header), _mated(PINS, plug, header)
    assert len(partners(pins)) == 8
    # the nested board's box touches its plug, so only the board's own page, which it has when wired, prints partners (MATE-TOUCHING)
    assert partners(box) == [p for p in partners(pins) if header and p[0].startswith("-JB-U1")]
    assert _codes(pins) == _codes(box)


def test_a_handle_that_is_no_connector_is_refused() -> None:
    d = fr.design("demo_parts")
    with pytest.raises(AuthorError, match="H1 is no connector and has none"):
        fr.layout.connector_view(PINS, d.device("H1", "DEMO-LAMP-24"))


def test_two_views_of_one_connector_are_refused_and_one_view_twice_is_not() -> None:
    d = fr.design("demo_parts")
    plug = d.device("X1", "DEMO-HSG-4F")
    fr.layout.connector_view(PINS, plug)
    fr.layout.connector_view(PINS, plug)
    with pytest.raises(AuthorError, match="both views"):
        fr.layout.connector_view(BOX, plug)
