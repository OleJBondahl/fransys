"""Field case: a cabinet's plug is moved from one header of a nested board to the other and released again.
The bug: the listing held no mate, so the change list did not name the move. Fixed by R7462."""

from dataclasses import replace
from typing import Any, NamedTuple
lazy from pathlib import Path

import fransys as fr
import pytest
from _model_build_cover import unit_document

from fransys_model.derive import baseline
from fransys_model.vocab.tables import units


class _Board(NamedTuple):
    J1: fr.Device
    J2: fr.Device


class _Open(NamedTuple):
    pass


@fr.unit("moved-board", revision=1, interface_version=1, date="2026-01-01", text="first", by="AB")
def _board(u: fr.Design) -> _Board:
    return _Board(u.device("J1", "DEMO-HSG-4M", interface=True), u.device("J2", "DEMO-HSG-4M", interface=True))


def _cabinet(revision: int, header: str) -> Any:
    def cab(u: fr.Design) -> _Open:
        fr.mate(u.device("X1", "DEMO-HSG-4F"), getattr(u.add(_board, "A1"), header))
        return _Open()

    return fr.unit("moved-cab", revision=revision, interface_version=1, date="2026-02-02", text="Plug", by="AB")(cab)


def _build(revision: int, header: str) -> fr.BuildResult:
    d = fr.design("demo_parts")
    handle = d.add(_cabinet(revision, header), "U1")
    return fr.build(d, unit_document(handle))


def _board_build() -> fr.BuildResult:
    d = fr.design("demo_parts")
    handle = d.add(_board, "A1")
    return fr.build(d, unit_document(handle))


def test_a_moved_plug_is_in_the_next_revisions_change_list(tmp_path: Path) -> None:
    first = _build(1, "J1")
    fr.release(_board_build(), tmp_path, unit="moved-board")
    fr.release(first, tmp_path, unit="moved-cab")
    changes = fr.diff(_build(2, "J2"), tmp_path, unit="moved-cab")
    assert all(text in changes for text in ("## Mates", "J1", "J2")), changes


@pytest.mark.parametrize(
    ("stored_version", "stored_rules"), [(23, baseline.ListingRules(mates=False)), (14, baseline.ListingRules(own_root_designation=False))]
)
def test_an_older_listing_of_the_same_design_is_compared_without_mates(stored_version: int, stored_rules: baseline.ListingRules) -> None:
    """Version 23 stored no mate; before the mates were dropped a listing stored them."""
    model = _build(1, "J1").model
    cab = next(i for i, u in units(model).items() if u.key == ("U1", "unit"))
    listing = baseline.listing(model, cab, stored_rules)
    listing = replace(listing, mates=tuple(replace(row, a="-X9:x1") for row in listing.mates))
    stored = baseline.dumps(listing).replace('"listing_version":28', f'"listing_version":{stored_version}')
    status = baseline.listing_status(stored, model, cab, "0.29.0")
    assert (status.state, status.sections) == ("rules_moved", ())


def test_a_release_that_stored_no_mate_is_the_same_design_to_diff_and_release(tmp_path: Path) -> None:
    result = _build(1, "J1")
    fr.release(_board_build(), tmp_path, unit="moved-board")
    folder = fr.release(result, tmp_path, unit="moved-cab")
    stored = folder / "baseline" / "listing.json"
    listing = replace(baseline.loads(stored.read_text(encoding="utf-8")), mates=())
    stored.write_text(baseline.dumps(listing).replace('"listing_version":28', '"listing_version":23'), encoding="utf-8")
    assert "## Mates" not in fr.diff(result, tmp_path, unit="moved-cab")
    assert fr.release(result, tmp_path, unit="moved-cab") == folder
