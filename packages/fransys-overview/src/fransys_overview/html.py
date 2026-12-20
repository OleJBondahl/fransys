"""Interactive system overview HTML."""

import json
from html import escape
from typing import TYPE_CHECKING, cast

from ._app import APP_JS
from ._data import page_data
from ._palette import Look, palette_data
from ._template import TEMPLATE, fill
from ._vendor_cytoscape import CYTOSCAPE_MIN_JS

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence
    from typing import Any

    from fransys_layout import OverviewLayout
    from fransys_model.derive.baseline import ListingDiff
    from fransys_model.kernel import Finding, Model

# The rows carry no project name, and nothing is looked up, so the title is this.
TITLE = "System overview"


def _json_escape(char: str) -> str:
    """`char` as a JSON escape: a backslash, `u` and four hex digits, which `json.loads` reads."""
    return chr(92) + "u" + f"{ord(char):04x}"


# A data block inside a `<script>` element is raw text: `</script>` ends it, and `&lt;` is not
# decoded. So the three characters are written as JSON escapes, inside the JSON strings.
_SCRIPT_SAFE = {char: _json_escape(char) for char in "<>&"}


_PAGE_COLOURS = ("BG", "FG", "MUTED", "PANEL", "BORDER", "ACCENT", "LINE")
_SIZES = {"FONTPX": "font_px", "SEARCHPX": "search_width_px", "TREEPX": "tree_width_px", "DETAILPX": "detail_width_px"}


def _style_values(look: Look) -> dict[str, str]:
    """The `@@` tokens of the page's style: both themes' colours, the font size and the panel widths."""
    light, dark = cast("Sequence[str]", look["light_css"]), cast("Sequence[str]", look["dark_css"])
    values = {f"L{name}": colour for name, colour in zip(_PAGE_COLOURS, light, strict=True)}
    values.update({f"D{name}": colour for name, colour in zip(_PAGE_COLOURS, dark, strict=True)})
    values.update({token: str(look[key]) for token, key in _SIZES.items()})
    return values


def _data_block(data: Mapping[str, Any]) -> str:
    """The JSON of the page data, safe inside a `<script>` element."""
    text = json.dumps(
        data,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=True,
    )
    for char, escaped in _SCRIPT_SAFE.items():
        text = text.replace(char, escaped)
    return text


def html(
    model: Model,
    overview: OverviewLayout,
    *,
    look: Look,
    findings: tuple[Finding, ...] = (),
    changes: ListingDiff | None = None,
) -> str:
    """Render the system overview as one self-contained, interactive page.

    Draws the views `fransys_model.derive.overview_view_rows` gives at the positions of `overview`.
    Library, script and data are inline. Pure: same model digest, same bytes.

    Args:
        model: A frozen model.
        overview: The `OverviewLayout` `lay_out_overview` returned for `model`.
        look: The `[overview]` settings table (the palette, the page colours and sizes) and `text_height`,
            the grid units of one text line (`text_room_on`); the tab texts fit it.
        findings: The findings of the same build; the Findings switch badges what they name.
        changes: The `ListingDiff` from the last release, or `None`. The Changes switch marks
            what it adds or changes, lists what it removes, and offers "Changes only".
    """
    values = {
        "TITLE": escape(TITLE),
        "CYTOSCAPE": CYTOSCAPE_MIN_JS,
        "DATA": _data_block({**page_data(model, overview, cast("int", look["text_height"]), findings, changes), "palette": palette_data(look)}),
        **_style_values(look),
        "APP": APP_JS,
    }
    return fill(TEMPLATE, values)
