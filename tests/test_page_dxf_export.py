"""DXF-BLOCKS (R7469): `[export] page_dxf` writes each page as a DXF with one block per drawn shape."""

import io
import os
import subprocess
import sys
import xml.etree.ElementTree as ET
from collections import Counter
from pathlib import Path

import ezdxf
import fransys as fr
import pytest
from _factory import built
from ezdxf import recover
from fransys_dxf import page_dxf
from release_folders_fixture import build_board, release_board
from test_build_drawings import _skid_drafts

pytestmark = pytest.mark.rule("DXF-BLOCKS")

_NS = "{http://www.w3.org/2000/svg}"
_CAP = 0.729

# every case the writer knows that no example build draws: nested and translated groups, fills, a muted and tinted symbol,
# bold, a turned text, an arc each way, a full circle, dashes, two tag lines and a wire's mark
_PEN = 'stroke="#000" stroke-width="0.25"'
_FONT = 'font-size="3" font-family="DejaVu Sans" stroke="none"'
_PAGE = f"""<svg xmlns="http://www.w3.org/2000/svg"><g transform="translate(5 5)">
<g id="o" class="outline" fill="none" {_PEN}><polyline points="0,0 40,0 40,40 0,0" stroke-dasharray="1.25 0.625" stroke-width="0.25"/></g>
<g id="d" class="device" transform="translate(10 10)"><title>K</title><g fill="none" stroke="grey">
<circle cx="0" cy="0" r="1" fill="#000" stroke-width="0.25"/><polygon points="0,0 2,0 2,2" fill="#ffeecc" stroke-width="0.5"/>
<path d="M 0 0 A 2 2 0 0 1 4 0" stroke-width="0.25"/><path d="M 0 0 A 2 2 0 0 0 4 0" stroke-width="0.25"/>
<path d="M -1 0 A 1 1 0 0 1 1 0 A 1 1 0 0 1 -1 0" stroke-width="0.25"/><g><line x1="0" y1="0" x2="0" y2="4" stroke-width="0.25"/></g>
<text x="1" y="5" text-anchor="middle" fill="grey" font-weight="bold" {_FONT}>M</text>
<text x="2" y="6" textLength="4" text-anchor="start" {_FONT}>13</text></g></g>
<g id="m" class="wire-marking" transform="translate(30 30)"><g fill="none" stroke="#000">
<text x="0" y="0" textLength="4" transform="rotate(-90 0 0)" text-anchor="end" {_FONT}>W1</text></g></g>
<g id="w" class="wire" fill="none" {_PEN}><polyline points="0,0 9,0" stroke-width="0.25"/></g>
<text class="TAG" data-owner="d" x="3" y="3" {_FONT}>-K1</text><text class="TAG" data-owner="d" x="3" y="7" {_FONT}>24 V</text>
<text class="TAG" data-owner="strip" x="20" y="3" textLength="6" {_FONT}>-X1</text></g></svg>"""


def _skid_pages() -> dict[str, str]:
    pages = dict(built(*_skid_drafts()).page_svgs)
    assert pages
    return pages


def _doc(svg: str):
    doc, auditor = recover.read(io.BytesIO(page_dxf(svg, _CAP)))
    assert auditor.errors == []
    return doc


def _root(svg: str):
    return ET.fromstring(svg)  # noqa: S314 - this build's own output


def _spot(x: float, y: float) -> tuple[float, float]:
    return round(round(x, 4), 2) + 0.0, round(round(y, 4), 2) + 0.0


def _walk(element, at=(0.0, 0.0)):
    for child in element:
        tag = child.tag.removeprefix(_NS)
        if tag == "g":
            x, y = child.get("transform", "translate(0 0)")[10:-1].split()
            yield from _walk(child, (at[0] + float(x), at[1] + float(y)))
        elif tag != "title":
            yield tag, child, at


def _ends(e, at):
    """The two ends of an SVG text's baseline in DXF space, rounded as the writer rounds it: the start first."""
    x, y, turn = round(at[0] + float(e.get("x")), 4), round(-(at[1] + float(e.get("y"))), 4), bool(e.get("transform"))
    length = float(e.get("textLength", 0))
    before = {"middle": length / 2, "end": length}.get(e.get("text-anchor"), 0)
    start = (x, round(y - before, 4)) if turn else (round(x - before, 4), y)
    return tuple(_spot(start[0], start[1] + d) if turn else _spot(start[0] + d, start[1]) for d in (0, length))


def _svg_texts(svg: str):
    return Counter(("".join(e.itertext()), _ends(e, at), 90 if e.get("transform") else 0) for tag, e, at in _walk(_root(svg)) if tag == "text")


def _dxf_entities(doc):
    """The page as loose entities: every insert exploded, its attributes kept."""
    for entity in doc.modelspace():
        if entity.dxftype() != "INSERT":
            yield entity
            continue
        yield from (e for e in entity.virtual_entities() if e.dxftype() != "ATTDEF")
        yield from entity.attribs


def _dxf_texts(doc):
    texts = [(e, e.get_placement()) for e in _dxf_entities(doc) if e.dxftype() in {"TEXT", "ATTRIB"}]
    return Counter((e.dxf.text, tuple(_spot(p.x, p.y) for p in (one, two or one)), round(e.dxf.rotation) % 360) for e, (_, one, two) in texts)


def _pairs(tag: str, e):
    match tag:
        case "line":
            return [(e.get("x1"), e.get("y1")), (e.get("x2"), e.get("y2"))]
        case "polyline" | "polygon":
            return [pair.split(",") for pair in e.get("points").split()]
        case "path":
            words = e.get("d").split()
            return [words[1:3], *(words[i + 6 : i + 8] for i in range(3, len(words), 8))]
    return [(e.get("cx"), e.get("cy"))] if tag == "circle" else []


def _svg_points(svg: str):
    return {_spot(at[0] + float(x), -(at[1] + float(y))) for tag, e, at in _walk(_root(svg)) for x, y in _pairs(tag, e)}


def _dxf_points(doc):
    ends = {"LINE": lambda e: (e.dxf.start, e.dxf.end), "LWPOLYLINE": lambda e: e.get_points("xy"), "CIRCLE": lambda e: (e.dxf.center,)}
    return {_spot(p[0], p[1]) for e in _dxf_entities(doc) if e.dxftype() in ends for p in ends[e.dxftype()](e)}


def _symbol_groups(svg: str) -> int:
    return sum(
        1
        for g in _root(svg).iter(f"{_NS}g")
        if g.get("id") and g.get("class") not in {"wire", "outline"} and any(t != "text" for t, _, _ in _walk(g))
    )


@pytest.mark.parametrize("name", ["synthetic", "skid"])
def test_the_dxf_holds_every_text_point_and_symbol_of_the_page(name: str) -> None:
    for svg in [_PAGE] if name == "synthetic" else _skid_pages().values():
        doc = _doc(svg)
        assert _dxf_texts(doc) == _svg_texts(svg)
        assert _svg_points(svg) - _dxf_points(doc) == set()
        assert len(doc.modelspace().query("INSERT")) == _symbol_groups(svg)


def test_equal_shapes_share_one_block() -> None:
    pages = _skid_pages()
    inserts = [i for svg in pages.values() for i in _doc(svg).modelspace().query("INSERT")]
    blocks = {(i.dxf.name) for i in inserts}
    assert len(blocks) < len(inserts)
    assert {name.rpartition("-")[0] for name in blocks} >= {"device", "junction"}


def test_a_page_is_the_same_bytes_in_every_process() -> None:
    run = [sys.executable, "-c", "import sys, fransys_dxf as d; sys.stdout.buffer.write(d.page_dxf(sys.stdin.read(), 1.0))"]
    made = {subprocess.run(run, input=_PAGE.encode(), env={**os.environ, "PYTHONHASHSEED": s}, capture_output=True, check=True).stdout for s in "14"}  # noqa: S603
    assert len(made) == 1


def test_a_symbols_lines_are_its_attributes_and_the_rest_stays_text() -> None:
    doc = _doc(_PAGE)
    (insert,) = doc.modelspace().query("INSERT")
    assert [(a.dxf.tag, a.dxf.text) for a in insert.attribs] == [("TAG", "-K1"), ("TAG2", "24 V"), ("S1", "13")]
    assert [d.dxf.tag for d in doc.blocks.get(insert.dxf.name).query("ATTDEF")] == ["TAG", "TAG2", "S1"]
    loose = {(t.dxf.text, t.dxf.layer) for t in doc.modelspace().query("TEXT")}
    assert loose == {("W1", "TEXTS"), ("-X1", "TEXTS")}
    assert {e.dxf.layer for e in doc.modelspace() if e.dxftype() == "LWPOLYLINE"} == {"FRAMES", "WIRES"}


def test_pens_fills_and_arcs_are_the_pages() -> None:
    doc = _doc(_PAGE)
    block = doc.blocks.get(doc.modelspace().query("INSERT")[0].dxf.name)
    over, under, ring = [p for p in block.query("LWPOLYLINE") if not p.is_closed]
    assert [p[2] for p in over.get_points("xyb")] == [-1.0, 0.0]  # sweep 1 is clockwise on screen
    assert [p[2] for p in under.get_points("xyb")] == [1.0, 0.0]
    assert [p[2] for p in ring.get_points("xyb")] == [-1.0, -1.0, 0.0]
    assert [h.dxf.get("true_color") for h in block.query("HATCH")] == [None, 0xFFEECC]
    assert {e.dxf.true_color for e in block.query("CIRCLE LINE")} == {0x808080}
    bold = block.query("TEXT").first
    assert doc.styles.get(bold.dxf.style).get_extended_font_data() == ("DejaVu Sans", False, True)
    outline = doc.modelspace().query('LWPOLYLINE[layer=="FRAMES"]').first
    assert outline.dxf.linetype == "DASH_1.25_0.625"
    assert outline.dxf.lineweight == 25


@pytest.mark.parametrize(
    ("old", "new", "said"),
    [
        ('<g id="w"', '<rect width="1"/><g id="w"', "<rect>"),
        ("translate(30 30)", "scale(2)", "not a translate"),
        ('stroke="grey"', 'stroke="olive"', "set it as #rrggbb"),
        ("A 2 2 0 0 1 4 0", "L 4 0", "not made of circular arcs"),
        ("rotate(-90 0 0)", "rotate(30 0 0)", "not a quarter turn"),
    ],
)
def test_what_the_writer_does_not_know_stops_it(old: str, new: str, said: str) -> None:
    assert old in _PAGE
    with pytest.raises(ValueError, match=said):
        page_dxf(_PAGE.replace(old, new, 1), _CAP)


def _settings(tmp_path: Path, text: str):
    (tmp_path / "fransys.toml").write_text(text, encoding="utf-8")
    return fr.settings(tmp_path / "fransys.toml")


def test_the_switch_writes_one_dxf_per_page_beside_the_svg(tmp_path: Path) -> None:
    result, _scope = build_board(settings=_settings(tmp_path, "[export]\npage_svgs = true\npage_dxf = true\n"))
    fr.write(result, tmp_path / "out")
    unit = tmp_path / "out" / "units" / "wb-board"
    names = sorted(p.stem for p in unit.glob("dxf/*.dxf"))
    assert names == sorted(p.stem for p in unit.glob("svg/*.svg")) != []
    assert [ezdxf.readfile(p).audit().errors for p in unit.glob("dxf/*.dxf")] == [[] for _ in names]


def test_a_released_dxf_verifies_after_a_crlf_checkout(tmp_path: Path) -> None:
    settings = _settings(tmp_path, "[export]\npage_dxf = true\n")
    paths = list(release_board(tmp_path / "rel", settings=settings).rglob("*.dxf"))
    assert paths
    for path in paths:
        path.write_bytes(path.read_bytes().replace(b"\n", b"\r\n"))
    assert fr.verify(build_board(settings=settings)[0], tmp_path / "rel") == ()


def test_without_the_switch_no_dxf_is_written_and_ezdxf_is_not_imported(tmp_path: Path) -> None:
    code = "import sys, pathlib, fransys, release_folders_fixture as f\n"
    code += "fransys.write(f.build_board()[0], pathlib.Path(sys.argv[1]))\nprint('ezdxf' in sys.modules)"
    env = {**os.environ, "PYTHONPATH": str(Path(__file__).parent)}
    run = [sys.executable, "-c", code, str(tmp_path / "off")]
    ran = subprocess.run(run, env=env, capture_output=True, text=True, check=False)  # noqa: S603 - fixed arguments
    assert (ran.returncode, ran.stdout.split()[-1:]) == (0, ["False"]), ran.stderr
    assert list((tmp_path / "off").rglob("*.dxf")) == []
