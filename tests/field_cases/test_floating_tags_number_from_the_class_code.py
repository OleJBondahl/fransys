"""Field case: a cabinet adds a spare terminal strip or a cable with no tag.
The bug: a strip or cable with `None` for its tag and a `name=` was a floating item; a strip got no designation at all.
Fixed by R4650, R5661, R5827: the floating strip and cable are refused, the message writes the call with a tag."""

from typing import Any

import fransys as fr
import pytest
from fransys_author import AuthorError


def _design() -> Any:
    d = fr.design("demo_parts", location="C1")
    d.location("C1", "Cabinet")
    return d


@pytest.mark.parametrize(
    ("call", "fix"),
    [
        (lambda d, **kw: d.terminal_strip(None, "DEMO-TB-2.5", 1, **kw), 'd.terminal_strip("X1", ...)'),
        (lambda d, **kw: d.cable(None, "DEMO-CBL-4G1.5", **kw), 'd.cable("W1", ...)'),
    ],
    ids=["terminal_strip", "cable"],
)
@pytest.mark.parametrize("kw", [{}, {"name": "spare"}], ids=["no_name", "with_name"])
def test_a_floating_call_is_refused_naming_the_call_with_a_tag(call: Any, fix: str, kw: dict[str, str]) -> None:
    with pytest.raises(AuthorError) as caught:
        call(_design(), **kw)
    assert fix in str(caught.value)
