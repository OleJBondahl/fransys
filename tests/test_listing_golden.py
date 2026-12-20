"""Listing goldens (LISTING-STABILITY LS1): a text rule that moves a release listing shows here.

`tests/golden/listing/` holds the demo cabinet and board, and `all_moves`, one fixture with a bar,
a tagged instance, a contact block under a head, a cross-unit wire and
"""

import json
from typing import Any

import fransys as fr
import pytest
from fransys.colours import BK
from listing_golden_cases import GOLDEN_DIR, _Open, cases

from fransys_model.derive import baseline
from fransys_model.vocab.tables import units

_NAMES = sorted(p.name for p in GOLDEN_DIR.glob("*.json"))  # the names are the golden files; the test below proves they equal the cases


@pytest.fixture(scope="module")
def golden_cases() -> dict[str, str]:
    return cases()


def test_every_golden_file_has_a_case_and_back(golden_cases: dict[str, str]) -> None:
    assert set(_NAMES) == set(golden_cases)


@pytest.mark.parametrize("name", _NAMES)
def test_the_listing_equals_its_golden(name: str, golden_cases: dict[str, str]) -> None:
    assert golden_cases[name] == (GOLDEN_DIR / name).read_text(encoding="utf-8")


def test_a_contact_block_prints_its_holders_designation(golden_cases: dict[str, str]) -> None:
    """model-0222: the block's conductor end reads `-S1:11`, the head's designation."""
    listing = json.loads(golden_cases["all_moves.C1-unit.json"])
    ends = {e for row in listing["conductors"] for e in (row["a"], row["b"])}
    assert {"-S1:11", "-S1:12"} <= ends


def test_conductor_and_net_rows_order_naturally() -> None:
    """Breaks if a row sorts on plain text: `-K10` would then precede `-K2` (OL-4b)."""
    d = fr.design("demo_parts")
    d.project(title="Listing", number="LG-3", customer="Example Co", revision=1, author="OJB")
    d.revision(1, date="2026-10-14", text="First issue", created="XX")

    @fr.unit("lg-ends", revision=1, interface_version=1, date="2026-10-14", text="first", by="AB")
    def _ends(u: Any) -> _Open:
        dc = u.dc_supply("24VDC", u.device("G1", "DEMO-PSU-24"))
        for name in ("K10", "K2"):
            fr.series(dc.plus, u.device(name, "DEMO-LAMP-24").lamp, dc.minus, wire=(BK, 0.5))
        return _Open()

    d.add(_ends, "C1", location=d.location("CAB", "Cabinet"))
    model = fr.build(d).model
    unit = next(i for i, u in units(model).items() if u.key == ("C1", "unit"))
    ends = [row["b"] for row in json.loads(baseline.dumps(baseline.listing(model, unit)))["conductors"] if "-K" in row["b"]]
    assert [e.split(":")[0] for e in ends] == ["-K2", "-K10", "-K2", "-K10"]


def test_nested_unit_and_boundary_rows_order_naturally() -> None:
    """Breaks if a row sorts on plain text: unit `u10` and boundary `-X10` would then precede `u2` and `-X2` (OL-4c)."""
    d = fr.design("demo_parts")
    d.project(title="Listing", number="LG-4", customer="Example Co", revision=1, author="OJB")
    d.revision(1, date="2026-10-14", text="First issue", created="XX")

    def _board(name: str) -> Any:
        @fr.unit(name, revision=1, interface_version=1, date="2026-10-14", text="first", by="AB")
        def _b(u: Any) -> _Open:
            pcb = u.device("A1", "DEMO-PCB-IO")
            for tag in ("X10", "X2"):
                u.device(tag, "DEMO-HSG-4F", parent=pcb, interface=True, contacts="DEMO-CRIMP-F", unused=True)
            return _Open()

        return _b

    @fr.unit("lg-host", revision=1, interface_version=1, date="2026-10-14", text="first", by="AB")
    def _host(u: Any) -> _Open:
        u.add(_board("lg-u10"), "U1")
        u.add(_board("lg-u2"), "U2")
        return _Open()

    d.add(_host, "C1", location=d.location("CAB", "Cabinet"))
    model = fr.build(d).model
    host = next(i for i, u in units(model).items() if u.key == ("C1", "unit"))
    inner = next(i for i, u in units(model).items() if u.key == ("C1", "U1", "unit"))
    assert [r["name"] for r in json.loads(baseline.dumps(baseline.listing(model, host)))["units"]] == ["lg-u2", "lg-u10"]
    assert [r["key"] for r in json.loads(baseline.dumps(baseline.listing(model, inner)))["boundary"]] == ["X2", "X10"]
