"""The drawn-pages memo keeps every build's drawings for the worker's life (DRAWN-MEMO).

A module-cached builder builds once per xdist worker; later tests of the module read its
drawings after any number of other builds. A count eviction made that read a LookupError.
"""

from types import SimpleNamespace
from typing import Any, cast

import _drawn_pages
import pytest


def _model(digest: str) -> Any:  # a stand-in with the one field the memo reads
    return cast("Any", SimpleNamespace(digest=digest))


def test_an_unbuilt_model_is_still_a_lookup_error():
    with pytest.raises(LookupError):
        _drawn_pages.drawn_pages(_model("drawn-memo-never-built"))
