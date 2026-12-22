"""Every code only the core emits has its `CodeInfo` in `fransys_el.FINDING_CODES` (layout-0358)."""

import re
from pathlib import Path
from typing import get_args

import pytest
from fransys_el import FINDING_CODES

import fransys_layout.core as core_pkg
from fransys_model.kernel import Severity

_CORE_ONLY = [
    "REFERENCE_UNPLACED",
    "REFERENCE_STOOD_BLOCKED",
    "CONNECTION_NOT_ACCOUNTED",  # CORE-ACCOUNT (R2650): the core says it after its last round
    "LABEL_NO_ROOM",
    "OUTLINE_NO_ROOM",
    "OUTLINE_SPLIT",
    "KEEP_TOGETHER_SPLIT",
    "ALIGN_DROPPED",
    "CARD_OVERFULL",
    "PAGE_OVERFLOW",
    "FILL_UNDER_MIN",
    "HEAD_OFF_LEGS",
    "NO_CELL",
    "LANE_WIRE_DROPPED",
    "NO_BLOCK",
    "BLOCK_NOT_PLACED",
    "WIDER_THAN_PAGE",
    "WIRE_MEETS_NODE",
    "TAG_ACROSS_BODY",  # REFERENCE-PAIR (el-0081, R812): the core says it, el registers the row
]
_EL_ONLY = [
    "UNKNOWN_SYMBOL_KEY",  # el emits it where it picks the key (el-0039)
    "DRAWING_SET_REFUSED",  # el emits it beside the ERROR that refused a set (R3155)
    "PLACEMENT_PROBLEM",  # el raises it from a ProblemError or a failed set (el-0051)
    "SYMBOL_TERMINAL_MISSING",  # el raises it from a PortMissingError (decision 0018)
    "OVERLAP",  # DRAWING-INVARIANTS: el emits it over the finished drawings
    "OUT_OF_PAGE",
    "WHERE_TEXT_FAR",
    "TERMINAL_BLOCK_OFF_PAGE",  # TPC C0 (KI-647): el counts a terminal conductor end drawn on a page without the terminal
    "TEXT_HIDES_TEXT",
    "WIRE_OVER_REFERENCE",  # MARKER-FREE-SIDE: el counts what meets a marker box
    "NOT_SERIES_PARALLEL",  # el emits it for a non-series-parallel region of derive.series_parallel (0364)
    "CONNECTION_NOT_DRAWN",  # DRAWN-NETLIST (el-0052): el checks the finished drawings
    "DANGLING_WIRE_END",  # DRAWN-NETLIST (el-0086): a wire end that meets nothing
    "DRAWING_SHORTS_NODES",
    "INK_WITHOUT_CONDUCTOR",  # CONDUCTOR-INK (CP-S2c-2): el reads the drawn ink against the conductors of the model
    "CONNECTION_DRAWN_TWICE",
    "WIRE_NOT_ORTHOGONAL",
    "MISSING_JUNCTION_DOT",
    "POWER_SYMBOL_NOT_JOINED",
    "POWER_SYMBOL_WRONG_KIND",
    "RAIL_IDENTITY_SHARED",
    "PRINTED_TEXT_WRONG",
    "REFERENCE_NOT_READABLE",
    "DOT_ON_CROSSING",
    "WIRE_OVER_TERMINAL_TIP",
    "HARNESS_WIRE_MISMATCH",  # PROOF-S5 (el-0122): el compares the cable block with the harness-wire rows
    "DRAWN_READ_INCOMPLETE",  # el-0137: el reports a set the drawn-page checks did not read
]


def test_the_core_only_codes_are_registered_here():
    assert sorted(info.code for info in FINDING_CODES) == sorted([*_CORE_ONLY, *_EL_ONLY])


def test_every_core_only_code_appears_in_the_core_source():
    text = "".join(p.read_text() for p in Path(core_pkg.__file__).parent.glob("*.py"))
    for code in _CORE_ONLY:
        assert re.search(rf"\b{code}\b", text), code


def test_every_code_the_core_can_emit_is_registered_for_the_mapper():
    """`kernel_findings` refuses an unregistered code, so each `FindingCode` needs a row."""
    from fransys_layout import FINDING_CODES as LAYOUT_CODES
    from fransys_layout.core.values import FindingCode

    held = {info.code for info in (*LAYOUT_CODES, *FINDING_CODES)}
    assert sorted(set(get_args(FindingCode)) - held) == []


def test_a_net_function_lane_wire_set_page_or_print_left_out_is_an_error():
    """The five codes of a dropped drawing item and eight defect codes are all 0 on the seven builds and field cases: ERROR (L1, R582; L1b, R700).
    A drawn short, a trunk through a body and a page overflow are 0 on all seven builds too (el-0052, R452; layout-0394, R492; CUT-TALL step 1).
    """
    from fransys_model.vocab import FINDING_CODES as MODEL_CODES

    wanted = {
        "NODE_NOT_DRAWN",
        "FUNCTION_NOT_DRAWN",
        "LANE_WIRE_DROPPED",
        "SET_WITHOUT_PAGE",
        "UNPRINTED_SET",
        "NO_BLOCK",
        "DRAWING_SHORTS_NODES",
        "PAGE_OVERFLOW",
    }
    wanted |= {
        "CONNECTION_DRAWN_TWICE",
        "WIRE_NOT_ORTHOGONAL",
        "MISSING_JUNCTION_DOT",
        "WIDER_THAN_PAGE",
        "DRAWN_READ_INCOMPLETE",
        "INK_WITHOUT_CONDUCTOR",
        "CONNECTION_NOT_ACCOUNTED",
    }
    from fransys_layout import FINDING_CODES as LAYOUT_CODES

    held = {info.code: info.severity for info in (*MODEL_CODES, *LAYOUT_CODES, *FINDING_CODES)}
    assert {code: held[code] for code in wanted} == dict.fromkeys(wanted, Severity.ERROR)


def test_a_card_spill_is_an_info_because_tag_pairs_join_it() -> None:
    """CARD_OVERFULL states a spill joined by tag pairs and loses no fact (R1154)."""
    info = next(i for i in FINDING_CODES if i.code == "CARD_OVERFULL")
    assert info.severity is Severity.INFO


def test_a_shared_name_fix_names_the_bond_the_names_and_the_units():
    """RC4: RAIL_IDENTITY_SHARED names a bond or different names, never a unit tag (a rail prints none) or a fuse."""
    fix = next(i for i in FINDING_CODES if i.code == "RAIL_IDENTITY_SHARED").fix
    assert fix == "No call clears this: bond the nets, or give the rails or nets different names."


def test_an_unplaced_marker_fix_names_the_field_case_action():
    """R5068: REFERENCE_UNPLACED is a Fransys defect, so its fix is a field case."""
    fix = next(i for i in FINDING_CODES if i.code == "REFERENCE_UNPLACED").fix
    assert fix == ("No call clears this: send this finding as a field case; Fransys found no room for this reference on page N.")


@pytest.mark.private_input
@pytest.mark.internal_source
def test_a_correctness_code_is_an_error_but_text_hides_text():
    """R3126 Q-RM3 b: a code is ERROR once its stock is 0; only TEXT_HIDES_TEXT (stock 2) stays WARNING."""
    import tomllib

    from fransys._codes import BY_CODE

    classes = tomllib.loads((Path(__file__).parents[3] / "internal" / "finding_classes.toml").read_text())
    warned = {code for code in classes["correctness"] if code in BY_CODE and BY_CODE[code].severity is Severity.WARNING}
    assert warned == {"TEXT_HIDES_TEXT"}
