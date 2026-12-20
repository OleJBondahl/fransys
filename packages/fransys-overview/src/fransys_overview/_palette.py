"""The page colour table (O10), read from the `[overview]` settings (overview-0002)."""

from typing import TYPE_CHECKING, cast

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence
    from typing import Any


# The `[overview]` table: lists of colours or colour rows, and whole numbers.
type Look = Mapping[str, Sequence[str] | Sequence[Sequence[str]] | int]


def palette_data(look: Look) -> dict[str, Any]:
    """The `palette_*` settings as the plain data the page reads."""
    background = cast("Sequence[str]", look["palette_background"])
    hues = cast("Sequence[Sequence[str]]", look["palette_hues"])
    alert = cast("Sequence[str]", look["palette_alert"])
    neutral = cast("Sequence[str]", look["palette_neutral"])
    return {
        "background": {"light": background[0], "dark": background[1]},
        "hues": [{"light": light, "dark": dark} for _, light, dark in hues],
        "alert": {"light": alert[1], "dark": alert[2]},
        "neutral": {"light": neutral[1], "dark": neutral[2]},
    }
