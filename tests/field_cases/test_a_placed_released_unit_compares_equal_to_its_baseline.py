"""Field case: a released unit nested in a parent that places it (place=) or names supplies on its terminal strip.
The bug: the parent's placement node, supply nets and jumper wires moved the unit's compared rows, so `fr.verify` gave BASELINE_DIFFERS.
Fixed by model-0476 (R2635-R2638): the nested comparison keeps what the unit authored; the standalone bytes do not move."""

import hashlib
from typing import NamedTuple

import fransys as fr
import pytest
from _model_build_cover import unit_document
from fransys.colours import RD

from fransys_model.derive import baseline
from fransys_model.vocab.tables import units


class _Io(NamedTuple):
    feed: fr.TerminalStrip


@fr.unit("demo-leaf", revision=1, interface_version=1, date="2026-01-01", text="first", by="AB")
def _leaf(d: fr.Design) -> _Io:
    door = d.location("DOOR", "")
    x1, s1 = d.device("X1", "DEMO-CONN-2P", interface=True, unused=True), d.device("S1", "DEMO-CONN-2P", location=door)
    fr.series(x1.x1.terminals[0], s1.x1.terminals[0], wire=(RD, 0.5))
    return _Io(d.terminal_strip("X2", "DEMO-TB-2.5", 4, interface=True))


@pytest.mark.parametrize(
    ("place", "supply", "jumper"), [("BR", False, False), (None, False, False), (None, True, False), ("BR", True, False), (None, False, True)]
)
def test_a_placed_released_unit_compares_equal_to_its_baseline(place: str | None, tmp_path, *, supply: bool, jumper: bool) -> None:
    """The standalone listing keeps its bytes, and the nested unit's own listing is those bytes, placed, supplied, jumpered or not."""
    alone = fr.design("demo_parts")
    alone.add(_leaf, "U1")
    fr.release(fr.build(alone, unit_document("demo-leaf"), releases=tmp_path), tmp_path, unit="demo-leaf")
    listing = (tmp_path / "demo-leaf/1.1/baseline/listing.json").read_bytes()
    # re-recorded at listing_version 28 (R7558): the version number and the link rows
    assert hashlib.sha256(listing).hexdigest() == "ec926851511fa9f36243fa02668b88acca2eac9c3550fcf2bec8d80321dded9b"
    d = fr.design("demo_parts")
    feed = d.add(_leaf, "U1", location=d.location(place, "") if place else None).feed
    if supply:
        d.ac_supply("400V", 230, feed[1], feed[2], feed[3], n=feed[4], names=("L1", "L2", "L3", "N"))
    if jumper:
        fr.series(feed[1], feed[2], wire=(RD, 0.5))
    built = fr.build(d, unit_document("demo-leaf"), releases=tmp_path)
    nested = next(iter(units(built.model)))
    assert baseline.dumps(baseline.listing(built.model, nested)).encode() == listing
    assert "BASELINE_DIFFERS" not in [f.code for f in fr.verify(built, tmp_path)]
