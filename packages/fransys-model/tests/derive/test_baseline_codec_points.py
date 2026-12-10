"""The listing codec writes a boundary row's rating and operating in the kernel's canonical form and reads them back."""

import pytest

from fransys_model.derive.baseline_codec import dumps, loads
from fransys_model.derive.rows_baseline import BaselineBoundary, BaselineConductor, BaselineUnit, Listing
from fransys_model.elecdef import At, Current, Range, Rating, Role, Unit
from fransys_model.kernel import SchemaVersionError
from fransys_model.vocab.operating import Operating


def _listing(rating: Rating | None, operating: Operating | None) -> Listing:
    unit = BaselineUnit(name="u", version=1, revision=1, interface="i")
    row = BaselineBoundary(designation="X1", ports=("1",), rating=rating, operating=operating)
    return Listing(unit=unit, items=(), units=(), boundary=(row,), conductors=(), mates=(), nets=())


def test_a_rating_and_an_operating_round_trip() -> None:
    rating = Rating(voltage=(Range(Role.RATED, nom=Unit.V(250), at=At(Current.AC)),))
    operating = Operating(fault_current=(Range(Role.RATED, max=Unit.A(800), at=At(Current.DC)),), fault_time_constant=Unit.MS(5))
    listing = _listing(rating, operating)
    text = dumps(listing)
    assert '"listing_version":17' in text
    assert loads(text) == listing
    assert dumps(loads(text)) == text


def test_a_stored_version_2_listing_is_refused_with_the_fix() -> None:
    text = dumps(_listing(None, None)).replace('"listing_version":17', '"listing_version":2')
    with pytest.raises(SchemaVersionError, match=r"fr\.release"):
        loads(text)


def test_a_stored_older_listing_is_read() -> None:
    """Old-revision round trip (model-0442, 0443): a version-6 to 16 listing reads back as the version-17 one (R4295, R4418, R4581, R4760, R4815)."""
    listing = _listing(None, None)
    assert loads(dumps(listing).replace('"listing_version":17', '"listing_version":6')) == listing
    assert loads(dumps(listing).replace('"listing_version":17', '"listing_version":7')) == listing
    assert loads(dumps(listing).replace('"listing_version":17', '"listing_version":8')) == listing
    assert loads(dumps(listing).replace('"listing_version":17', '"listing_version":9')) == listing
    assert loads(dumps(listing).replace('"listing_version":17', '"listing_version":10')) == listing
    assert loads(dumps(listing).replace('"listing_version":17', '"listing_version":11')) == listing
    assert loads(dumps(listing).replace('"listing_version":17', '"listing_version":12')) == listing
    assert loads(dumps(listing).replace('"listing_version":17', '"listing_version":13')) == listing
    assert loads(dumps(listing).replace('"listing_version":17', '"listing_version":14')) == listing
    assert loads(dumps(listing).replace('"listing_version":17', '"listing_version":15')) == listing
    assert loads(dumps(listing).replace('"listing_version":17', '"listing_version":16')) == listing


def _conductor_listing() -> Listing:
    unit = BaselineUnit(name="u", version=1, revision=1, interface="i")
    wire = BaselineConductor(kind="wire", a="a", b="b", carrier=None, colour="BU", cross_section_mm2="1.5", length_mm=None, label=None)
    return Listing(unit=unit, items=(), units=(), boundary=(), conductors=(wire,), mates=(), nets=())


def test_a_v16_listing_reads_its_gauge_mm2_key_and_v17_reads_cross_section_mm2() -> None:
    """The one versioned read (R4815): version 16 and older store the cross-section as `gauge_mm2`."""
    listing = _conductor_listing()
    text = dumps(listing)
    assert '"cross_section_mm2":"1.5"' in text
    assert loads(text) == listing
    old = text.replace('"listing_version":17', '"listing_version":16').replace('"cross_section_mm2"', '"gauge_mm2"')
    assert loads(old) == listing
    with pytest.raises(KeyError):
        loads(text.replace('"listing_version":17', '"listing_version":16'))
