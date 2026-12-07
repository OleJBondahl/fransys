"""`fransys_author.surface.added_unit` names the unit instance `d.add` built (R363, R633)."""

from typing import NamedTuple

import fransys_parts
import pytest
from fransys_author import AuthorError
from fransys_author.surface import Design, Device, added_unit, design, unit


class _Io(NamedTuple):
    X1: Device


@unit("demo-io-board", revision=1, interface_version=1, date="2026-02-02", text="First", by="XX")
def _board(u: Design) -> _Io:
    return _Io(u.device("X1", "DEMO-CONN-2P", interface=True))


def test_each_added_instance_names_its_own_unit_and_a_stranger_none() -> None:
    d = design(fransys_parts.load("demo_parts"))
    first, second = d.add(_board, "U1"), d.add(_board, "U2")
    assert added_unit(first) is not None
    assert added_unit(first) != added_unit(second)
    assert added_unit(_Io(first.X1)) is None


def test_a_parent_handle_in_a_unit_child_is_refused() -> None:
    """PD4: a unit child has its own places, so the parent's place is undeclared there."""
    d = design(fransys_parts.load("demo_parts"))
    cabinet = d.location("CAB", "Cabinet")

    @unit("demo-placed-board", revision=1, interface_version=1, date="2026-02-02", text="First", by="XX")
    def _placed(u: Design) -> _Io:
        return _Io(u.device("X1", "DEMO-CONN-2P", interface=True, location=cabinet))

    with pytest.raises(AuthorError, match=r"no location \+CAB in this design"):
        d.add(_placed, "U1")
