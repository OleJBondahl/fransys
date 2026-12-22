"""The far end of a connection and the marking of a pin each have one home in the model (PC-DERIVE-FOLD, R6377)."""

from types import SimpleNamespace
from typing import cast

from fransys_model.derive.overview import far_item
from fransys_model.derive.overview_conns import Conn
from fransys_model.derive.rows import OverviewLinkKind
from fransys_model.kernel import Id
from fransys_model.vocab.markings import marking_or_name
lazy from fransys_model.vocab.core import Item, Terminal


def _pin(marking: str | None) -> Terminal:
    return cast("Terminal", SimpleNamespace(name="A1", marking=marking))


def test_a_pin_is_known_by_its_marking_else_its_name():
    assert [marking_or_name(_pin(m)) for m in ("13", None, "")] == ["13", "A1", ""]


def test_the_far_item_is_the_end_away_from_the_near_one():
    x, y = Id[Item](kind="item", value="x"), Id[Item](kind="item", value="y")
    conn = Conn(x, None, y, None, OverviewLinkKind.WIRE, None, None, wire=True)
    assert (far_item(conn, x), far_item(conn, y)) == (y, x)
