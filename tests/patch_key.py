"""The patches a test holds on the code under test (SWEEP-KEY-COVERAGE, R4397; the door's refusal, TSR-DOOR-PATCH).

`install` wraps `pytest.MonkeyPatch` so each live instance lists the patches a test made (not pytest's session patches).
`fingerprint` joins them for the sweep's input key, each by what it is, never by address or temp path; `held` says any is live.
"""

from __future__ import annotations

import hashlib
import os
import re
import types
lazy from collections.abc import Callable

import pytest

_METHODS = ("setattr", "setitem", "delattr", "delitem")  # the code-changing ones; `setenv` and `chdir` carry run-specific paths
_ADDRESS = re.compile(r"0x[0-9a-f]+")
_TMP = re.compile(r"\S*pytest-of-[^\s'\")]*")
_DEPTH = 2  # closure cells described this deep: a cell holding a function describes its own cells once
_live: dict[int, list[str]] = {}
_OUTER = os.environ.get("PYTEST_CURRENT_TEST")  # a pytest run started by a test inherits its parent's node: that one is no test of this run


def describe(value: object, depth: int = 0) -> str:
    """A value's key text: a callable by module, name and a hash of its code and closure; else its repr without addresses or temp paths."""
    if isinstance(value, types.ModuleType):
        return f"module {value.__name__}"
    if isinstance(value, type):
        return f"class {value.__module__}.{value.__qualname__}"
    if isinstance(value, types.FunctionType):
        code = value.__code__
        cells = [describe(c.cell_contents, depth + 1) for c in (value.__closure__ or ()) if depth < _DEPTH]
        body = repr((code.co_code, code.co_consts, code.co_names, cells))
        return f"fn {value.__module__}.{value.__qualname__} {hashlib.sha256(_ADDRESS.sub('', body).encode()).hexdigest()[:12]}"
    return _TMP.sub("<tmp>", _ADDRESS.sub("", repr(value)))


def _recording(method: str, original: Callable[..., object]) -> Callable[..., object]:
    def wrapped(self: pytest.MonkeyPatch, *args: object, **kwargs: object) -> object:
        result = original(self, *args, **kwargs)
        if os.environ.get("PYTEST_CURRENT_TEST") not in (None, _OUTER):
            _live.setdefault(id(self), []).append(f"{method} " + " ".join(describe(a) for a in (*args, *kwargs.values())))
        return result

    return wrapped


def install() -> None:
    """Wrap `pytest.MonkeyPatch` once: each patch is listed on its instance, and `undo` empties the list."""
    if hasattr(pytest.MonkeyPatch.setattr, "__wrapped_by_patch_key__"):
        return
    for method in _METHODS:
        wrapped = _recording(method, getattr(pytest.MonkeyPatch, method))
        wrapped.__wrapped_by_patch_key__ = True  # ty: ignore[missing-attribute] - a marker on our own function
        setattr(pytest.MonkeyPatch, method, wrapped)
    undo = pytest.MonkeyPatch.undo

    def cleared(self: pytest.MonkeyPatch) -> None:
        _live.pop(id(self), None)
        undo(self)

    pytest.MonkeyPatch.undo = cleared


def fingerprint() -> str:
    """The sorted patches of every live `MonkeyPatch`, one per line; "" when no test holds one."""
    return "\n".join(sorted(line for lines in _live.values() for line in lines))


def held() -> bool:
    """Whether any live `MonkeyPatch` holds a code or env patch now."""
    return any(_live.values())
