"""Field case: a unit sets its own layout profile in its body, and only its own pages read it.
The bug: d.layout.profile raised AttributeError in a unit body, so the top design's profile governed every page, the unit's too.
Fixed by author-0034 and model-0192, a unit's profile governs its own documents wherever built; a parent's governs only its own pages."""

from typing import TYPE_CHECKING, Any, NamedTuple

import fransys as fr
import pytest
from _drawn_pages import designation_line, drawn_pages
from _model_build_cover import CABINET_PAGES, subject_name

from fransys_model.vocab.tables import functions, items

if TYPE_CHECKING:
    from pathlib import Path

_OWN = {"hide_unused_pins": True}
_PARENT = {"hide_unused_pins": False}
_UNIT_PDF = "demo-switch-box.pdf"
_BOXES = ("demo-first-box", "demo-second-box")


class _Io(NamedTuple):
    switch: fr.Device


def _release(profile: dict[str, Any] | None) -> Any:
    @fr.unit("demo-switch-box", revision=1, interface_version=1, date="2026-01-01", text="x", by="AB")
    def box(u: fr.Design) -> _Io:
        if profile is not None:
            u.layout.profile(**profile)
        switch = u.device("U9", "DEMO-SW-8P")
        lamp = u.device("P1", "DEMO-LAMP-24")
        fr.series(switch.p1[1], lamp.lamp[1], wire=("WH", 0.75))
        fr.series(switch.p2[1], lamp.lamp[2], wire=("WH", 0.75))
        return _Io(switch)

    return box


def _build(
    tmp_path: Path,
    *,
    unit_profile: dict[str, Any] | None,
    parent: dict[str, Any] | None,
    beside: bool,
) -> fr.BuildResult:
    d = fr.design("demo_parts", location="C1")
    cabinet = d.location("C1", "Cabinet")
    if parent is not None:
        d.layout.profile(**parent)
    d.add(_release(unit_profile), "U1")
    if beside:
        first = d.device("P8", "DEMO-LAMP-24")
        second = d.device("P9", "DEMO-LAMP-24")
        fr.series(first.lamp[1], second.lamp[1], wire=("WH", 0.75))
        fr.series(first.lamp[2], second.lamp[2], wire=("WH", 0.75))
    (tmp_path / "own.md").write_text("# Switch box\n", encoding="utf-8")
    (tmp_path / "cab.md").write_text("# Cabinet\n", encoding="utf-8")
    preset = CABINET_PAGES
    own = fr.document("demo-switch-box", "demo-switch-box", pages=preset, cover=tmp_path / "own.md")
    documents = [own]
    if beside:
        documents.append(fr.document("cabinet", cabinet, pages=preset, cover=tmp_path / "cab.md"))
    return fr.build(d, *documents)


def _unit_drawn(result: fr.BuildResult) -> list[str]:
    """The name of every port connector of the unit's switch (`-U9`) that the layout draws.

    A box names its pins in its slots, one per pin row (R5325): the box is the symbol whose head prints `-U9`.
    """
    names: set[str] = set()
    for drawing in drawn_pages(result.model).values():
        heads = {t.owner for t in drawing.texts if t.kind == "TAG" and designation_line(t.text).removeprefix("-U1") == "-U9"}
        names |= {slot.removeprefix("marking.").split(".")[0] for s in drawing.symbols if s.id in heads for slot, _ in s.slots}
    return sorted(names)


def _switch_pin_rows(result: fr.BuildResult) -> list[str]:
    """The name of every function of the switch `-U9` in the model: the pin rows its box draws."""
    model = result.model
    tags = {i.id: i.tag.text if i.tag else None for i in items(model).values()}
    return sorted(f.name for f in functions(model).values() if tags[f.item] == "U9")


def _unit_pdf(result: fr.BuildResult, out: Path) -> bytes:
    fr.write(result, out)
    return (out / _UNIT_PDF).read_bytes()


@pytest.fixture
def own_profile(tmp_path: Path) -> tuple[fr.BuildResult, fr.BuildResult]:
    """The unit with its own profile, alone and under a parent that sets a different one."""
    for sub in ("alone", "inside"):
        (tmp_path / sub).mkdir()
    alone = _build(tmp_path / "alone", unit_profile=_OWN, parent=None, beside=False)
    inside = _build(tmp_path / "inside", unit_profile=_OWN, parent=_PARENT, beside=True)
    return alone, inside


def test_the_unit_profile_hides_its_idle_supply_and_its_idle_ports(
    own_profile: tuple[fr.BuildResult, fr.BuildResult],
) -> None:
    """Only the two wired port connectors are drawn; the idle supply box is left off."""
    alone, inside = own_profile
    assert _unit_drawn(alone) == ["p1", "p2"]
    assert _unit_drawn(inside) == ["p1", "p2"]


def test_the_unit_pdf_is_the_same_bytes_under_a_parent_with_another_profile(
    tmp_path: Path,
) -> None:
    """The parent's profile is hide off, or none: the unit's own pages are one."""
    for sub in ("set", "none"):
        (tmp_path / sub).mkdir()
    with_profile = _build(tmp_path / "set", unit_profile=_OWN, parent=_PARENT, beside=True)
    without = _build(tmp_path / "none", unit_profile=_OWN, parent=None, beside=True)
    assert _unit_pdf(with_profile, tmp_path / "o-set") == _unit_pdf(without, tmp_path / "o-none")


def test_a_parent_profile_does_not_reach_a_unit_without_one(tmp_path: Path) -> None:
    """The parent hides unused pins; the unit sets nothing, so it draws as it does alone.

    The switch is a box that draws every pin row of its part, wired or idle, whatever the profile
    (R3601 Q5(a)); the pin rows are the model's functions of `-U9`, not the drawn tag text (R5325).
    """
    for sub in ("alone", "inside", "plain"):
        (tmp_path / sub).mkdir()
    alone = _build(tmp_path / "alone", unit_profile=None, parent=None, beside=False)
    inside = _build(tmp_path / "inside", unit_profile=None, parent={"hide_unused_pins": True}, beside=True)
    plain = _build(tmp_path / "plain", unit_profile=None, parent=None, beside=True)
    assert _unit_drawn(inside) == _unit_drawn(alone)
    assert _unit_drawn(inside) == _switch_pin_rows(inside)
    assert _unit_pdf(inside, tmp_path / "o-inside") == _unit_pdf(plain, tmp_path / "o-plain")


class _PlcIo(NamedTuple):
    plc: fr.Device


def _plc_box(*, hide: bool) -> Any:
    """A unit whose input module has a wired supply and four idle channels."""

    @fr.unit("demo-plc-box", revision=1, interface_version=1, date="2026-01-01", text="x", by="AB")
    def box(u: fr.Design) -> _PlcIo:
        if hide:
            u.layout.profile(hide_unused_pins=True)
        plc = u.device("A1", "DEMO-PLC-DI-4P")
        psu = u.device("G1", "DEMO-PSU-24")
        x1 = u.terminal_strip("X1", "DEMO-TB-2.5", 2)
        for n, (source, sink) in enumerate(
            ((getattr(psu.output, "+"), getattr(plc.power, "24V")), (getattr(psu.output, "-"), getattr(plc.power, "0V"))), 1
        ):
            fr.series(source, x1[n], wire=("WH", 0.75))
            fr.series(x1[n].outer, sink, wire=("WH", 0.75))
        return _PlcIo(plc)

    return box


def _plc_unit_ports(tmp_path: Path, *, parent_hides: bool, unit_hides: bool) -> list[str]:
    """Every PLC channel pin the layout draws on a symbol of the unit's items (a box names its pins in its slots)."""
    d = fr.design("demo_parts", location="C1")
    d.location("C1", "Cabinet")
    if parent_hides:
        d.layout.profile(hide_unused_pins=True)
    d.add(_plc_box(hide=unit_hides), "U1")
    (tmp_path / "plc.md").write_text("# Plc box\n", encoding="utf-8")
    preset = CABINET_PAGES
    model = fr.build(d, fr.document("demo-plc-box", "demo-plc-box", pages=preset, cover=tmp_path / "plc.md")).model
    slots = (name for page in drawn_pages(model).values() for s in page.symbols for name, _ in s.slots)
    return sorted(name.removeprefix("marking.") for name in slots if name.startswith("marking.di_"))


def test_a_parent_hiding_idle_pins_leaves_a_wired_supply_unit_with_its_idle_pins(
    tmp_path: Path,
) -> None:
    """The idle channels stay drawn under a parent that hides them; only the unit hides its own.

    The control: the same unit with `hide_unused_pins` of its own loses the four idle channels,
    so the setup is one the profile can change.
    """
    for sub in ("alone", "inside", "own"):
        (tmp_path / sub).mkdir()
    alone = _plc_unit_ports(tmp_path / "alone", parent_hides=False, unit_hides=False)
    inside = _plc_unit_ports(tmp_path / "inside", parent_hides=True, unit_hides=False)
    own = _plc_unit_ports(tmp_path / "own", parent_hides=False, unit_hides=True)
    assert {"di_1.1", "di_4.4"} <= set(alone)
    assert inside == alone
    assert own != alone
    assert not {"di_1.1", "di_4.4"} & set(own)


class _EdgeIo(NamedTuple):
    edge: fr.Device


def _edge_box(name: str, profile: dict[str, Any]) -> Any:
    """A unit of two lamps and a boundary connector, with its own profile."""

    @fr.unit(name, revision=1, interface_version=1, date="2026-01-01", text="x", by="AB")
    def box(u: fr.Design) -> _EdgeIo:
        u.layout.profile(**profile)
        edge = u.device("X1", "DEMO-CONN-2P", interface=True)
        lamp = u.device("P2", "DEMO-LAMP-24")
        other = u.device("P3", "DEMO-LAMP-24")
        fr.series(lamp.lamp[1], other.lamp[1], wire=("WH", 0.75))
        fr.series(edge.x1[1], lamp.lamp[2], wire=("WH", 0.75))
        fr.series(other.lamp[2], lamp.lamp[2], wire=("WH", 0.75))
        return _EdgeIo(edge)

    return box


def _two_units(tmp_path: Path, first_profile: dict[str, Any], second_profile: dict[str, Any]) -> fr.BuildResult:
    """Two units wired to each other at their boundary connectors, each with its own profile."""
    d = fr.design("demo_parts", location="C1")
    first = d.add(_edge_box("demo-first-box", first_profile), "U1")
    second = d.add(_edge_box("demo-second-box", second_profile), "U2")
    fr.series(first.edge.x1[2], second.edge.x1[2], wire=("WH", 0.75))
    preset = CABINET_PAGES
    docs = []
    for name in _BOXES:
        (tmp_path / f"{name}.md").write_text(f"# {name}\n", encoding="utf-8")
        docs.append(fr.document(subject_name(name), name, pages=preset, cover=tmp_path / f"{name}.md"))
    return fr.build(d, *docs)


def _two_pdfs(result: fr.BuildResult, out: Path) -> tuple[bytes, ...]:
    fr.write(result, out)
    return tuple((out / f"{name}.pdf").read_bytes() for name in _BOXES)


def test_a_unit_wired_to_another_unit_reads_no_profile_from_it(tmp_path: Path) -> None:
    """A wire between two units draws as stubs, so each unit's pages ignore the other's profile."""
    for sub in ("mixed", "same-a", "same-b"):
        (tmp_path / sub).mkdir()
    mixed = _two_units(tmp_path / "mixed", _OWN, _PARENT)
    same_a = _two_units(tmp_path / "same-a", _OWN, _OWN)
    same_b = _two_units(tmp_path / "same-b", _PARENT, _PARENT)
    first_pdf, second_pdf = _two_pdfs(mixed, tmp_path / "o-mixed")
    assert first_pdf == _two_pdfs(same_a, tmp_path / "o-a")[0]
    assert second_pdf == _two_pdfs(same_b, tmp_path / "o-b")[1]
    assert first_pdf == _two_pdfs(same_b, tmp_path / "o-b")[0]  # the wired box has no idle pin: hide draws it the same


class _StarIo(NamedTuple):
    lamp: fr.Device


def _star_box() -> Any:
    """A unit whose first lamp pin heads a net of three: its pages print reference boxes."""

    @fr.unit("demo-star-box", revision=1, interface_version=1, date="2026-01-01", text="x", by="AB")
    def box(u: fr.Design) -> _StarIo:
        lamp, second, third = (u.device(f"P{n}", "DEMO-LAMP-24") for n in (2, 3, 4))
        fr.series(lamp.lamp[1], second.lamp[1], wire=("WH", 0.75))
        fr.series(lamp.lamp[1], third.lamp[1], wire=("WH", 0.75))
        fr.series(lamp.lamp[2], second.lamp[2], wire=("WH", 0.75))
        fr.series(lamp.lamp[2], third.lamp[2], wire=("WH", 0.75))
        return _StarIo(lamp)

    return box


def _star_pdf(tmp_path: Path, *, parent_sets: bool) -> bytes:
    d = fr.design("demo_parts", location="C1")
    cabinet = d.location("C1", "Cabinet")
    d.add(_star_box(), "U1")
    panel = d.location("LONGPLACE_LONGER", "Panel")
    if parent_sets:
        for n in range(3):
            far = d.device(f"P{10 + n}", "DEMO-LAMP-24", location=panel)
            near = d.device(f"P{20 + n}", "DEMO-LAMP-24")
            fr.series(far.lamp[1], near.lamp[1], wire=("WH", 0.75))
            fr.series(far.lamp[2], near.lamp[2], wire=("WH", 0.75))
    for name in ("star", "cab", "panel"):
        (tmp_path / f"{name}.md").write_text(f"# {name}\n", encoding="utf-8")
    preset = CABINET_PAGES
    documents = [fr.document("demo-star-box", "demo-star-box", pages=preset, cover=tmp_path / "star.md")]
    if parent_sets:
        documents += [
            fr.document(subject_name(loc), loc, pages=preset, cover=tmp_path / f"{name}.md") for loc, name in ((cabinet, "cab"), (panel, "panel"))
        ]
    result = fr.build(d, *documents)
    fr.write(result, tmp_path / "out")
    return (tmp_path / "out" / "demo-star-box.pdf").read_bytes()


def test_a_unit_reference_box_is_sized_from_the_units_own_sets(tmp_path: Path) -> None:
    """A parent with more drawing sets and a long location path widens no box in the unit."""
    for sub in ("alone", "inside"):
        (tmp_path / sub).mkdir()
    assert _star_pdf(tmp_path / "alone", parent_sets=False) == _star_pdf(tmp_path / "inside", parent_sets=True)


# TEXT_HIDES_TEXT: a falling stock of this file's builds, KI-1133 (R2647, TEXT-WIRE P0).
