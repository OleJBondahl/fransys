"""The build factory: the one door of every test build (TSR-FACTORY-1, designer R1 BUILD-FACTORY).

`built(*drafts, settings=, releases=)` is `fr.build` behind an in-process dict and the disk store; `fresh=True` builds anew.
The key is the builder identity, `fransys.inputs.input_digest` and the salt. A build asked inside `watching()` is refused.
"""

import functools
import hashlib
from contextlib import nullcontext
from typing import Any, overload
lazy from collections.abc import Callable

import fransys as fr
from _drawn_pages import note
from _factory_store import directory, entry_key, stored
from fransys.inputs import input_digest

from fransys_model.kernel import id_namespace, make_id
from fransys_model.layout import Profile

Obj = Any  # a build and what a corpus build keeps beside it have no public type to name here
SPIES = [0]  # the `watching()` blocks open now; the corpus's `watching` counts itself in
building: list[str] = []  # the row keys of the builds running now, innermost last: rel_sweep files the build's input key under the innermost
listeners: list[
    Callable[[Obj, str], None]
] = []  # each hears every result `built()` returns (hit, load, miss or fresh) with its row key; the `_build_gate` plugin is the one
keys: dict[str, str] = {}  # row -> the input key rel_sweep recorded at the miss; a load reads it from the entry's `.key` sidecar
_MEMO: dict[str, Obj] = {}


class PatchedBuildError(RuntimeError):
    """A build was asked while a spy of `watching()` was active."""


def ambient_salt() -> str:
    """The id namespace is not readable, but every id derives from it."""
    return make_id(Profile, ("salt",)).value


@overload
def built(
    *drafts: Obj,
    settings: Obj = None,
    releases: Obj = None,
    builder: tuple[Obj, ...] = (),
    make: None = None,
    salt: str | None = None,
    fresh: bool = False,
) -> fr.BuildResult: ...
@overload
def built(
    *drafts: Obj,
    settings: Obj = None,
    releases: Obj = None,
    builder: tuple[Obj, ...] = (),
    make: Callable[[], Obj],
    salt: str | None = None,
    fresh: bool = False,
) -> Obj: ...
def built(  # noqa: PLR0913 - the factory's one door: inputs, builder identity, salt and freshness are each an own key part
    *drafts: Obj,
    settings: Obj = None,
    releases: Obj = None,
    builder: tuple[Obj, ...] = (),
    make: Callable[[], Obj] | None = None,
    salt: str | None = None,
    fresh: bool = False,
) -> Obj:
    """The build of DRAFTS (or MAKE, named by BUILDER), once per key; `fresh` builds again and keeps nothing."""
    if SPIES[0] and not fresh:
        msg = "a build asked inside `watching()` is not the build its key names: build it with `fresh=True`"
        raise PatchedBuildError(msg)
    make = make or (lambda: fr.build(*drafts, settings=settings, releases=releases))
    with nullcontext() if salt is None else id_namespace(salt):
        row = hashlib.sha256(repr((builder, input_digest(drafts, settings, releases=releases), ambient_salt())).encode()).hexdigest()
        ran: list[int] = []
        if fresh:
            result = _run(row, make, ran)
        elif row in _MEMO:
            result = _MEMO[row]
        else:
            result = _MEMO[row] = _stored(row, make, ran, repr(builder))
    if hasattr(drawn := getattr(result, "result", result), "drawings"):
        note(drawn)  # a load ran no `fr.build` here, so the drawn pages of this process do not hold it yet
    for listen in listeners:
        listen(drawn, keys.get(row, row))
    return result


def folded[**P](function: Callable[P, Obj]) -> Callable[P, Obj]:
    """FUNCTION behind the door: one value per call, keyed on its module, name and every argument (the `@cache` of a test builder)."""

    @functools.wraps(function)
    def call(*args: P.args, **kwargs: P.kwargs) -> Obj:
        name = (call.__module__, call.__qualname__, args, tuple(sorted(kwargs.items())))
        return built(builder=name, make=lambda: function(*args, **kwargs))

    return call


def _run(row: str, make: Callable[[], Obj], ran: list[int]) -> Obj:
    ran.append(1)
    building.append(row)
    try:
        return make()
    finally:
        building.pop()


def _stored(row: str, make: Callable[[], Obj], ran: list[int], label: str) -> Obj:
    key = entry_key(row)

    def run() -> Obj:
        result = _run(row, make, ran)
        if (where := directory()) and row in keys:
            (where / f"{key}.key").write_text(keys[row], "utf-8")
        return result

    result = stored(key, run, label=label)
    if row not in keys and (where := directory()) and (sidecar := where / f"{key}.key").exists():
        keys[row] = sidecar.read_text("utf-8")
    return result
