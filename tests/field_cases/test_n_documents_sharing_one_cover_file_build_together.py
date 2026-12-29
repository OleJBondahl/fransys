"""Field case: two cabinets, each printed as its own document, share one cover template file.
The bug: a document's key was its cover's file stem, so the second carried the first's id and fr.build raised MergeConflictError.
Fixed by API-FRICTION-1 F7 (RIO7), the key also holds the preset and subject, so one cover path serves any number of documents."""

import pathlib
import tempfile

import fransys as fr
from _model_build_cover import CABINET_PAGES, subject_name

from fransys_model.vocab.tables import documents


def test_two_documents_on_one_cover_path_build() -> None:
    d = fr.design("demo_parts")
    cabs = [d.location(tag, f"Cabinet {tag}") for tag in ("CA", "CB")]
    for tag, cab in zip(("CA", "CB"), cabs, strict=True):
        with d.group(f"F{tag}", "Feed"):
            fuse = d.device(f"F{tag}1", "DEMO-FUSE-DC-160", location=cab)
            twin = d.device(f"F{tag}2", "DEMO-FUSE-DC-160", location=cab)
            for pin in (1, 2):
                fr.series(fuse.element[pin], twin.element[pin], wire=("BU", 0.5))
    cover = pathlib.Path(tempfile.mkdtemp()) / "cover.md"
    cover.write_text("# cover\n", encoding="utf-8")
    docs = [fr.document(subject_name(cab), cab, pages=CABINET_PAGES, cover=cover) for cab in cabs]
    result = fr.build(d, *docs)
    assert len(documents(result.model)) == 2
