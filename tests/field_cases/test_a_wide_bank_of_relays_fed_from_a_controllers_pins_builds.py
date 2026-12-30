"""Field case: a bank of relays, wider than the page and fed from one controller's pins, builds.
The bug: a hosted cell's lane was read through its host in one step, so a host that was itself hosted raised KeyError in lane_of.
Fixed by layout-0232, a hosted cell takes the lane of the first cell up its host chain that has one."""

from typing import Any, NamedTuple

import fransys as fr
from _bank_case import built_bank
from _model_build_cover import unit_document

from fransys_model.layout import Page, layout_of


# This test stays when the N=16 twin goes (SUITE-CUT-TOP15, R5618; KI-1537). Twenty relays fit one page since R7276.
def test_twenty_two_relays_fed_from_one_controller_build_and_take_several_pages() -> None:
    """The build returns, the bank takes more than one page, and it raises no ERROR finding."""
    built = built_bank(22)
    assert len(layout_of(built.model, Page)) > 1
    assert [f for f in fr.check(built) if f.severity.name == "ERROR"] == []


# R7276: the cut counted a standing row 3 G narrower than placement drew it, and the widen loop quit before reading the placed width.
def test_a_bank_of_forty_one_relays_is_drawn_inside_its_pages() -> None:
    built = built_bank(41)
    assert len(layout_of(built.model, Page)) > 1
    assert [f.code for f in fr.check(built) if f.severity.name == "ERROR"] == []


# R7071 (INK-PART-ONE-WIRE): a net split where the router lost a link had a conductor in neither half, so this sound bank was refused.
def test_a_bank_of_twenty_long_tagged_relays_accounts_every_connection() -> None:
    codes = {f.code for f in built_bank(20, "KFEEDRELAY").findings}
    assert codes & {"CONNECTION_NOT_ACCOUNTED", "DRAWING_SET_REFUSED"} == set()


class _Io(NamedTuple):
    feed: fr.TerminalStrip


# KI-569 (TEXT-IN-LOOP-T7, R1497, R5393): the chained N=10 bank routes the K2/K6/K10 fan from -X1:2; round 1 lost it to a reference pair (R7276).
def test_a_chained_bank_of_ten_routes_its_fan() -> None:
    @fr.unit("demo-bank", revision=1, interface_version=1, date="2026-01-01", text="x", by="AB")
    def bank(u: fr.Design) -> _Io:
        feed = u.terminal_strip("X1", "DEMO-TB-2.5", 8, interface=True)
        back = u.terminal_strip("X2", "DEMO-TB-2.5", 8)
        with u.group("PLC", "Controller"):
            controller = u.device("A1", None, terminals=tuple(f"CH{j:02d}-" for j in range(1, 17)), external=True)
        ends: dict[Any, Any] = {}
        for i in range(10):
            with u.group(f"R{i + 1}", f"Relay {i + 1}"):
                relay = u.device(f"K{i + 1}", "DEMO-RLY-2CO-24")
                fr.series(ends.get(("feed", i % 4), feed[1 + i % 4]), relay.coil.A1, wire=("WH", 0.75))
                fr.series(getattr(controller, f"CH{i % 16 + 1:02d}-"), relay.coil.A2, wire=("BU", 0.75))
                ends[("feed", i % 4)] = relay.coil.A1
                lamp = u.device(f"P{i + 1}", "DEMO-LAMP-24")
                fr.series(relay.co_1[14], lamp.lamp[1], wire=("WH", 0.75))
                fr.series(ends.get(("back", i % 6), back[1 + i % 6]), relay.co_1[11], wire=("WH", 0.75))
                fr.series(lamp.lamp[2], ends.get("lamp", back[7]), wire=("BU", 0.75))
                ends[("back", i % 6)], ends["lamp"] = relay.co_1[11], lamp.lamp[2]
        return _Io(feed)

    d = fr.design("demo_parts")
    d.add(bank, "U1")
    built = fr.build(d, unit_document("demo-bank"), settings=fr.settings(paper={fr.PageKind.SCHEMATIC: "A3", fr.PageKind.BLOCK_DIAGRAM: "A3"}))
    assert [f.code for f in fr.check(built) if f.code == "WIRE_AS_REFERENCE"] == []


# TEXT_HIDES_TEXT: a falling stock of this file's builds, KI-1133 (R2647, TEXT-WIRE P0).


def test_a_reference_at_a_split_pin_whose_wire_turns_at_the_dot_leaves_no_bare_wire_end() -> None:
    """Fifty-nine relays put a controller pin's wire turning at the dot beside its stub's leg: no DANGLING_WIRE_END (REF-AT-SPLIT, R5569)."""
    assert [f for f in built_bank(59).findings if f.code == "DANGLING_WIRE_END"] == []
