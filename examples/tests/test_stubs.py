"""Stub check (gap G18): the end of the cable `-W3` at the switch `+EXT-K1` shows on a cabinet page.

The cable `-W3` runs from the controller's port `-U1-C1-X1` to the port on the switch `+EXT-K1`.
The cabinet page that carries the wires of `-W3` writes one stub per core (layout deep dive D10):
the cable, an arrow, the far end and the far pin, `-W3 ← +EXT-K1:1` to `-W3 ← +EXT-K1:8`. Each
stub ends one of the line's conductors, so each names its far pin.

The check reads `pump-cabinet-v1.14.typ`, the Typst source the cabinet PDF is compiled from, in the intermediates
directory of the `built` fixture: the PDF compresses its page content, while the `.typ` embeds each
layout page's SVG verbatim, so the stub text is plain text there. Pages are split at `#pagebreak()`.
The stubs' page is found by its sheet title (the page's bookmark lists its functions, here
`Pump 1 (cont.), Pump 2 (cont.), WAGO PLC, Incoming supply (cont.)`), which must name `WAGO PLC`, not by a
page number, so a page added or moved before it does not break the check.
"""

import re
from pathlib import Path

import fransys as fr
import pytest

STUB_TEXTS = tuple(f"-W3 ← +EXT-K1:{pin}" for pin in range(1, 9))
STUB_TITLE = re.compile(
    r'#heading\(level: 1, outlined: false, bookmarked: true, "\d+: [^"]*\bWAGO PLC\b[^"]*"'
)  # the page's bookmark: its functions, comma separated (the title block shows a range since main)
PAGE_BREAK = "#pagebreak()"


def stub_pages(typ_text: str, stub: str) -> list[int]:
    """The page numbers (1-based chunks between `#pagebreak()`) holding `stub`, once per copy."""
    pages = typ_text.split(PAGE_BREAK)
    return [
        n for n, page in enumerate(pages, start=1) for _ in range(page.count(f">{stub}</text>"))
    ]


def assert_stubs_present(typ_text: str) -> None:
    """Assert each stub is there once, and its page's sheet title names `WAGO PLC`."""
    for stub in STUB_TEXTS:
        found = stub_pages(typ_text, stub)
        assert len(found) == 1, f"stub {stub!r} is on pages {found}, not once on one"
        assert STUB_TITLE.search(typ_text.split(PAGE_BREAK)[found[0] - 1]), (
            f"the page {found[0]} of stub {stub!r} is not a sheet titled with 'WAGO PLC'"
        )
    written = re.findall(r">(-W3 ← [^<]*)</text>", typ_text)
    assert sorted(written) == list(STUB_TEXTS), f"the `-W3` stubs written are {written}"


def test_stubs_show_on_the_cabinet_wago_plc_page(
    built: tuple[fr.BuildResult, Path, Path],
) -> None:
    """G18: the eight stubs of `-W3` from `+EXT-K1` are on the cabinet page titled `WAGO PLC`."""
    _, _, intermediates = built
    assert_stubs_present((intermediates / "pump-cabinet-v1.14.typ").read_text(encoding="utf-8"))


@pytest.mark.parametrize("stub", STUB_TEXTS)
def test_stub_check_fails_when_a_stub_loses_its_far_pin(
    built: tuple[fr.BuildResult, Path, Path], stub: str
) -> None:
    """Can-fail proof: the same check raises on a copy of the real text with one pin missing."""
    _, _, intermediates = built
    real_text = (intermediates / "pump-cabinet-v1.14.typ").read_text(encoding="utf-8")
    assert stub in real_text
    with pytest.raises(AssertionError):
        assert_stubs_present(real_text.replace(stub, "-W3 ← +EXT-K1"))


def test_stub_check_fails_when_the_stubs_are_not_on_the_wago_plc_page(
    built: tuple[fr.BuildResult, Path, Path],
) -> None:
    """Can-fail proof: the same check raises when the sheet title is not `WAGO PLC`."""
    _, _, intermediates = built
    real_text = (intermediates / "pump-cabinet-v1.14.typ").read_text(encoding="utf-8")
    assert STUB_TITLE.search(real_text)
    with pytest.raises(AssertionError):
        assert_stubs_present(real_text.replace("WAGO PLC", "OTHER"))
