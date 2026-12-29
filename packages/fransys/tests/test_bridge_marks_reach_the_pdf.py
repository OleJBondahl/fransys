"""A bridged run's Bridge marks reach the written PDF as render's images (pdf-0049, render-0021).

The facade hands `fransys_render.bridge_pieces(LIBRARY)` to `fransys_pdf.source`; without it a
terminal list with a bridged run would raise. A unit whose strip is bridged through the public
"""

from typing import Any, NamedTuple
lazy from pathlib import Path

import fransys as fr
from _factory import built
from _model_build_cover import CABINET_PAGES


class _Io(NamedTuple):
    X4: Any


@fr.unit(
    "demo-feed",
    revision=1,
    interface_version=1,
    date="2026-01-01",
    text="first",
    by="AB",
    title="Feed",
    number="N-1",
)
def _feed(d: Any) -> _Io:
    x4 = d.terminal_strip("X4", "DEMO-TB-2.5", 6, bridged=(2, 6))
    with d.group("DRV", "Drives"):
        s1 = d.device("S1", "DEMO-PB-NC")
        fr.series(x4[2].inner, s1.sw.A, wire=("RD", 0.75))
        fr.series(x4[1].inner, s1.sw.B, wire=("RD", 0.75))
    return _Io(x4)


def test_a_bridged_strip_writes_its_marks_as_placed_images(tmp_path: Path) -> None:
    d = fr.design("demo_parts")
    d.add(_feed, "U1")
    cover = tmp_path / "cover.md"
    cover.write_text("# cover\n", encoding="utf-8")
    result = built(d, fr.document("demo-feed", "demo-feed", pages=CABINET_PAGES, cover=cover))
    work = tmp_path / "work"
    work.mkdir()
    written = fr.write(result, tmp_path / "out", intermediates=work)
    source = "".join(p.read_text(encoding="utf-8") for p in work.glob("*.typ"))
    assert 'width=\\"3mm\\" height=\\"1mm\\"' in source  # render's lane line, placed
    assert 'width=\\"2mm\\" height=\\"1mm\\"' in source  # and its tick
    assert "line(start" not in source
    assert any(path.suffix == ".pdf" for path in written)
