"""Each limit of `vocab.limits` (R7100): a design at it has no ERROR and no WARNING, one past it gives one `LIMIT_EXCEEDED`.

`fr.parallel`'s limit refuses at the call.
"""

from typing import TYPE_CHECKING, NamedTuple

import fransys as fr
import pytest
from _expected_codes import expect_codes
from _factory import built
from _model_build_cover import system_document, unit_document
from test_a_supply_pin_feeding_more_loads_than_a_page_holds import lamp_fan

from fransys_model.vocab import LIMITS

if TYPE_CHECKING:
    from pathlib import Path


class _Io(NamedTuple):
    pass


class _Port(NamedTuple):
    x: fr.Device


def _design(*libraries: str) -> fr.Design:
    d = fr.design("demo_parts", *libraries)
    d.project(title="Limits", number="DEMO-L", customer="Demo Co", revision=1, author="d")
    d.revision(1, date="2026-01-01", text="first", created="AB")
    return d


def _clean(result: fr.BuildResult) -> None:
    assert result.drawings
    assert [f.message for f in fr.check(result) if f.severity.name in ("ERROR", "WARNING")] == []


def _refused(d: fr.Design, size: int, what: str, *documents: fr.Draft) -> None:
    result = built(d, *(documents or (system_document(),)))
    expect_codes(result, "LIMIT_EXCEEDED")
    [found] = [f.message for f in result.findings if f.code == "LIMIT_EXCEEDED"]
    assert f"has {size} {what}" in found
    assert f"the limit is {size - 1}" in found


def _strips(tag: str, count: int) -> fr.Design:
    """A strip `tag` of `count` terminals, its first wired to a second strip's."""
    d = _design()
    x = d.terminal_strip(tag, "DEMO-TB-2.5", count)
    fr.series(x[1], d.terminal_strip("Y1", "DEMO-TB-2.5", 1)[1])
    return d


def _box(pins: int) -> fr.Design:
    d = _design()
    box = d.device("A1", None, terminals=tuple(str(n) for n in range(1, pins + 1)), external=True)
    x = d.terminal_strip("X1", "DEMO-TB-2.5", min(pins, LIMITS.strip_terminals))
    for n in range(1, min(pins, LIMITS.strip_terminals) + 1):
        fr.series(box[n], x[n])
    return d


def _nested(levels: int) -> tuple[fr.Design, tuple[fr.Draft, ...]]:
    """Units inside units, `levels` deep, two wired strips in the innermost; a document for each."""

    def make(depth: int) -> fr.UnitDef[_Io]:
        @fr.unit(f"demo-u{depth}", revision=1, interface_version=1, date="2026-01-01", text="first", by="AB", title="U", number=f"U-{depth}")
        def unit(u: fr.Design) -> _Io:
            if depth == levels:
                fr.series(u.terminal_strip("X1", "DEMO-TB-2.5", 1)[1], u.terminal_strip("X2", "DEMO-TB-2.5", 1)[1])
            else:
                u.add(make(depth + 1), "U1")
            return _Io()

        return unit

    d = _design()
    d.add(make(1), "U1")
    return d, (system_document(), *(unit_document(f"demo-u{n}") for n in range(1, levels + 1)))


def _placed(tag: str) -> fr.Design:
    """A strip `tag` two locations deep, so its terminal prints `+A..+B..-tag:1`."""
    d = _design()
    d.location("A" * LIMITS.name, "Outer")
    inner = d.location("B" * LIMITS.name, "Inner", within="A" * LIMITS.name)
    x = d.terminal_strip(tag, "DEMO-TB-2.5", 1, location=inner)
    fr.series(x[1], d.terminal_strip("Y" * 7, "DEMO-TB-2.5", 1, location=inner)[1])
    return d


def _mated() -> fr.BuildResult:
    """A plug pin with a terminal over it, mated three units deep: its reference is `-R..-S..-M..-J1`, 60 characters."""

    @fr.unit("demo-board", revision=1, interface_version=1, date="2026-01-01", text="first", by="AB", title="U", number="B")
    def board(u: fr.Design) -> _Port:
        return _Port(u.device("J1", "DEMO-HSG-4M", interface=True))

    @fr.unit("demo-stack", revision=1, interface_version=1, date="2026-01-01", text="first", by="AB", title="U", number="S")
    def stack(u: fr.Design) -> _Port:
        plug = u.device("X1", "DEMO-HSG-4F", interface=True)
        fr.series(plug.x1[1], u.terminal_strip("X10", "DEMO-TB-2.5", 4)[1])
        fr.earth(plug.x1[2])
        return _Port(plug)

    @fr.unit("demo-ship", revision=1, interface_version=1, date="2026-01-01", text="first", by="AB", title="U", number="O")
    def ship(u: fr.Design) -> _Port:
        plug = u.add(stack, "U1").x
        fr.mate(plug, u.add(board, "M" * LIMITS.name).x)
        return _Port(plug)

    @fr.unit("demo-top", revision=1, interface_version=1, date="2026-01-01", text="first", by="AB", title="U", number="T")
    def top(u: fr.Design) -> _Port:
        return _Port(u.add(ship, "S" * LIMITS.name).x)

    d = _design()
    return built(d, unit_document(d.add(top, "R" * 6)))


def _cable(cores: int, folder: Path, monkeypatch: pytest.MonkeyPatch) -> fr.Design:
    library = f"limit_cores_{cores}"
    (folder / library / "parts").mkdir(parents=True)
    (folder / library / "__init__.py").write_text("")
    (folder / library / "library.toml").write_text(f'schema = 2\nname = "{library}"\nversion = "0.1.0"\ndescription = "Invented."\n')
    colours = ", ".join(f'"BK{n}"' for n in range(1, cores + 1))
    (folder / library / "parts" / "cable.toml").write_text(
        f'schema = 2\n[part]\nmpn = "LIMIT-CABLE"\nmanufacturer = "Demo"\ndescription = "Cable"\ncategory = "cable"\nclass_code = "W"\n'
        f'[cable_product]\ncore_count = {cores}\ncore_colours = [{colours}]\ncross_section_mm2 = "0.5"\nshielded = false\n'
    )
    monkeypatch.syspath_prepend(str(folder))
    d = _design(library)
    x, y = (d.terminal_strip(tag, "DEMO-TB-2.5", cores) for tag in ("X1", "X2"))
    wire = d.cable("W1", "LIMIT-CABLE", length_m=1)
    for n in range(1, cores + 1):
        wire.core(n, x[n], y[n])
    return d


def test_a_name_at_the_limit_is_clean() -> None:
    _clean(built(_strips("X" * LIMITS.name, 1), system_document()))


def test_a_name_past_the_limit_is_refused() -> None:
    _refused(_strips("X" * (LIMITS.name + 1), 1), LIMITS.name + 1, "characters in the name")


def test_a_designation_at_the_limit_is_clean() -> None:
    _clean(_mated())


def test_a_designation_past_the_limit_is_refused() -> None:
    _refused(_placed("X" * 8), LIMITS.designation + 1, "characters in its designation")


def test_units_at_the_depth_limit_are_clean() -> None:
    d, documents = _nested(LIMITS.unit_levels)
    _clean(built(d, *documents))


def test_units_past_the_depth_limit_are_refused() -> None:
    d, documents = _nested(LIMITS.unit_levels + 1)
    _refused(d, LIMITS.unit_levels + 1, "levels of units", *documents)


def test_a_box_at_the_pin_limit_is_clean() -> None:
    _clean(built(_box(LIMITS.pins), system_document()))


def test_a_box_past_the_pin_limit_is_refused() -> None:
    _refused(_box(LIMITS.pins + 1), LIMITS.pins + 1, "pins")


def test_a_strip_at_the_terminal_limit_is_clean() -> None:
    _clean(built(_strips("X1", LIMITS.strip_terminals), system_document()))


def test_a_strip_past_the_terminal_limit_is_refused() -> None:
    _refused(_strips("X1", LIMITS.strip_terminals + 1), LIMITS.strip_terminals + 1, "terminals")


def test_a_pin_at_the_conductor_limit_is_clean() -> None:
    _clean(lamp_fan(LIMITS.pin_conductors))


def test_a_pin_past_the_conductor_limit_is_refused() -> None:
    d = _design()
    box = d.device("A1", None, terminals=("1",), external=True)
    for n in range(1, LIMITS.pin_conductors + 2):
        fr.series(box[1], d.device(f"H{n}", "DEMO-LAMP-24").lamp)
    _refused(d, LIMITS.pin_conductors + 1, "conductors at this pin")


def test_a_parallel_group_at_the_limit_is_clean() -> None:
    d = _design()
    dc = d.dc_supply("24VDC", d.device("G1", "DEMO-PSU-24").output)
    lamps = [d.device(f"H{n}", "DEMO-LAMP-24").lamp for n in range(1, LIMITS.parallel_members + 1)]
    fr.series(dc.plus, fr.parallel(*lamps), dc.minus)
    _clean(built(d, system_document()))


def test_a_parallel_group_past_the_limit_is_refused_at_the_call() -> None:
    d = _design()
    lamps = [d.device(f"H{n}", "DEMO-LAMP-24").lamp for n in range(1, LIMITS.parallel_members + 2)]
    with pytest.raises(fr.AuthorError, match=f"got {LIMITS.parallel_members + 1} members, the limit is {LIMITS.parallel_members}"):
        fr.parallel(*lamps)


def test_a_cable_at_the_core_limit_is_clean(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _clean(built(_cable(LIMITS.cable_cores, tmp_path, monkeypatch), system_document()))


def test_a_cable_past_the_core_limit_is_refused(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _refused(_cable(LIMITS.cable_cores + 1, tmp_path, monkeypatch), LIMITS.cable_cores + 1, "cores")


def test_write_refuses_a_block_wider_than_the_page(tmp_path: Path) -> None:
    """A harness of 25 cables of 8 cores is too tall for one page even cut into parts."""
    d = _design()
    x, y = (d.terminal_strip(tag, "DEMO-TB-2.5", 200) for tag in ("X1", "X2"))
    harness = d.harness("H1")
    for k in range(25):
        wire = d.cable(f"W{k + 1}", "DEMO-CBL-8G0.75", length_m=1, parent=harness)
        for n in range(1, 9):
            wire.core(n, x[8 * k + n].inner, y[8 * k + n].inner)
    wide = built(d, fr.document("system", None, pages=(fr.PageKind.HARNESS_DRAWING,)))
    with pytest.raises(fr.BuildFailedError) as raised:
        fr.write(wide, tmp_path / "out", intermediates=tmp_path / "inter")
    assert not list((tmp_path / "out").glob("*"))
    assert len(list((tmp_path / "inter").glob("*.typ"))) == 1
    sized = [f.message for f in raised.value.findings if f.code == "DOCUMENT_NO_DRAWINGS" and "block" in f.message]
    assert any("the page body holds" in m and "d.harness(" in m and "-H1" in m for m in sized)
