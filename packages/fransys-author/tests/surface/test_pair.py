"""`fr.pair(a, cable, b)` joins two ends pin for pin, and fails by name on a wrong use."""

from decimal import Decimal
from typing import TYPE_CHECKING, Any

import fransys as fr
import pytest
from author_catalogue import _ORIGIN, _library, _part
from fransys_author import AuthorError
from fransys_author.surface import design
from series_parts import core_ends, pair_library
from test_does_not_lines import has_does_not

from fransys_model.kernel import make_id
from fransys_model.vocab import CableProductFacet, PartCategory

if TYPE_CHECKING:
    from fransys_author.surface import Design

    from fransys_model.kernel import Draft

STRIP, CABLE, CABLE_PE, SENSOR = "DEMO-TB-2.5", "DEMO-CBL-3X0.34", "TEST-CBL-4", "DEMO-SENSOR-2W"


def _parts() -> tuple[Design, Any, Any, Any]:
    d = design(pair_library(), location="C1")
    return d, d.terminal_strip("X8", STRIP), d.cable("W3", CABLE), d.device("B1", SENSOR)


def test_core_i_joins_pin_i_to_pin_i() -> None:
    d, x8, w3, b1 = _parts()
    fr.pair(x8[1:3], w3, b1.sig)
    pins = b1.sig.terminals
    assert core_ends(d) == {
        1: frozenset((x8[1].outer.id, pins[0].id)),
        2: frozenset((x8[2].outer.id, pins[1].id)),
    }


def test_a_tuple_of_terminals_is_an_end() -> None:
    d, x8, w3, b1 = _parts()
    fr.pair((x8[1], x8[3]), w3, b1.sig)
    assert len(core_ends(d)) == 2


def test_the_gnye_core_is_left_spare_with_no_pe_end() -> None:
    d = design(pair_library(), location="C1")
    x8, b1 = d.terminal_strip("X8", STRIP), d.device("B1", SENSOR)
    fr.pair(x8[1:3], d.cable("W3", CABLE_PE), b1.sig)
    assert sorted(core_ends(d)) == [1, 2]


def test_a_middle_that_is_not_a_cable_raises() -> None:
    _, x8, _w3, b1 = _parts()
    with pytest.raises(AuthorError, match=r"takes a cable in the middle.*d\.cable"):
        fr.pair(x8[1:3], b1, b1.sig)


def test_unequal_pin_counts_raise_naming_both_ends() -> None:
    _, x8, w3, b1 = _parts()
    with pytest.raises(AuthorError, match=r"leaves with 3 .* takes 2"):
        fr.pair(x8[1:4], w3, b1.sig)


@pytest.mark.parametrize("bad", ["strip", "device"])
def test_a_strip_or_a_device_as_an_end_raises(bad: str) -> None:
    _, x8, w3, b1 = _parts()
    end = {"strip": x8, "device": b1}[bad]
    with pytest.raises(AuthorError, match=r"takes terminals, a function or pins.*x8\[1:3\]"):
        fr.pair(end, w3, b1.sig)


def test_pair_has_a_does_not_line() -> None:
    _parts()
    assert has_does_not(fr.pair.__doc__)


def _bare_cable_library() -> Draft:
    """The pair library plus a cable part whose core table is empty."""
    draft = pair_library()
    lib = _library(draft, "test-bare")
    cable = _part(
        draft, lib, manufacturer="TestCo", mpn="TEST-CBL-BARE",
        category=PartCategory.CABLE, letter="W",
    )  # fmt: skip
    key = (*cable.key, "cable_product")
    facet = CableProductFacet(
        id=make_id(CableProductFacet, key),
        key=key,
        subject=cable.id,
        core_colours=(),
        cross_section_mm2=Decimal("1.5"),
        shielded=False,
    )
    draft.add(facet, origin=_ORIGIN)
    return draft


def test_a_cable_with_no_core_table_raises_naming_the_fix() -> None:
    """No core table means no cores to join: the refusal is the cable's, as for `fr.series`."""
    d = design(_bare_cable_library(), location="C1")
    x8, b1 = d.terminal_strip("X8", STRIP), d.device("B1", SENSOR)
    with pytest.raises(AuthorError, match=r"W3 has 0 free cores for 2 poles: use a cable"):
        fr.pair(x8[1:3], d.cable("W3", "TEST-CBL-BARE"), b1.sig)


@pytest.mark.parametrize(
    ("mpn", "fn", "ends"),
    [
        pytest.param(SENSOR, "sig", lambda x8, f: (x8[1:3], (f[1], f[2])), id="tuple-second-end"),
        pytest.param(SENSOR, "sig", lambda x8, f: (x8[1:3], f.terminals[:2]), id="part-of-a-function"),
        pytest.param(SENSOR, "sig", lambda x8, f: ((f[1], f[2]), x8[1:3]), id="tuple-first-end"),
        pytest.param("DEMO-LAMP-24", "lamp", lambda x8, f: (x8[1:3], f), id="sided-function-does-not-flip"),
    ],
)
def test_pair_joins_pin_for_pin_whichever_end_is_a_tuple_a_slice_or_a_sided_function(mpn: str, fn: str, ends: Any) -> None:
    d = design(pair_library(), location="C1")
    x8, w3, f = d.terminal_strip("X8", STRIP), d.cable("W3", CABLE), getattr(d.device("B1", mpn), fn)
    first, second = ends(x8, f)
    fr.pair(first, w3, second)
    pins = f.terminals
    assert core_ends(d) == {1: frozenset((x8[1].outer.id, pins[0].id)), 2: frozenset((x8[2].outer.id, pins[1].id))}


def test_pair_refuses_a_tuple_of_pins_from_two_devices() -> None:
    d, x8, w3, b1 = _parts()
    b2 = d.device("B2", SENSOR)
    with pytest.raises(AuthorError, match="holds the pins of one device"):
        fr.pair(x8[1:3], w3, (b1.sig[1], b2.sig[2]))


def test_pair_refuses_two_pe_pins_on_one_side_naming_them() -> None:
    d = design(pair_library(), location="C1")
    pe, x8 = d.terminal_strip("PE", "DEMO-TB-PE-2.5", 2), d.terminal_strip("X8", STRIP)
    with pytest.raises(AuthorError, match=r"2 PE pins .* on one side: pair one PE end; wire the other with fr\.earth"):
        fr.pair(pe[1:3], d.cable("W3", CABLE_PE), x8[1:3])


def test_pair_refuses_a_pe_end_on_a_cable_with_no_gnye_core() -> None:
    d = design(pair_library(), location="C1")
    a, b = (d.terminal_strip(tag, "DEMO-TB-PE-2.5", 1) for tag in ("PA", "PB"))
    with pytest.raises(
        AuthorError,
        match=r"W3 has no GNYE core for the PE end of the first element: use a cable with a GNYE core, or connect PE with fr\.earth",
    ):
        fr.pair((a[1],), d.cable("W3", CABLE), (b[1],))
