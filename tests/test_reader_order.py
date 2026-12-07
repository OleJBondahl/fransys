"""The canary and the rename test: every list an engineer reads prints in natural order.

Engineering shape: one invented design whose every tag family holds the members 1, 2, 10 and 11,
declared out of order: relays, contactors, lamps, terminal strips, cables,
"""

import csv
import io
import json
import re
from typing import TYPE_CHECKING, Any, NamedTuple

import fransys as fr
import pypdfium2
import pytest
from _expected_codes import expect_codes
from fransys.colours import BK, GNYE, RD

from electrical_symbols import LIBRARY
from fransys_layout import lay_out_overview
from fransys_model.derive import signal_lens

if TYPE_CHECKING:
    from pathlib import Path

_NS = (10, 1, 11, 2)
_NATURAL = ["1", "2", "10", "11"]
_TAG = re.compile(r"[-+=]([A-Z]+)(\d+)(?![0-9])")
_ITEM_ID = re.compile(r"item:[0-9a-f]{32}")
_CSVS = (
    "bom",
    "cables",
    "designations",
    "plc",
    "wires",
    "terminals",
)
_SHARED = ("BOM",)
_NOT_LISTS = ("Cover", "Contents", "schematic")
_PAGES = {
    # C1 is a location document: it draws no cable, so it has no cable list page (pdf-0042)
    "C1.pdf": ("Cover", "schematic", "Terminal list", *_SHARED),
    "v1.1.pdf": ("Cover", "schematic", "Cable list", *_SHARED),
}


class _Io(NamedTuple):
    J1: fr.Fn


class _Page(NamedTuple):
    """One PDF page: its text in stream order, and its glyphs sorted by position."""

    text: str
    runs: tuple[tuple[float, float, str], ...]


class _Run(NamedTuple):
    """One build of the canary and everything it wrote, read back as text and bytes."""

    result: fr.BuildResult
    files: dict[str, bytes]
    pdfs: dict[str, tuple[_Page, ...]]
    netlists: dict[str, str]
    svgs: dict[str, str]


def _board(salt: str):
    @fr.unit(
        "demo-canary-board",
        revision=1,
        interface_version=1,
        date="2026-10-08",
        text="First",
        by="AB",
        title="Board",
        number="B-1",
    )
    def board(u: fr.Design) -> _Io:
        pcb = u.device("A1", "DEMO-PCB-IO", name=f"{salt}pcb")
        j1 = u.device("X1", "DEMO-CONN-4P-MIXED", parent=pcb, interface=True, name=f"{salt}j1")
        fr.series(j1["2"], j1["10"], wire=(BK, 0.5))
        return _Io(j1.x1)

    return board


def _loom(d: fr.Design, cabinet: fr.Location, n: int, salt: str) -> None:
    j1 = d.device(f"S{n}", "DEMO-CONN-2P", location=cabinet, name=f"{salt}wj1-{n}")
    j2 = d.device(f"T{n}", "DEMO-CONN-2P", location=cabinet, name=f"{salt}wj2-{n}")
    cable = d.cable(f"W{n}", "DEMO-CBL-4G1.5", location=cabinet, name=f"{salt}w{n}")
    cable.core(1, j1[1], j2[1])


def _circuit(d: fr.Design, strips: dict[int, fr.TerminalStrip], n: int, salt: str) -> None:
    cabinet = d.location("C1", "")
    k = d.device(f"K{n}", "DEMO-RLY-2CO-24", location=cabinet, name=f"{salt}k{n}")
    q = d.device(f"Q{n}", "DEMO-CTR-3P-NC", location=cabinet, name=f"{salt}q{n}")
    h = d.device(f"H{n}", "DEMO-LAMP-24", location=d.location(f"L{n}", ""), name=f"{salt}h{n}")
    fr.series(strips[1][1 if n in (1, 2) else 5].inner, q.coil["A1"], wire=(RD, 0.75))
    fr.series(q.coil["A2"], k.coil["A1"], wire=(RD, 0.75))
    fr.series(k.coil["A2"], strips[2][n].inner, wire=(BK, 0.75))
    fr.series(q.aux_nc["21"], k.co_2["21"], wire=(RD, 0.75))
    fr.series(q.aux["13"], k.co_1["11"], wire=(RD, 0.75))
    fr.series(q.main["1"], strips[10][n].inner, wire=(RD, 0.75))
    fr.series(k.co_1["14"], h[1], wire=(RD, 0.75))
    fr.series(h[2], strips[2][n].inner, wire=(BK, 0.75))
    fr.series(q.aux["14"], strips[1][n + 1].inner, wire=(RD, 0.75))
    fr.series(q.aux_nc["22"], strips[11][n].inner, wire=(RD, 0.75))
    with d.group(f"F{n}", f"Loom {n}"):
        _loom(d, cabinet, n, salt)


def _design(salt: str) -> tuple[fr.Design, fr.Location]:
    d, cabinet, _rest = _design_and_rest(salt)
    return d, cabinet


def _other_documents(rest: tuple[Any, ...], cover: Path) -> tuple[fr.Draft, ...]:
    """A document for each location and board unit beside the cabinet (UNPRINTED_SET)."""
    return tuple(
        fr.document(
            fr.DocumentPreset.CABINET_SCHEMATIC,
            subject,
            cover=cover,
        )
        for subject in rest
    )


def _design_and_rest(salt: str) -> tuple[fr.Design, fr.Location, tuple[Any, ...]]:
    d = fr.design("demo_parts")
    d.project(title="Canary", number="CAN-1", customer="Demo Co", revision=1, author="d")
    d.revision(1, date="2026-10-08", text="First", created="XX")
    places = {n: d.location(f"L{n}", f"Place {n}") for n in _NS}
    cabinet = d.location("C1", "Cabinet")
    strips = {
        n: d.terminal_strip(f"X{n}", "DEMO-TB-2.5-TWIN", 12, location=cabinet, name=f"{salt}x{n}") for n in _NS
    }  # one part, so the BOM keeps one tag run
    board = _board(salt)
    boards = {n: d.add(board, f"U{n}", name=f"{salt}u{n}") for n in _NS}
    d.unused(*(boards[n].J1 for n in _NS[2:]))  # the units the link leaves open
    link = d.cable("W9", "DEMO-CBL-4G1.5", location=cabinet, name=f"{salt}w9")
    link.core(1, boards[_NS[0]].J1["1"], boards[_NS[1]].J1["1"])  # the system level holds a line
    b1 = d.device("B1", None, external=True, pins=("10", "1", "11", "2"), location=cabinet, name=f"{salt}box")
    # layout-0218: a box with nothing connected is drawn nowhere; a lamp across pins 1 and 2
    # keeps B1 drawn
    lamp = d.device("P1", "DEMO-LAMP-24", location=cabinet, name=f"{salt}p1")
    fr.series(b1["1"], lamp.lamp["1"], wire=(BK, 0.5))
    fr.series(lamp.lamp["2"], b1["2"], wire=(BK, 0.5))
    for n in _NS:
        _circuit(d, strips, n, salt)
    return d, cabinet, (*places.values(), *boards.values())


def _page(page: pypdfium2.PdfPage) -> _Page:
    """A page's text in stream order, and its glyphs sorted by position (the picture).

    Glyphs, not pdfium's text runs: two overlapping blocks drawn in another order chunk into other
    runs, while every glyph stays where it is.
    """
    text = page.get_textpage()
    glyphs = (
        (round(left), round(bottom), text.get_text_range(i, 1))
        for i in range(text.count_chars())
        for left, bottom, _, _ in [text.get_charbox(i)]
        if text.get_text_range(i, 1).strip()  # pdfium's spaces and line ends are its own
    )
    return _Page(text.get_text_range(), tuple(sorted(glyphs)))


def _pdf_pages(path: Path) -> tuple[_Page, ...]:
    document = pypdfium2.PdfDocument(path)
    try:
        return tuple(_page(page) for page in document)
    finally:
        document.close()


def _run(salt: str, root: Path) -> _Run:
    d, cabinet, rest = _design_and_rest(salt)
    covers = {stem: root / f"{stem}.md" for stem in ("cabinet", "system")}
    for stem, cover in covers.items():
        cover.write_text(f"# {stem}\n", encoding="utf-8")
    cabinet_doc = fr.document(fr.DocumentPreset.CABINET_SCHEMATIC, cabinet, cover=covers["cabinet"])
    system_doc = fr.document(fr.DocumentPreset.SYSTEM, None, cover=covers["system"])
    others = _other_documents(rest, covers["cabinet"])
    result = fr.build(d, cabinet_doc, system_doc, *others)
    out, inter = root / "out", root / "inter"
    fr.write(result, out_dir=out, intermediates=inter)
    exports = sorted(path for path in out.rglob("*") if path.is_file() and "units" not in path.relative_to(out).parts)  # the system set only
    return _Run(
        result=result,
        files={p.name: p.read_bytes() for p in exports if p.suffix != ".pdf"},
        pdfs={p.name: _pdf_pages(p) for p in exports if p.suffix == ".pdf"},
        netlists={p.name: p.read_text() for p in sorted(inter.glob("netlist-*.net"))},
        svgs={p.name: p.read_text() for p in sorted(inter.glob("*.svg"))},
    )


@pytest.fixture(scope="module")
def first(tmp_path_factory: pytest.TempPathFactory) -> _Run:
    """The canary under its first keys."""
    return _run("a-", tmp_path_factory.mktemp("first"))


@pytest.fixture(scope="module")
def second(tmp_path_factory: pytest.TempPathFactory) -> _Run:
    """The canary under a second salt of every `name=` key, so every Id changes."""
    return _run("b-", tmp_path_factory.mktemp("second"))


def _file(run: _Run, suffix: str) -> bytes:
    (name,) = (n for n in run.files if n.endswith((f"-{suffix}", f"-{suffix}.csv")))
    return run.files[name]


def _pdf(run: _Run, name: str) -> tuple[_Page, ...]:
    (found,) = (n for n in run.pdfs if n.endswith(name))
    return run.pdfs[found]


def _out_of_order(text: str) -> dict[str, list[int]]:
    """Each tag family whose members first appear in `text` in another order than ascending."""
    seen: dict[str, list[int]] = {}
    for family, number in _TAG.findall(text):
        run = seen.setdefault(family, [])
        if int(number) not in run:
            run.append(int(number))
    return {family: run for family, run in seen.items() if run != sorted(run)}


def _natural(items: list[str]) -> bool:
    return items == sorted(items, key=fr.derive.natural_key)


_LIST_TITLES = {t for titles in _PAGES.values() for t in titles} - {"schematic"}


def _title(page: str) -> str:
    """The page's list title; any other title (a schematic page's own) groups as "schematic".

    The title block is a drawn SVG: its values come before its label run, and pdfium may break a
    busy page into one line per character, so the head is read with no whitespace.
    """
    head = re.sub(r"\s+", "", page).partition("CustomerAuthor")[0]
    return next(
        (t for t in sorted(_LIST_TITLES, key=len, reverse=True) if t.replace(" ", "") in head),
        "schematic",
    )


def _by_title(pages: tuple[_Page, ...]) -> dict[str, list[_Page]]:
    """A PDF's pages grouped by page title, pages in order."""
    titled: dict[str, list[_Page]] = {}
    for page in pages:
        titled.setdefault(_title(page.text), []).append(page)
    return titled


def _text(pages: list[_Page]) -> str:
    return "\n".join(page.text for page in pages)


def _rows(run: _Run, suffix: str) -> list[dict[str, str]]:
    return list(csv.DictReader(io.StringIO(_file(run, suffix).decode())))


# ---- O1: the canary -------------------------------------------------------------------------


def _params(cases: list[tuple[Any, ...]]) -> list[Any]:
    """Each case as a param, its id the case joined by dashes."""
    return [
        pytest.param(
            *case,
            id="-".join(map(str, case)),
        )
        for case in cases
    ]


@pytest.mark.parametrize(
    "name",
    _params(
        [(name,) for name in _CSVS],
    ),
)
def test_each_csv_prints_its_tags_in_natural_order(first: _Run, name: str) -> None:
    text = _file(first, name).decode()
    if name.startswith("connectors"):  # the Ends column names wherever a wire goes (L18)
        text = "\n".join(line.rsplit(",", 1)[0] for line in text.splitlines())
    assert _out_of_order(text) == {}


def test_a_terminals_far_ends_print_in_natural_order(first: _Run) -> None:
    (hub,) = (row for row in _rows(first, "terminals") if row["designation"].startswith("-X1:") and row["index"] == "1")
    ends = hub["side_a"].split("; ")
    assert ends == [f"+C1-Q{n}:A1" for n in (1, 2)]  # a point takes two conductors (R1266): the hub is two hubs of two


@pytest.mark.parametrize(
    ("pdf", "title"),
    _params(
        [(pdf, title) for pdf, titles in _PAGES.items() for title in titles if title not in _NOT_LISTS],
    ),
)
def test_each_pdf_list_prints_its_tags_in_natural_order(first: _Run, pdf: str, title: str) -> None:
    assert _out_of_order(_text(_by_title(_pdf(first, pdf))[title])) == {}


def test_the_loom_groups_run_in_natural_order_on_their_page(first: _Run) -> None:
    pages = _pdf(first, "C1.pdf")
    (title,) = {m.group(0) for page in pages if (m := re.search(r"Loom \d+(?:, Loom \d+)+", page.text))}
    assert title.split(", ") == [f"Loom {n}" for n in (1, 2, 10, 11)]


def test_the_generic_box_draws_its_ports_left_to_right_in_natural_order(first: _Run) -> None:
    (svg,) = (s for s in first.svgs.values() if ">-B1<" in s)
    texts = re.findall(r'<text[^>]* x="([\d.]+)" y="([\d.]+)"[^>]*>([^<]*)</text>', svg)
    label_y = next(float(y) for _, y, text in texts if text == "-B1")
    near = sorted((float(x), float(y), text) for x, y, text in texts if text in _NATURAL and abs(float(y) - label_y) < 5)
    assert [text for _, _, text in near] == _NATURAL


def _overview(run: _Run) -> dict[Any, Any]:
    html = _file(run, "overview.html").decode()
    found = re.search(r'id="overview-data">(.*?)</script>', html, re.DOTALL)
    assert found is not None
    return json.loads(found.group(1))


def test_the_overview_lists_its_items_by_natural_designation(first: _Run) -> None:
    labels = [item["label"] for item in _overview(first)["items"]]
    keys = [fr.derive.natural_key(label) for label in labels]
    assert len(labels) > len(_NS)
    assert keys == sorted(keys)


def _designation(model: fr.Model, subject) -> str:
    if subject.kind == "port":
        return fr.derive.port_designation(model, subject)
    return fr.derive.item_designation(model, subject)


@pytest.mark.parametrize("code", ["FUNCTION_HALF_CONNECTED", "ITEM_WITHOUT_PART"])
def test_findings_of_one_code_list_by_natural_designation(first: _Run, variants: tuple[fr.BuildResult, fr.BuildResult], code: str) -> None:
    # FUNCTION_HALF_CONNECTED is an ERROR (R703.1): the canary holds none, the variant raises it.
    result = variants[0] if code == "FUNCTION_HALF_CONNECTED" else first.result
    found = [f for f in result.findings if f.code == code]
    printed = [_designation(result.model, f.subjects[0]) for f in found]
    assert len(printed) >= len(_NS)
    assert _natural(printed)


# ---- O2: the rename test --------------------------------------------------------------------


def test_the_rename_changes_the_id_of_every_keyed_item(first: _Run, second: _Run) -> None:
    def keyed(run: _Run) -> set[Any]:
        return {f.subjects[0] for f in run.result.findings if f.code == "ITEM_WITHOUT_PART"}

    assert len(keyed(first)) == len(_NS)
    assert keyed(first).isdisjoint(keyed(second))


def test_the_rename_changes_no_file_name(first: _Run, second: _Run) -> None:
    assert sorted(first.files) == sorted(second.files)
    assert sorted(first.pdfs) == sorted(second.pdfs)


@pytest.mark.parametrize(
    "name",
    _params(
        [(name,) for name in _CSVS],
    ),
)
def test_a_rename_leaves_each_csv_byte_identical(first: _Run, second: _Run, name: str) -> None:
    assert _file(first, name) == _file(second, name)


def test_a_rename_leaves_the_overview_page_byte_identical(first: _Run, second: _Run) -> None:
    """A10: the page holds no Id, so a change of every Id changes no byte of it."""
    page = _file(first, "overview.html")
    assert not _ITEM_ID.search(page.decode())
    assert page == _file(second, "overview.html")


@pytest.mark.parametrize(
    ("pdf", "title"),
    _params(
        [(pdf, title) for pdf, titles in _PAGES.items() for title in titles],
    ),
)
def test_a_rename_leaves_each_pdf_page_text_identical(first: _Run, second: _Run, pdf: str, title: str) -> None:
    a, b = _by_title(_pdf(first, pdf)), _by_title(_pdf(second, pdf))
    if title == "schematic":  # the draw order changes bytes, not the picture: compare positions
        assert [page.runs for page in a[title]] == [page.runs for page in b[title]]
    else:
        assert [page.text for page in a[title]] == [page.text for page in b[title]]


def test_a_rename_leaves_each_netlist_identical(first: _Run, second: _Run) -> None:
    stamp = re.compile(r'\(tstamps "[0-9a-f-]{36}"\)')  # a component's stamp is its item id's uuid, which a rename moves
    assert {n: stamp.sub("", t) for n, t in first.netlists.items()} == {n: stamp.sub("", t) for n, t in second.netlists.items()}


def _overview_shapes(run: _Run) -> tuple[list[str], list[str]]:
    """Every overview box rectangle with its tabs, and every line's points, without any Id."""
    views = lay_out_overview(run.result.model, LIBRARY)[0].views
    boxes = [(b.x, b.y, b.width, b.height, tuple((t.x, t.y, t.text_width) for t in b.tabs)) for v in views for b in v.boxes]
    lines = [(tuple((p.x, p.y) for p in ln.points), ln.text_x, ln.text_y) for v in views for ln in v.lines]
    return sorted(map(repr, boxes)), sorted(map(repr, lines))


def test_a_rename_leaves_the_overview_positions_identical(first: _Run, second: _Run) -> None:
    """A10: the overview engine's boxes, tabs and lines do not read an Id's spelling."""
    shapes = _overview_shapes(first)
    assert shapes[0], "the canary system level holds boxes"
    assert shapes[1], "the canary's top-level cable is a line of the system level"
    assert shapes == _overview_shapes(second)


# ---- FT3: finding messages survive a rename -------------------------------------------------

_ANY_ID = re.compile(r"\b[a-z_]+:[0-9a-f]{32}\b")
_SUBJECT_KEY = re.compile(r"^(  subject: \S+:\d+) \(.*\)$", re.MULTILINE)
_VARIANT_CODES = {
    "PE_NOT_GNYE",
    "GNYE_NOT_PE_UNDECLARED",
    "STRIP_WITHOUT_TAG",
    "ITEM_WITHOUT_PART",
    "FUNCTION_HALF_CONNECTED",
}


def _variant(salt: str) -> fr.BuildResult:
    """The canary plus the smallest additions that raise the ERROR and part-conformance codes.

    A single wire on a PE net coloured RD (`PE_NOT_GNYE`), a GNYE wire on a non-PE net
    (`GNYE_NOT_PE`) and one floating strip with no terminals (`STRIP_WITHOUT_TAG`). The canary
    """
    d, cabinet = _design(salt)
    motors = [d.device(f"M{c}", "DEMO-MOTOR-4KW", location=cabinet, name=f"{salt}m{c}") for c in "ABCD"]
    fr.earth(motors[0]["PE"], motors[1]["PE"])
    fr.series(motors[0]["PE"], motors[1]["PE"], wire=(RD, 2.5))
    fr.series(motors[2]["PE"], motors[3]["PE"], wire=(GNYE, 2.5))
    d.terminal_strip(None, "DEMO-TB-2.5", location=cabinet, name=f"{salt}bare")
    for n in _NS:  # a lamp pair joined at pin 1 only: each lamp is open at pin 2 (FUNCTION_HALF_CONNECTED)
        pair = [d.device(f"{c}{n}", "DEMO-LAMP-24", location=cabinet, name=f"{salt}{c.lower()}{n}") for c in "EG"]
        fr.series(pair[0][1], pair[1][1], wire=(BK, 0.75))
    return fr.build(d)


def _plain(message: str) -> str:
    """A described message without the authoring key and the Id order of its subject lines.

    `describe` appends `file:line (key)` per subject, in `Id` order: the line stays, sorted; the
    key is the subject line's own and not message text (FT1).
    """
    head, *subjects = message.split("\n")
    return "\n".join([head, *sorted(_SUBJECT_KEY.sub(r"\1", line) for line in subjects)])


def _messages(result: fr.BuildResult) -> list[tuple[str, str]]:
    """Every `fr.check` finding as (code, message), in finding order."""
    return [(f.code, _plain(f.message)) for f in fr.check(result)]


@pytest.fixture(scope="module")
def variants() -> tuple[fr.BuildResult, fr.BuildResult]:
    return _variant("a-"), _variant("b-")


def test_the_variant_raises_each_code_the_message_test_needs(
    variants: tuple[fr.BuildResult, fr.BuildResult],
) -> None:
    for result in variants:
        expect_codes(result, *sorted(_VARIANT_CODES))


def test_a_rename_leaves_every_finding_message_identical(
    first: _Run,
    second: _Run,
    variants: tuple[fr.BuildResult, fr.BuildResult],
) -> None:
    """FT1, FT3: a message names a thing as the drawings print it, so no key shows in it."""
    pairs = [(_messages(first.result), _messages(second.result)), tuple(map(_messages, variants))]
    for a, b in pairs:
        assert a, "the design raises findings"
        assert a == b
        assert not any(_ANY_ID.search(message) for _, message in a)


# ---- model-0259: a function-block tag is a key too ------------------------------------------


class _Rack(NamedTuple):
    """A unit with no boundary device to hand back."""


@fr.unit("demo-plc-rack", revision=1, interface_version=1, date="2026-10-15", text="First", by="AB")
def _plc_rack(u: fr.Design) -> _Rack:
    """A rack with two mixed modules: DI 1 and DO 1 of each share the channel number 1."""
    rack = u.device("A1", "DEMO-PCB-IO", name="rack")
    for n in (1, 2):
        u.device(f"A{n + 1}", "DEMO-PLC-DIO-1", parent=rack, name=f"m{n}", position=n)
    return _Rack()


def _plc_exports(tag: str, root: Path) -> tuple[str, str]:
    """plc.csv and the Wago XML text of the rack under block `tag`, the tag replaced by `@`."""
    d = fr.design("demo_parts")
    d.add(_plc_rack, tag)
    out = root / tag
    written = [p for p in fr.write(fr.build(d), out) if "units" not in p.relative_to(out).parts]
    (csv_path,) = (p for p in written if p.name.endswith("plc.csv"))
    (xml_path,) = (p for p in written if p.suffix == ".xml" and "wago" in p.name)
    return (
        csv_path.read_text(encoding="utf-8").replace(tag, "@"),
        xml_path.read_text(encoding="utf-8").replace(tag, "@"),
    )


def test_a_block_tag_rename_leaves_the_plc_list_and_the_wago_xml_identical(
    tmp_path: Path,
) -> None:
    """A tie between DI 1 and DO 1 breaks on the part's names, not on an id that hashes the tag."""
    runs = [_plc_exports(tag, tmp_path) for tag in ("AA", "ZZ", "M7", "B1")]
    assert all(run[0] and run[1] for run in runs)
    assert all(run == runs[0] for run in runs)


@fr.unit("demo-plc-rack-b", revision=1, interface_version=1, date="2026-10-15", text="First", by="AB")
def _plc_rack_b(u: fr.Design) -> _Rack:
    """A second rack, of one input-only module, so the two racks print differently."""
    rack = u.device("A2", "DEMO-PCB-IO", name="rack")
    u.device("A3", "DEMO-PLC-DI-2", parent=rack, name="m", position=1)
    return _Rack()


def _two_rack_exports(tags: tuple[str, str], root: Path) -> dict[str, str]:
    """plc.csv and each Wago XML of two racks in blocks `tags`, by file name, block n as `@n`."""
    d = fr.design("demo_parts")
    d.add(_plc_rack, tags[0])
    d.add(_plc_rack_b, tags[1])
    out = root / "-".join(tags)
    written = [p for p in fr.write(fr.build(d), out) if "units" not in p.relative_to(out).parts]
    found: dict[str, str] = {}
    for path in written:
        if path.name.endswith("plc.csv") or (path.suffix == ".xml" and "wago" in path.name):
            name, text = path.name, path.read_text(encoding="utf-8")
            for n, tag in enumerate(tags):
                name, text = name.replace(tag, f"@{n}"), text.replace(tag, f"@{n}")
            found[name] = text
    return found


def _two_rack_lens(tags: tuple[str, str]) -> list[str]:
    """The Signals lens's module designations of two racks in blocks `tags`, block n as `@n`."""
    d = fr.design("demo_parts")
    d.add(_plc_rack, tags[0])
    d.add(_plc_rack_b, tags[1])
    printed = []
    for module in signal_lens(fr.build(d).model):
        text = module.designation
        for n, tag in enumerate(tags):
            text = text.replace(tag, f"@{n}")
        printed.append(text)
    return printed


def test_a_block_tag_rename_never_reorders_racks_in_two_blocks(tmp_path: Path) -> None:
    """Racks order by their own tag, not by the block prefix that a rename moves (model-0259).

    The overview's Signals lens orders its racks the same way as the PLC list and the Wago XML.
    """
    tag_pairs = (("AA", "BB"), ("ZZ", "BB"), ("M7", "C1"))
    runs = [_two_rack_exports(tags, tmp_path) for tags in tag_pairs]
    assert all(len(run) >= 2 for run in runs)
    assert all(run == runs[0] for run in runs)
    lenses = [_two_rack_lens(tags) for tags in tag_pairs]
    assert len(lenses[0]) == 3
    assert all(lens == lenses[0] for lens in lenses)


@fr.unit("demo-plc-mixed", revision=1, interface_version=1, date="2026-10-15", text="First", by="AB")
def _plc_mixed(u: fr.Design) -> _Rack:
    """A rack with one module whose part declares do_2, di_10, di_2, do_1, di_1 in that order."""
    rack = u.device("A1", "DEMO-PCB-IO", name="rack")
    u.device("A2", "DEMO-PLC-DIO-MIXED", parent=rack, name="m", position=1)
    return _Rack()


def test_a_mixed_modules_channels_list_in_natural_order_of_the_part_function_names(
    tmp_path: Path,
) -> None:
    """di_2 comes before di_10 and di_1 before do_1, whatever the part declares (model-0259)."""
    d = fr.design("demo_parts")
    d.add(_plc_mixed, "AA")
    written = [p for p in fr.write(fr.build(d), tmp_path) if "units" not in p.relative_to(tmp_path).parts]
    (csv_path,) = (p for p in written if p.name.endswith("plc.csv"))
    rows = csv_path.read_text(encoding="utf-8").splitlines()[1:]
    assert [row.split(",")[0].split(":")[1] for row in rows] == ["I1", "O1", "I2", "O2", "I10"]
