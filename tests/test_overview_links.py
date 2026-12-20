"""The overview's links to the PDFs (OVERVIEW O21, O27, A7).

Each link is a relative `name.pdf#nameddest=<label>` whose file name is one `export_names` gives
for the same write.
"""
# CONNECTION_NOT_DRAWN 4 per default-salt build set (MATES-DISABLED): mated, harness or board-unit input, refused for now (R1216).

import json
import re
from typing import Any
from urllib.parse import unquote

import fransys as fr
import fransys_parts
from _expected_codes import expect_codes
from _factory import folded
from _model_build_cover import cabinet_document
from fransys_overview import html
from fransys_overview._app import APP_JS
from overview_look import LOOK
from test_units_worked_example import _system_design

from electrical_symbols import LIBRARY
from fransys_layout.engines.overview import lay_out_overview
from fransys_model.vocab import Aspect, AspectNode, Unit

_RELATIVE = re.compile(r"^[^:/?#\\]+#nameddest=[^#:/]+$")


def _one_document_per_release(draft: Any) -> tuple[Any, ...]:
    """`draft` and a cabinet schematic for each location and for one top-level unit of each release (two of a release clash on the file name)."""
    records = draft.records()
    places = [r.id for r in records if isinstance(r, AspectNode) and r.aspect is Aspect.LOCATION]
    by_release = {r.release: r.id for r in records if isinstance(r, Unit) and r.parent is None}
    return (draft, *(cabinet_document(s) for s in (*places, *by_release.values())))


@folded
def _built() -> tuple[Any, str]:
    parts = fransys_parts.load("demo_parts")
    design, _field1, _field2 = _system_design(parts)
    result = fr.build(parts, *_one_document_per_release(design.draft()))
    return result, html(result.model, lay_out_overview(result.model, LIBRARY)[0], look=LOOK)


def _asked() -> tuple[Any, str]:
    """The fold's value, its codes asserted where it is read: one ask, one build told, one EXPECT row."""
    asked = _built()
    expect_codes(asked[0], "UNPRINTED_SET")
    return asked


def _items() -> list[dict[str, Any]]:
    found = re.search(r'id="overview-data">(.*?)</script>', _asked()[1], re.DOTALL)
    assert found is not None
    return json.loads(found.group(1))["items"]


def _links() -> list[str]:
    return [href for item in _items() for href, _text in item["pages"]]


def test_an_item_drawn_on_a_page_links_to_it() -> None:
    """Breaks if no item carries a link: the example's cabinets draw many items."""
    assert len(_links()) > 5
    assert any(text.startswith("p") for item in _items() for _href, text in item["pages"])


def test_every_link_is_relative_and_names_a_file_the_same_write_produces() -> None:
    """A7: breaks if a link has a scheme, a `//` or a file `export_names` does not give."""
    names = set(fr.export_names(_asked()[0]).values())
    assert names
    for link in _links():
        assert _RELATIVE.match(link), link
        assert unquote(link.split("#", 1)[0]) in names, link


def test_a_model_with_no_document_has_no_links() -> None:
    """O21: no document, no PDF, no link."""
    parts = fransys_parts.load("demo_parts")
    design, _field1, _field2 = _system_design(parts)
    model = fr.build(parts, design.draft()).model
    page = html(model, lay_out_overview(model, LIBRARY)[0], look=LOOK)
    assert "nameddest" not in page


def test_the_script_names_no_address_of_its_own() -> None:
    """A7: the links come from the data; the script holds no file name or scheme."""
    assert "nameddest" not in APP_JS
    assert not re.search(r"https?:|\.pdf", APP_JS)
