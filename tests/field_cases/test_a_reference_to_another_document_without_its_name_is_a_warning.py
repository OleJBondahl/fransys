"""Field case: a cabinet contact's coil table cites a field-location block by prefix only, without naming its other document.
The bug: an unnamed reference to a page of no document in this set sends a reader nowhere, and nothing counted or warned it.
Fixed by model-0258, references_off_document counts them and REFERENCE_OFF_DOCUMENT (WARNING) names the reference and its fix."""

import tempfile
from pathlib import Path

import fransys as fr
from _expected_codes import expect_codes
from _field_designs import fc_design
from fransys.colours import BU

_WIRE = (BU, 0.5)
_CODE = "REFERENCE_OFF_DOCUMENT"


def _built(*, field_document: bool = True) -> fr.BuildResult:
    d = fc_design("Docs", location="CAB", date="2026-10-15")
    cab = d.location("CAB", "Cabinet")
    fld = d.location("FLD", "Field")
    psu = d.device("T1", "DEMO-PSU-24")
    q = d.device("Q1", "DEMO-CTR-3P-NC")
    block = d.device(None, "DEMO-CTR-BLOCK-1NO1NC", name="blk", parent=q, location=fld)
    lamp = d.device("P1", "DEMO-LAMP-24", location=fld)
    fr.series(psu.output["+"], q.coil["A1"], wire=_WIRE)
    fr.series(psu.output["-"], q.coil["A2"], wire=_WIRE)
    fr.series(psu.output["+"], q.aux["13"], wire=_WIRE)
    fr.series(q.aux["14"], lamp["1"], wire=_WIRE)
    fr.series(psu.output["-"], lamp["2"], wire=_WIRE)
    fr.series(lamp["1"], block.make["53"], wire=_WIRE)
    fr.series(block.make["54"], lamp["2"], wire=_WIRE)
    cover = Path(tempfile.mkdtemp()) / "cover.md"
    cover.write_text("# Docs\n", encoding="utf-8")
    cabinet = fr.DocumentPreset.CABINET_SCHEMATIC
    documents = [fr.document(cabinet, cab, cover=cover), *([fr.document(cabinet, fld, cover=cover)] if field_document else [])]
    return fr.build(d, *documents)


def _off(result: fr.BuildResult) -> list[fr.Finding]:
    return [f for f in fr.check(result) if f.code == _CODE]


def test_a_reference_that_names_its_location_is_not_counted() -> None:
    assert _off(_built()) == []


def test_the_same_reference_with_no_name_is_counted_and_warned() -> None:
    result = _built(field_document=False)
    expect_codes(result, "UNPRINTED_SET")
    found = _off(result)
    assert found, "the unnamed reference into the field set is warned"
    assert all(f.severity is fr.Severity.WARNING and "page" in f.message for f in found)


# TEXT_HIDES_TEXT: a falling stock of this file's builds, KI-1133 (R2647, TEXT-WIRE P0).
