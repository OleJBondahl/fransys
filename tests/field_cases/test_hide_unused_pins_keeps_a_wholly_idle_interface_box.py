"""Field case: an interface function with no wire keeps its box and ports under hide_unused_pins, whatever its neighbours have.
The bug: its ports went, and no finding said so, when the box was all spare and later when a neighbour in it was wired.
Fixed by layout-0139 (amended 2026-10-11, and by R7515): a boundary function with no wired port keeps its ports."""

from typing import TYPE_CHECKING, Any, NamedTuple

import fransys as fr
import pytest
from _drawn_pages import drawn_pages
from _model_build_cover import CABINET_PAGES, subject_name

if TYPE_CHECKING:
    from pathlib import Path


class _Io(NamedTuple):
    device: fr.Device


def _build(part: str, wired: tuple[str, ...], tmp_path: Path, *, hide: bool, external: bool = False) -> tuple[fr.BuildResult, list[tuple[Any, ...]]]:
    """The build, and the key and printed slots of every symbol it draws."""

    @fr.unit("demo-idle-box", revision=1, interface_version=1, date="2026-01-01", text="x", by="AB")
    def box(u: fr.Design) -> _Io:
        u.layout.profile(hide_unused_pins=hide)
        x1 = u.device("X1", part, interface=True, external=external)
        for pin in wired:  # one terminal each, outside the unit
            end = getattr(x1.input if pin in ("L", "N") else x1.coil, pin)
            fr.series(end, u.device(f"G{pin}", None, external=True, terminals=("P",)).P, wire=("WH", 0.75))
        return _Io(x1)

    return _pages(box, tmp_path)


def _pages(box: Any, tmp_path: Path) -> tuple[fr.BuildResult, list[tuple[Any, ...]]]:
    """The build of one `box` unit in a cabinet, and the key and printed slots of every symbol it draws."""
    tmp_path.mkdir()
    d = fr.design("demo_parts", location="C1")
    cabinet = d.location("C1", "Cabinet")
    d.add(box, "U1")
    (tmp_path / "c.md").write_text("# Cabinet\n", encoding="utf-8")
    preset = CABINET_PAGES
    result = fr.build(d, *(fr.document(subject_name(of), of, pages=preset, cover=tmp_path / "c.md") for of in ("demo-idle-box", cabinet)))
    return result, sorted((s.key, s.slots) for drawing in drawn_pages(result.model).values() for s in drawing.symbols)


@pytest.mark.parametrize("part", ["DEMO-LAMP-24", "DEMO-HEATER-24", "DEMO-PSU-24", "DEMO-CONN-4P"])
def test_a_wholly_idle_interface_box_is_drawn_with_its_pins(part: str, tmp_path: Path) -> None:
    """The unit's own page and the cabinet page draw what they draw with the switch off."""
    _, plain = _build(part, (), tmp_path / "a", hide=False)
    result, hidden = _build(part, (), tmp_path / "b", hide=True)
    assert plain
    assert hidden == plain
    codes = [f.code for f in result.findings]
    assert "FUNCTION_NOT_WIRED" not in codes  # the boundary function is no loose function (R3956)
    assert "SET_WITHOUT_PAGE" not in codes


def test_a_box_with_a_wired_input_still_keeps_its_idle_output(tmp_path: Path) -> None:
    """The output is a boundary function with no wire, so it keeps its pins beside the wired input."""
    _, plain = _build("DEMO-PSU-24", ("L", "N"), tmp_path / "a", hide=False)
    _, hidden = _build("DEMO-PSU-24", ("L", "N"), tmp_path / "b", hide=True)
    assert plain
    assert hidden == plain


def test_an_idle_interface_connector_keeps_its_pins_beside_a_wired_one_and_an_idle_one_stays_hidden(tmp_path: Path) -> None:
    """J1 is returned and idle, J2 is wired inside, J3 and J4 are idle and not on the boundary."""

    class Returned(NamedTuple):
        J1: Any

    @fr.unit("demo-idle-box", revision=1, interface_version=1, date="2026-01-01", text="x", by="AB")
    def box(u: fr.Design) -> Returned:
        u.layout.profile(hide_unused_pins=True)
        a1 = u.device("A1", "DEMO-BOARD-4J", interface=("j1",))
        lamp = u.device("H1", "DEMO-LAMP-24")
        fr.series(a1.j2[1], lamp.lamp[1], wire=("WH", 0.75))
        return Returned(a1.j1)

    _, hidden = _pages(box, tmp_path / "a")
    pins = {slot for key, slots in hidden if key == "generic-box" for slot, _ in slots}
    assert pins == {"marking.j1.1", "marking.j1.2", "marking.j2.1"}  # a wired function still drops its other pins


def test_a_coil_wired_interface_device_draws_the_same_with_the_switch_on(tmp_path: Path) -> None:
    _, plain = _build("DEMO-CTR-3P-24", ("A1", "A2"), tmp_path / "a", hide=False)
    result, hidden = _build("DEMO-CTR-3P-24", ("A1", "A2"), tmp_path / "b", hide=True)
    assert "-X1" in {text.text for page in result.drawings.values() for text in page.texts}
    assert hidden == plain


def test_a_wholly_idle_interface_box_by_others_keeps_its_pins(tmp_path: Path) -> None:
    """By others hides unused pins with no switch, but not all of an idle interface box's."""
    _, ours = _build("DEMO-PSU-24", (), tmp_path / "a", hide=False)
    _, theirs = _build("DEMO-PSU-24", (), tmp_path / "b", hide=False, external=True)
    assert ours
    assert theirs == ours
