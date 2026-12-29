"""`fr.document` takes what `d.add` returned: one unit instance of a release added twice (R363).

Each placement writes its own PDF, named with its tag (model-0361).
"""

from typing import NamedTuple
lazy from pathlib import Path

import fransys as fr
import pytest
from _factory import built
from _model_build_cover import CABINET_PAGES, subject_name

from fransys_model.derive import document_unit
from fransys_model.vocab.tables import documents


class _Io(NamedTuple):
    X1: fr.Device


@fr.unit("demo-io-board", revision=1, interface_version=1, date="2026-02-02", text="First", by="XX")
def _board(u: fr.Design) -> _Io:
    return _Io(u.device("X1", "DEMO-CONN-2P", interface=True, unused=True))


def test_each_instance_of_one_release_gets_its_own_document(tmp_path: Path) -> None:
    cover = tmp_path / "c.md"
    cover.write_text("# Cover\n", encoding="utf-8")
    d = fr.design("demo_parts")
    first, second = d.add(_board, "U1"), d.add(_board, "U2")
    preset = CABINET_PAGES
    result = built(d, *(fr.document(tag, one, pages=preset, cover=cover) for tag, one in (("U1", first), ("U2", second))))
    units = {document_unit(result.model, doc) for doc in documents(result.model)}
    assert len(units) == 2
    assert None not in units
    assert "DOCUMENT_UNIT_UNRESOLVED" not in {f.code for f in result.findings}


def test_a_result_that_d_add_did_not_return_is_refused(tmp_path: Path) -> None:
    cover = tmp_path / "c.md"
    cover.write_text("# Cover\n", encoding="utf-8")
    with pytest.raises(TypeError, match=r"what `d\.add` returned"):
        fr.document(subject_name(("not a unit",)), ("not a unit",), pages=CABINET_PAGES, cover=cover)


def _two_placements(tmp_path: Path) -> tuple[fr.BuildResult, Path]:
    cover = tmp_path / "c.md"
    cover.write_text("# Cover\n", encoding="utf-8")
    d = fr.design("demo_parts")
    first, second = d.add(_board, "U1"), d.add(_board, "U2")
    preset = CABINET_PAGES
    return built(d, *(fr.document(tag, one, pages=preset, cover=cover) for tag, one in (("U1", first), ("U2", second)))), tmp_path / "out"


def test_two_placements_of_one_release_write_pdfs_named_as_declared(tmp_path: Path) -> None:
    result, out = _two_placements(tmp_path)
    names = {p.name for p in fr.write(result, out) if p.suffix == ".pdf"}
    assert names == {"U1.pdf", "U2.pdf"}
