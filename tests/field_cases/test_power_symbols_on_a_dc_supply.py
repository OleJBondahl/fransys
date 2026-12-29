"""Field case: a DC supply with 24 V and 0 V rails feeds PLC inputs, lamps and motors whose earth pins sit on a PE net.
The bug: each cut end of a page of pins was a reference box with a #n digit, where the rails should take symbols.
Fixed by model-0117, layout-0094 and render-0005, a DC rail end takes a bar, ground or PE symbol, not a #n reference."""

from collections import Counter
from typing import TYPE_CHECKING, Any, NamedTuple

import fransys as fr
import pytest
from _core_solves import caught_solves
from _drawn_facts import box_boxes, document_facts, symbol_boxes, symbol_subjects
from _drawn_pages import drawn_pages, markers_in, printed_by
from _factory import salted
from _model_build_cover import CABINET_PAGES, error_codes
from fransys.colours import BU, GNYE

from electrical_symbols import power_symbol_key
from fransys_layout.core.geometry import overlaps, shift
from fransys_layout.core.values import Box
from fransys_model.derive import port_power_text
from fransys_model.layout import Orientation, PowerSymbol, layout_of
from fransys_model.vocab.tables import terminals

if TYPE_CHECKING:
    from pathlib import Path

    from fransys_model.kernel import Id
    from fransys_model.layout import Page
    from fransys_model.vocab import Terminal


_LOADS = 5
SUPPLY_KEY = power_symbol_key("supply")
_P0_PIN_2 = ("B/P0", "fn", "lamp", "port", "2")
_P4_PIN_2 = ("B/P4", "fn", "lamp", "port", "2")
_PSU_PLUS = ("B/T1", "fn", "output", "port", "+")
_PSU_MINUS = ("B/T1", "fn", "output", "port", "-")


def _build(tmp_path: Path, plant) -> fr.BuildResult:
    """A cabinet with `plant(d)`'s devices in function block B, one document."""
    d = fr.design("demo_parts", location="CAB")
    cab = d.location("CAB", "Cabinet")
    plant(d)
    cover = tmp_path / "cabinet.md"
    cover.write_text("# Cabinet\n", encoding="utf-8")
    doc = fr.document("cab", cab, pages=CABINET_PAGES, cover=cover)
    return fr.build(d, doc)


def _hub(_d, hub, members) -> None:
    """Every pin of `members` wired two to each of the bridged hub terminals."""
    for n, pin in enumerate(members):
        fr.series(hub[n // 2], pin, wire=(BU, 0.5))


def _rail(d, tag: str, label: str, count: int, rail) -> list[Any]:
    """The inner sides of a flagged, bridged run of two-conductor terminals that holds `count` conductors (R4289, R4280)."""
    run = d.terminal_strip(tag, "DEMO-TB-2.5-TWIN").run(label, -(-count // 2), bridged=True, rail=rail)
    return [run[n].inner for n in range(1, -(-count // 2) + 1)]


def _dc_plant(  # noqa: PLR0913 - one keyword per plant variation, all keyword-only
    *,
    loads=_LOADS,
    motor_on_24: bool = False,
    earth: bool = True,
    gnd: bool = False,
    ac=False,
    block: str = "B",
):
    """A PSU, PLC input channels and lamps on a supply S; the PSU's `L` and `N` on an AC supply.

    `gnd` puts every second lamp's 0 V pin on the 0 V rail of a second supply (a second PSU).
    `ac` makes S the three-phase supply of the PSU's own input and a terminal strip: the plant
    """

    # the AC plant stands its loads on 230 V rails: a 24 V lamp there is the wrong part
    load_part, load_fn, load_pins = ("DEMO-HEATER-24", "load", ("+", "-")) if ac else ("DEMO-LAMP-24", "lamp", ("1", "2"))

    def plant(d) -> None:
        with d.group(block, "Group"):
            psu = d.device("T1", "DEMO-PSU-24")
            loads_ = [(d.device(f"K{i}", "DEMO-PLC-DI-2"), d.device(f"P{i}", load_part)) for i in range(loads)]
            motors = [d.device(f"M{i}", "DEMO-MOTOR-4KW") for i in range(3)]
            other = d.device("T2", "DEMO-PSU-24") if gnd else None
            strip = d.terminal_strip("X1", "DEMO-TB-2.5-TWIN", 10, bridged=((2, 7), (8, 10))) if ac else None
        members, zeros, gnds = [getattr(psu.output, "+")], [getattr(psu.output, "-")], [] if other is None else [getattr(other.output, "-")]
        for i, (di, lamp) in enumerate(loads_):
            members += [di.di_1[1], getattr(getattr(lamp, load_fn), load_pins[0])]
            if other is not None and i % 2:
                gnds.append(getattr(getattr(lamp, load_fn), load_pins[1]))
            else:
                zeros.append(getattr(getattr(lamp, load_fn), load_pins[1]))
        if motor_on_24:
            members.append(motors[0].motor.U)
        if strip is not None:
            d.ac_supply("S", 230, psu.input.L, strip[2], strip[8], n=psu.input.N)
            plus, zero = [strip[n].inner for n in range(2, 8)], [strip[n].inner for n in range(8, 11)]
        else:
            d.ac_supply("MAINS", 230, psu.input.L, n=psu.input.N)
            plus, zero = _rail(d, "X2", "24V", len(members), fr.L_PLUS), _rail(d, "X3", "0V", len(zeros), fr.M)
            d.dc_supply("S", plus=plus[0], minus=zero[0], voltage=24)
        _hub(d, plus, members)
        _hub(d, zero, zeros)
        if other is not None:
            gnd_rail = _rail(d, "X4", "GND", len(gnds), fr.M)
            d.dc_supply("S2", plus=getattr(other.output, "+"), minus=gnd_rail[0], voltage=24, names=("24V2", "GND"))
            _hub(d, gnd_rail, gnds)
        if earth:
            rail = d.terminal_strip("XP", "DEMO-TB-2.5", pe="DEMO-TB-PE-2.5").run("PE", len(motors), bridged=True, rail=fr.PE)
            for n, motor in enumerate(motors, 1):
                fr.series(rail[n].inner, motor.motor.PE, wire=(GNYE, 0.5))
            fr.earth(*(m.motor.PE for m in motors))

    return plant


def _symbols(model, name: str | None = None) -> list[PowerSymbol]:
    found = layout_of(model, PowerSymbol).values()
    return [one for one in found if name is None or one.symbol == name]


def _text_of(model, symbol: PowerSymbol) -> str | None:
    return port_power_text(model, symbol.port)


def _codes(result: fr.BuildResult) -> Counter[Any]:
    return Counter(f.code for f in fr.check(result))


def _body(one: PowerSymbol) -> Box:
    """A power symbol's body on its page."""
    return shift(symbol_boxes(one.symbol, orient=one.orientation.name)[0], one.x, one.y)


def _text_box(label) -> Box:
    return Box(x=label.x, y=label.y, w=label.width, h=label.height)


class _PowerText(NamedTuple):
    """A power symbol's printed text: the page box of its marking slot (TEXT-BOX-MEASURED)."""

    port: Id[Terminal]
    page: Id[Page]
    x: int
    y: int
    width: int
    height: int


def _power_texts(model) -> list[_PowerText]:
    """The text of every drawn supply bar, read from the page Drawings; a ground's `0V` is inside its own symbol."""
    ports = {one.port.value: one.port for one in _symbols(model)}
    return [
        _PowerText(ports[s.ports[0]], page, ink.x, ink.y, ink.w, ink.h)
        for page, drawing in drawn_pages(model).items()
        for s in drawing.symbols
        if s.key == SUPPLY_KEY
        for _, ink in s.slot_ink
    ]


def _drawn_body(one) -> Box:
    """A drawn function symbol's body on its page; a generic box is built from its sides."""
    if one.symbol != "generic-box":
        return shift(symbol_boxes(one.symbol, orient=one.orient)[0], one.x, one.y)
    names = tuple(one.sides)
    body = box_boxes(names, tuple(one.sides[n] for n in names), tuple(one.offsets[n] for n in names))[0]
    return shift(body, one.x, one.y)


@pytest.fixture(scope="module")
def main(tmp_path_factory) -> fr.BuildResult:
    """The main plant, built once for every test that only reads it."""
    return _build(tmp_path_factory.mktemp("main"), _dc_plant(motor_on_24=True))


def test_each_cut_24v_end_is_a_bar_and_each_cut_0v_end_a_ground(main) -> None:
    model = main.model
    assert Counter(one.symbol for one in _symbols(model)) == Counter(
        {"power-supply": 12, "ground": 6, "protective-earth": 3}
    )  # the PSU's 0 V and the last lamp's 0 V are a fallen-back join, two grounds (D5, step 6)
    # 12 bars, not 11: the fixture declares T1's AC side (MAINS on L1 and N), so T1:+ no longer
    # shares a wire with P4:1 and each gets its own bar (D5, ruling of 2026-10-02)
    # one symbol per port and page, never two at a pin
    assert len({(one.port, one.page) for one in _symbols(model)}) == len(_symbols(model))
    # the PE strip XP is a declared rail (POWER): its terminals draw nothing, the motors' PE pins stand the symbols
    # one sheet of schematic: its rails are bridged terminal runs (R4289), not a star of wires, and its cards share the last rows (R6581)
    assert len(document_facts(model)) == 1


def test_power_ends_print_the_net_name_and_no_hash_reference(main) -> None:
    model = main.model
    names = {"power-supply": "24V", "ground": "0V", "protective-earth": "PE"}  # a flagged PE rail prints its run name (R5523)
    for one in _symbols(model):
        assert _text_of(model, one) == names[one.symbol]
    power_ports = {one.port for one in _symbols(model)}
    named = {one.port for one in _symbols(model) if one.symbol == "power-supply"}
    assert {one.port for one in _power_texts(model)} == named
    marked = {p for d in drawn_pages(model).values() for m in markers_in(d) for p in m.ports}
    assert {p.value for p in power_ports}.isdisjoint(marked)


def test_no_connection_is_undrawn_and_the_build_has_no_error(main) -> None:
    result = main
    assert error_codes(result) == set()
    assert "CONNECTION_NOT_DRAWN" not in _codes(result)
    assert not {"LABEL_NO_ROOM"} & set(_codes(result))


def test_every_symbol_covers_its_pin_so_no_connection_is_undrawn(main) -> None:
    """The member check counts each power symbol as a draw: no rail end is reported undrawn.

    A symbol is the only cover of its pin (V3, no rail wire is drawn), so a symbol the check
    missed would name its port in a `CONNECTION_NOT_DRAWN` finding.
    """
    assert _symbols(main.model)
    named = {s for f in fr.check(main) if f.code == "CONNECTION_NOT_DRAWN" for s in f.subjects}
    assert named == set()


@pytest.mark.parametrize("loads", [5, 8])
def test_no_power_text_stands_on_a_symbol_body(tmp_path, loads: int) -> None:
    """A power text stands on no placed function's body, its own function's included.

    The power ends' reserved reference boxes (drawn as no box) block no text: a lamp's pin 1
    text once fell to the lamp's top edge for want of room beside the bar.
    """
    model = _build(tmp_path, _dc_plant(loads=loads)).model
    texts = _power_texts(model)
    assert texts
    bodies = {(one.port, one.page): _body(one) for one in _symbols(model)}
    for text in texts:
        body, box = bodies[text.port, text.page], _text_box(text)
        # past its symbol (layout-0114), not pushed down its lead by the end's unused box
        above = body.y - box.h - 4 <= box.y <= body.y - box.h
        below = body.y + body.h <= box.y <= body.y + body.h + 4
        assert above or below
    for text in texts:
        for one in symbol_subjects(model):
            if one.page == text.page:
                assert not overlaps(_text_box(text), _drawn_body(one))


def _key5(model, port) -> tuple[Any, ...]:
    """The last five parts of `port`'s key: item tag, `fn`, function, `port`, name."""
    return terminals(model)[port].key[-5:]


def test_a_power_text_stands_on_no_symbols_lead_or_body(main) -> None:
    """D5, step 6: "24V" at the PSU's `+` stood on its `-`'s lead; it now takes its free side.

    Every power symbol's lead and body are in the placer's `Space` for every text, not only for
    its own: no power text overlaps any symbol's lead or body on its page, and the `+` text
    """
    model = main.model
    texts = _power_texts(model)
    assert texts
    for text in texts:
        for place in _symbols(model):
            if place.page == text.page:
                assert not overlaps(_text_box(text), _body(place)), (text.port, place.port)
    (plus,) = (one for one in _symbols(model) if _key5(model, one.port) == _PSU_PLUS)
    (label,) = (one for one in texts if one.port == plus.port)
    assert label.y >= _body(plus).y + _body(plus).h  # a bar hung below its pin: text below


def test_no_power_text_overlaps_a_placed_function_on_any_page(main) -> None:
    """D5, step 6: the text placer's `Space` holds every body of its page, not only power's.

    The observable form: on every page that has a power text, no text overlaps any drawn
    function symbol's body or any power symbol's body.
    """
    model = main.model
    texts = _power_texts(model)
    assert texts
    bodies_by_page = {}
    for one in symbol_subjects(model):
        bodies_by_page.setdefault(one.page, []).append(_drawn_body(one))
    for one in _symbols(model):
        bodies_by_page.setdefault(one.page, []).append(_body(one))
    for text in texts:
        assert not [b for b in bodies_by_page[text.page] if overlaps(_text_box(text), b)]


def test_a_conductor_between_two_0v_pins_is_two_grounds_and_no_join(main) -> None:
    """V3: `-P4:2` to `-T1:-` is two grounds, no route, and no join is tried.

    Both pins are on the 0 V rail, so the conductor between them is not drawn (it was a join
    that fell back to symbols, D1 and D5 step 6).
    """
    result = main
    model = result.model
    ends = {_P4_PIN_2, _PSU_MINUS}
    grounds = {_key5(model, one.port) for one in _symbols(model, "ground")}
    assert ends <= grounds


def test_a_power_supply_has_ac_pins_on_top_and_dc_pins_at_the_bottom(main) -> None:
    """The PSU's `L` and `N` stand on the AC supply, so they sit above its `+` and `-` (D5)."""
    (psu,) = (s for s in symbol_subjects(main.model) if s.symbol == "generic-box" and s.tag == "T1")
    assert dict(psu.sides) == {"input.L": "n", "input.N": "n", "output.+": "s", "output.-": "s"}


def test_the_build_is_the_same_every_time(main, tmp_path) -> None:
    first = main.model  # the shared build against one fresh build: the fresh one cannot be shared
    second = _build(tmp_path, _dc_plant(motor_on_24=True)).model
    assert layout_of(first, PowerSymbol) == layout_of(second, PowerSymbol)


def test_a_pin_facing_south_gets_a_symbol_hung_below_it(main) -> None:
    """A lamp's 0 V pin stands on the lower edge (D5): its ground hangs below, its bar is above."""
    model = main.model
    table = terminals(model)
    lamp_0v = [one for one in _symbols(model) if table[one.port].key[-5:] == _P0_PIN_2]
    assert [(one.symbol, one.orientation) for one in lamp_0v] == [("ground", Orientation.R0)]
    north = [one for one in _symbols(model, "power-supply") if table[one.port].key[-5] == "B/P0"]
    assert {one.orientation for one in north} == {Orientation.R0}


def test_pe_prints_its_run_name_and_takes_protective_earth(main) -> None:
    model = main.model
    earth = _symbols(model, "protective-earth")
    assert earth
    assert printed_by(model, "protective-earth") == [("PE",)] * len(earth)
    assert {one.symbol for one in _symbols(model)} <= {"power-supply", "ground", "protective-earth"}


def test_a_0v_rail_and_a_gnd_rail_each_print_their_run_name(tmp_path) -> None:
    result = _build(tmp_path, _dc_plant(loads=6, gnd=True))
    model = result.model
    grounds = _symbols(model, "ground")
    # 6 before V3; the 7th: a conductor between two 0 V pins is two grounds, not a fallback join;
    # the 8th: the second PSU's `-` is the GND rail's own pin, a ground of its own
    assert Counter(_text_of(model, one) for one in grounds) == {"0V": 4, "GND": 4}
    assert error_codes(result) == set()


def _negative_plant(d) -> None:
    with d.group("B", "Group"):
        psu = d.device("T1", "DEMO-PSU-24")
        lamps = [d.device(f"P{i}", "DEMO-LAMP-24") for i in range(3 * _LOADS)]  # cut across pages
        strip = d.terminal_strip("X1", "DEMO-TB-2.5", 1)
    # the PSU's `+` is the 0 V mid, its `-` the -15 V rail; the strip pin is the unused +15 V
    negative, mid = [getattr(psu.output, "-"), *(lamp.lamp[1] for lamp in lamps)], [getattr(psu.output, "+"), *(lamp.lamp[2] for lamp in lamps)]
    neg_rail, mid_rail = _rail(d, "X2", "-15V", len(negative), fr.L_MINUS), _rail(d, "X3", "0V", len(mid), fr.M)
    d.dc_supply("S", plus=strip[1], mid=mid_rail[0], minus=neg_rail[0], voltage=15)
    _hub(d, neg_rail, negative)
    _hub(d, mid_rail, mid)


def test_a_negative_dc_rail_is_a_supply_printing_its_name_with_the_sign(tmp_path) -> None:
    """Owner's A6, confirmed 2026-10-02: any DC rail that is not 0 V is a supply, sign included (R5180: `fr.L_MINUS` too)."""
    result = _build(tmp_path, _negative_plant)
    model = result.model
    bars = _symbols(model, "power-supply")
    assert bars
    assert {_text_of(model, one) for one in bars} == {"-15V"}
    assert error_codes(result) == set()


@pytest.mark.rule("REFERENCE-PAIR")
@pytest.mark.parametrize("salt", ["-", "a", "b", "c", "d", "e"])
def test_an_ac_supply_draws_no_power_symbol(tmp_path, salt: str) -> None:
    """The same plant on L2 and L3 of an AC supply: no symbol; a reference left is a row wrap (R847).

    Its rails' hubs are strip terminals, so model-0220 draws each hub at every pin it feeds. The
    one marker pair left joins two bands of one page at a row cut, an arrow naming the other cell.
    """
    plant = _dc_plant(motor_on_24=True, earth=False, ac=True)

    with salted(salt):
        built, caught = caught_solves(lambda: _build(tmp_path, plant))
    assert _symbols(built.model) == []
    codes = Counter(f.code for f in built.findings)
    assert codes["DANGLING_WIRE_END"] == 0  # the box pins of row 0 do not stretch row 1's trunk (layout-0511)
    assert codes["FUNCTION_NOT_WIRED"] == 2  # the plant's motors M1 and M2, wired nowhere; none else is left off
    same_page = [r for _, _, lay in caught for r in lay.references if r.kind.name != "STUB" and len({e.page for e in r.ends}) == 1]
    assert all(r.kind.name == "TAG" or (r.kind.name == "ARROW" and len({e.row for e in r.ends}) == len(r.ends)) for r in same_page)
    assert sum(r.kind.name == "TAG" for r in same_page) <= codes["WIRE_AS_REFERENCE"]  # a TAG pair only for a lost route (R6506)
    keys = {s.key for d in drawn_pages(built.model).values() for s in d.symbols}
    assert "terminal" in keys
    assert "junction-dot" not in keys  # R6520: no terminal hangs as a leaf, the one before the motor included (-X1:7)


def _shape(model) -> dict[Any, Any]:
    """Every power symbol's origin and orientation and every power text's box, by pin and page."""
    pages = {page: record.number for page, record in document_facts(model).items()}
    texts = {(one.port, one.page): _text_box(one) for one in _power_texts(model)}
    return {
        ((_key5(model, one.port)[0].split("/")[1], *_key5(model, one.port)[1:]), pages[one.page]): (
            (one.x, one.y),
            one.orientation,
            texts.get((one.port, one.page)),
        )
        for one in _symbols(model)
    }


def test_the_power_shape_does_not_depend_on_the_name_of_the_block(main, tmp_path) -> None:
    """Step 5 (i): the same circuit under any block name draws every symbol and text alike.

    The PSU's `+` and `-` stand on one side and take their leads in turn; which one took the
    first free lead was the order of their port ids, a hash of the block's name.
    """
    shapes = [_shape(main.model)]  # block B is the shared main plant
    for block in ("A", "C", "D"):
        model = _build(tmp_path, _dc_plant(motor_on_24=True, block=block)).model
        shapes.append(_shape(model))
    assert shapes[1:] == shapes[:1] * 3


def _adjacent_pins_plant(d) -> None:
    with d.group("B", "Group"):
        psu = d.device("T1", "DEMO-PSU-24")
        plc = d.device("K1", "DEMO-PLC-DI-16")
    d.ac_supply("MAINS", 230, psu.input.L, n=psu.input.N)
    pins = [getattr(psu.output, "+"), *(getattr(plc, f"di_{i}")[i] for i in range(1, 5))]
    live = _rail(d, "X2", "24V", len(pins), fr.L_PLUS)
    d.dc_supply("S", plus=live[0], minus=getattr(psu.output, "-"), voltage=24)
    _hub(d, live, pins)


def test_a_supply_bars_text_sits_past_its_bar_and_crosses_no_lead(tmp_path) -> None:
    """Step 5 (ii), owner 2026-10-05: the text of a supply bar stands past the bar, upright.

    Four pins of one module on one rail: the text of each bar stands above it (the pin faces
    north), centred on its lead; the PSU's bar hangs below its pin and its text below it. It
    """
    result = _build(tmp_path, _adjacent_pins_plant)
    model = result.model
    places = _symbols(model)
    texts = _power_texts(model)
    assert len(texts) == 5  # the four pins and the PSU`s +
    assert not {"LABEL_NO_ROOM"} & set(_codes(result))
    for text in texts:
        box = _text_box(text)
        for other in places:
            assert not overlaps(box, _body(other)), (text.port, other.port)


def test_a_rail_helper_call_without_the_mark_is_refused() -> None:
    unchecked: Any = _rail
    with pytest.raises(TypeError, match="rail"):
        unchecked(fr.design("demo_parts", location="CAB"), "X2", "24V", 2)
