"""Field case: two skids in one container each hold a unit cabinet -U2; a skid also wires its own cabinet.
The bug: both container frames printed -U2 while the devices inside printed -U1-U2-KE1 and -U3-U2-KE1.
Fixed by R7374: a frame names its unit as the page's device tags do, and its id carries its drawing set."""

import re
import tempfile
from pathlib import Path
from typing import Any

import fransys as fr
import pytest
from _model_build_cover import CABINET_PAGES
from test_any_function_may_be_a_unit_boundary import _UNIT, _Open, _Plc, _plc_cab


def _frames(skids: tuple[str, ...], own: int | None) -> list[tuple[str, str, list[str]]]:
    """Each unit frame: its id, the designation its title prints and the KE1 tags inside it; `own` is the channel a skid wires itself."""

    def land(owner: Any, tag: str, io: Any, at: int) -> None:
        fr.series(owner.device(tag, "DEMO-CONN-2P").x1[at], io.AI1.ai_1[at], wire=("WH", 0.5))

    @fr.unit("demo-skid", **_UNIT)
    def skid(u: Any) -> Any:
        io = u.add(_plc_cab, "U2")
        if own:
            land(u, "X1", io, own)
        return _Plc(io.AI1)

    @fr.unit("demo-container", **_UNIT)
    def container(c: Any) -> Any:
        for at, tag in enumerate(skids, 2):
            land(c, f"X{at}", c.add(skid, tag), 2)
        return _Open()

    root = Path(tempfile.mkdtemp())
    (root / "c.md").write_text("# c\n", encoding="utf-8")
    d = fr.design("demo_parts")
    d.add(container, "C1", location=None)
    result = fr.build(d, fr.document("demo-container", "demo-container", pages=CABINET_PAGES, cover=root / "c.md"))
    assert [f.code for f in result.findings if f.severity.name != "INFO"] == []
    fr.write(result, root / "out", intermediates=root / "inter")
    found: list[tuple[str, str, list[str]]] = []
    outline = r'id="(layout\.drawn_outline:\w+)"[^>]*translate\(([\d.]+) ([\d.]+)\).*?<polygon points="0,0 ([\d.]+),0 [\d.]+,([\d.]+)'
    for page in (svg.read_text("utf-8") for svg in (root / "inter").glob("layout.page-*.svg")):
        tags = re.findall(r'<text class="TAG" data-owner="layout\.drawn_symbol:\w+" x="([\d.]+)" y="([\d.]+)"[^>]*>([^<]*KE1)<', page)
        for ident, x, y, w, h in re.findall(outline, page, re.DOTALL):
            (title,) = re.findall(rf'data-owner="{ident}"[^>]*>([^<]+)<', page)
            inside = [t for tx, ty, t in tags if 0 <= float(tx) - float(x) <= float(w) and 0 <= float(ty) - float(y) <= float(h)]
            found.append((ident, title.split()[0], inside))
    return found


@pytest.mark.parametrize(("skids", "own", "named"), [(("U1", "U3"), None, ["-U1-U2", "-U3-U2"]), (("U1",), 1, ["-U1-U2", "-U2"])])
def test_a_frame_names_its_unit_as_the_tags_inside_it_do(skids: tuple[str, ...], own: int | None, named: list[str]) -> None:
    frames = _frames(skids, own)
    assert sorted(designation for _, designation, _ in frames) == named
    assert [inside for _, _, inside in frames] == [[f"{designation}-KE1"] for _, designation, _ in frames]
    assert len({ident for ident, _, _ in frames}) == len(frames)
